"""
Dashboard analytics: shared review filters, aggregate stats, CSV export,
and code similarity. Everything here is scoped to one user's reviews.
"""

import csv
import io
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, Query
from sqlalchemy import Select, or_

from app.core.config import SUPPORTED_LANGUAGES
from app.models.code_review import CodeReview

CATEGORIES = ("security", "performance", "code_quality", "api_integration", "documentation")
SEVERITIES = ("critical", "high", "medium", "low")


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------

@dataclass
class ReviewFilters:
    q: Optional[str] = None
    project: Optional[str] = None
    language: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    min_score: Optional[int] = None
    max_score: Optional[int] = None
    tz: ZoneInfo = ZoneInfo("UTC")

    def _utc_midnight(self, d: date) -> datetime:
        """Local midnight of `d` in the user's zone, as naive UTC (how timestamps are stored)."""
        return datetime.combine(d, time.min, tzinfo=self.tz).astimezone(timezone.utc).replace(tzinfo=None)

    def local_date(self, stored_utc: datetime) -> date:
        return stored_utc.replace(tzinfo=timezone.utc).astimezone(self.tz).date()

    def apply(self, stmt: Select, user_id: int) -> Select:
        stmt = stmt.where(CodeReview.user_id == user_id)
        if self.q:
            # LIKE with escaped wildcards: user text is matched literally
            pattern = "%" + self.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            stmt = stmt.where(or_(
                CodeReview.project_name.ilike(pattern, escape="\\"),
                CodeReview.file_path.ilike(pattern, escape="\\"),
            ))
        if self.project:
            stmt = stmt.where(CodeReview.project_name == self.project)
        if self.language:
            stmt = stmt.where(CodeReview.language == self.language)
        if self.date_from:
            stmt = stmt.where(CodeReview.created_at >= self._utc_midnight(self.date_from))
        if self.date_to:  # inclusive: everything before the next local midnight
            stmt = stmt.where(CodeReview.created_at < self._utc_midnight(self.date_to + timedelta(days=1)))
        if self.min_score is not None:
            stmt = stmt.where(CodeReview.overall_score >= self.min_score)
        if self.max_score is not None:
            stmt = stmt.where(CodeReview.overall_score <= self.max_score)
        return stmt


def review_filters(
    q: Optional[str] = Query(None, max_length=100, description="Search project name or file path"),
    project: Optional[str] = Query(None, max_length=255, description="Exact project name"),
    language: Optional[str] = Query(None, description="Language"),
    date_from: Optional[date] = Query(None, description="From date (YYYY-MM-DD, inclusive)"),
    date_to: Optional[date] = Query(None, description="To date (YYYY-MM-DD, inclusive)"),
    min_score: Optional[int] = Query(None, ge=0, le=100),
    max_score: Optional[int] = Query(None, ge=0, le=100),
    tz: str = Query("UTC", max_length=64, description="IANA time zone for date filters, e.g. Australia/Sydney"),
) -> ReviewFilters:
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(status_code=422, detail="Unknown time zone")
    if language is not None:
        language = language.strip().lower() or None
        if language and language not in SUPPORTED_LANGUAGES:
            raise HTTPException(status_code=422, detail="Unsupported language filter")
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")
    if min_score is not None and max_score is not None and min_score > max_score:
        raise HTTPException(status_code=422, detail="min_score must be <= max_score")
    return ReviewFilters(
        q=(q or "").strip() or None,
        project=(project or "").strip() or None,
        language=language,
        date_from=date_from,
        date_to=date_to,
        min_score=min_score,
        max_score=max_score,
        tz=zone,
    )


# Columns needed for stats/CSV: everything except the (potentially large) code
SUMMARY_COLUMNS = (
    CodeReview.id, CodeReview.project_name, CodeReview.language, CodeReview.file_path,
    CodeReview.source_url, CodeReview.overall_score, CodeReview.priority_score,
    CodeReview.human_review_required, CodeReview.ai_feedback, CodeReview.created_at,
)


# ---------------------------------------------------------------------------
# Feedback helpers
# ---------------------------------------------------------------------------

