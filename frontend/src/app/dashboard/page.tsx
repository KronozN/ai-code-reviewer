"use client";

import { useCallback, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { ChartsGrid } from "@/components/dashboard/charts-grid";
import { DashboardNav } from "@/components/dashboard/dashboard-nav";
import { FiltersBar } from "@/components/dashboard/filters-bar";
import { ProjectsCard } from "@/components/dashboard/projects-card";
import { RecommendationsCard } from "@/components/dashboard/recommendations-card";
import { ReviewsTable } from "@/components/dashboard/reviews-table";
import { SummaryTiles } from "@/components/dashboard/summary-tiles";
import { ROUTES } from "@/constants";
import { useRequireAuth } from "@/hooks/useAuth";
import { useDashboardData } from "@/hooks/useDashboardData";
import { useCsvExport } from "@/hooks/useReviewActions";
import { EMPTY_FILTERS, hasActiveFilters } from "@/lib/filters/review-filters";
import { logout } from "@/services/auth.service";
import type { ReviewFilters } from "@/types";
import { Download, Loader2, Plus } from "lucide-react";

// Loaded on demand: most visits never open a review or the submit form
const ReviewDetailPanel = dynamic(
  () => import("@/components/dashboard/review-detail").then((m) => m.ReviewDetailPanel)
);
const NewReviewForm = dynamic(() => import("@/components/dashboard/new-review-form"));

export default function DashboardPage() {
  const router = useRouter();
  const authed = useRequireAuth();

  const [filters, setFilters] = useState<ReviewFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const [showForm, setShowForm] = useState(false);
  const detailRef = useRef<HTMLDivElement>(null);

  const data = useDashboardData(filters, page, refreshKey, authed);
  const csv = useCsvExport(filters);
  const filtered = hasActiveFilters(filters);

  const applyFilters = useCallback((next: ReviewFilters) => {
    setFilters(next);
    setPage(0);
  }, []);
  const patchFilters = useCallback((patch: Partial<ReviewFilters>) => {
    setFilters((f) => ({ ...f, ...patch }));
    setPage(0);
  }, []);

  const openReview = useCallback((id: number) => {
    setSelected(id);
    requestAnimationFrame(() => detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }, []);

  const onSubmitted = useCallback(
    (reviewId: number) => {
      setShowForm(false);
      setRefreshKey((k) => k + 1);
      openReview(reviewId);
    },
    [openReview]
  );

  const onLogout = useCallback(() => {
    logout();
    router.push(ROUTES.login);
  }, [router]);

  if (!authed) return null;

  const projects = data.stats?.projects ?? [];

  return (
    <div className="min-h-screen bg-surface-page text-fg-default">
      <DashboardNav onLogout={onLogout} />

      <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-h2">Dashboard</h1>
            <p className="text-body-sm text-fg-muted">Your projects, code quality and review history.</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" onClick={csv.exportCsv} disabled={csv.exporting || data.total === 0} className="border-line">
              {csv.exporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
              Download CSV
            </Button>
            <Button onClick={() => setShowForm((v) => !v)} className="bg-primary hover:bg-primary-hover">
              <Plus className="mr-2 h-4 w-4" /> New review
            </Button>
          </div>
        </header>

        {showForm && <NewReviewForm projectNames={projects.map((p) => p.project_name)} onSubmitted={onSubmitted} />}

        <FiltersBar applied={filters} onApply={applyFilters} projects={projects} error={data.error || csv.error} />

        <SummaryTiles stats={data.stats} filtered={filtered} />

        <ChartsGrid stats={data.stats} onFilter={patchFilters} />

        <div className="grid gap-4 lg:grid-cols-5">
          <ProjectsCard projects={projects} selected={filters.project} onSelect={(project) => patchFilters({ project })} />
          <RecommendationsCard items={data.stats?.top_recommendations ?? []} />
        </div>

        <div ref={detailRef} className="scroll-mt-6">
          {selected != null && (
            <ReviewDetailPanel key={selected} reviewId={selected} onClose={() => setSelected(null)} onOpenReview={openReview} />
          )}
        </div>

        <ReviewsTable
          reviews={data.reviews}
          total={data.total}
          page={page}
          pages={data.pages}
          loading={data.loading}
          filtered={filtered}
          selected={selected}
          onOpen={openReview}
          onPage={setPage}
        />
      </main>
    </div>
  );
}
