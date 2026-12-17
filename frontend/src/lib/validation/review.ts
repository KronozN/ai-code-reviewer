/**
 * Client-side checks for a new review. The API repeats every check
 * (app/models/code_review.py); this only avoids a round trip for obvious mistakes.
 */
import { LIMITS } from "@/constants";
import { safeHref } from "@/lib/security/url";
import type { NewReviewInput } from "@/types";
import type { ValidationResult } from "./auth";

/** Request body for POST /api/v1/review: trimmed, with empty optionals omitted. */
export interface ReviewRequestBody {
  project_name: string;
  language: string;
  code_content: string;
  file_path?: string;
  source_url?: string;
}

export function validateNewReview(input: NewReviewInput): ValidationResult<ReviewRequestBody> {
  const project = input.project_name.trim();
  const filePath = input.file_path.trim();
  const sourceUrl = input.source_url.trim();
  if (!project) return { ok: false, error: "Enter a project name." };
  if (project.length > LIMITS.projectNameMax) return { ok: false, error: "Project name is too long." };
  if (!input.code_content.trim()) return { ok: false, error: "Paste some code to review." };
  if (input.code_content.length > LIMITS.codeMaxChars) {
    return { ok: false, error: `Code is too long (max ${LIMITS.codeMaxChars.toLocaleString()} characters).` };
  }
  if (filePath.length > LIMITS.filePathMax) return { ok: false, error: "File path is too long." };
  if (sourceUrl && (!safeHref(sourceUrl) || sourceUrl.length > LIMITS.sourceUrlMax)) {
    return { ok: false, error: "Link to code must be an http(s) URL." };
  }
  return {
    ok: true,
    value: {
      project_name: project,
      language: input.language,
      code_content: input.code_content,
      ...(filePath ? { file_path: filePath } : {}),
      ...(sourceUrl ? { source_url: sourceUrl } : {}),
    },
  };
}