def _issues(feedback: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    inner = (feedback or {}).get("feedback") or {}
    issues = inner.get("issues") or []
    return [i if isinstance(i, dict) else {"description": str(i)} for i in issues]


def _recommendations(feedback: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    recs = (feedback or {}).get("recommendations") or []
    return [r for r in recs if isinstance(r, dict) and r.get("description")]


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

def build_stats(rows: Iterable[Any], filters: Optional[ReviewFilters] = None) -> Dict[str, Any]:
    filters = filters or ReviewFilters()
    rows = list(rows)
    scores = [r.overall_score for r in rows if r.overall_score is not None]
    by_language: Counter = Counter()
    by_category: Counter = Counter({c: 0 for c in CATEGORIES})
    by_severity: Counter = Counter({s: 0 for s in SEVERITIES})
    rec_counts: Counter = Counter()
    rec_priority: Dict[str, str] = {}
    projects: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"count": 0, "scores": [], "last": None})
    days: Dict[str, List[int]] = defaultdict(list)
    score_bands = {"0-39": 0, "40-59": 0, "60-79": 0, "80-100": 0}

    for r in rows:
        by_language[r.language] += 1
        p = projects[r.project_name]
        p["count"] += 1
        if r.overall_score is not None:
            p["scores"].append(r.overall_score)
            days[filters.local_date(r.created_at).isoformat()].append(r.overall_score)
            s = r.overall_score
            band = "80-100" if s >= 80 else "60-79" if s >= 60 else "40-59" if s >= 40 else "0-39"
            score_bands[band] += 1
        if p["last"] is None or r.created_at > p["last"]:
            p["last"] = r.created_at
        for issue in _issues(r.ai_feedback):
            if issue.get("category") in by_category:
                by_category[issue["category"]] += 1
            if issue.get("severity") in by_severity:
                by_severity[issue["severity"]] += 1
        for rec in _recommendations(r.ai_feedback):
            key = " ".join(str(rec["description"]).split())[:300]
            rec_counts[key] += 1
            rec_priority.setdefault(key, str(rec.get("priority") or "medium"))

    return {
        "total_reviews": len(rows),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "human_review_required": sum(1 for r in rows if r.human_review_required),
        "project_count": len(projects),
        "by_language": dict(by_language.most_common()),
        "issues_by_category": dict(by_category),
        "issues_by_severity": dict(by_severity),
        "score_distribution": score_bands,
        "score_trend": [
            {"date": d, "average_score": round(sum(v) / len(v), 1), "count": len(v)}
            for d, v in sorted(days.items())
        ],
        "projects": sorted(
            (
                {
                    "project_name": name,
                    "review_count": p["count"],
                    "average_score": round(sum(p["scores"]) / len(p["scores"]), 1) if p["scores"] else None,
                    "last_review_at": p["last"],
                }
                for name, p in projects.items()
            ),
            key=lambda x: x["last_review_at"] or datetime.min,
            reverse=True,
        ),
        "top_recommendations": [
            {"description": d, "count": n, "priority": rec_priority[d]}
            for d, n in rec_counts.most_common(10)
        ],
    }


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

CSV_HEADER = [
    "review_id", "created_at_utc", "project", "language", "file_path", "source_url",
    "score", "priority_score", "human_review_required", "issue_count",
    *[f"{c}_issues" for c in CATEGORIES], "issues", "recommendations", "summary",
]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value: Any) -> Any:
    """Neutralise spreadsheet formula injection (OWASP CSV injection guidance)."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def csv_rows(rows: Iterable[Any]) -> Iterable[str]:
    """Yield the CSV one line at a time (streamed, so large exports stay cheap)."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    def flush() -> str:
        out = buf.getvalue()
        buf.seek(0)
        buf.truncate(0)
        return out

    yield "﻿"  # BOM so Excel opens UTF-8 correctly
    writer.writerow(CSV_HEADER)
    yield flush()
    for r in rows:
        issues = _issues(r.ai_feedback)
        per_cat = Counter(i.get("category") for i in issues)
        writer.writerow([csv_safe(v) for v in [
            r.id,
            r.created_at.isoformat(sep=" ", timespec="seconds"),
            r.project_name,
            r.language,
            r.file_path or "",
            r.source_url or "",
            "" if r.overall_score is None else r.overall_score,
            r.priority_score,
            "yes" if r.human_review_required else "no",
            len(issues),
            *[per_cat.get(c, 0) for c in CATEGORIES],
            " | ".join(str(i.get("description", "")) for i in issues),
            " | ".join(str(x["description"]) for x in _recommendations(r.ai_feedback)),
            str((r.ai_feedback or {}).get("summary") or ""),
        ]])
        yield flush()


# ---------------------------------------------------------------------------
# Similar code
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]")
_COMMENT_RE = re.compile(r"//[^\n]*|#[^\n]*|/\*.*?\*/", re.S)
SHINGLE_SIZE = 3
MAX_TOKENS = 20_000


def shingles(code: str) -> frozenset:
    """Token 3-grams with comments/whitespace removed: robust to formatting changes."""
    tokens = _TOKEN_RE.findall(_COMMENT_RE.sub(" ", code))[:MAX_TOKENS]
    if len(tokens) < SHINGLE_SIZE:
        return frozenset([tuple(tokens)]) if tokens else frozenset()
    return frozenset(tuple(tokens[i:i + SHINGLE_SIZE]) for i in range(len(tokens) - SHINGLE_SIZE + 1))


def jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
