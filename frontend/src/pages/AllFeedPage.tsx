import { useState, useMemo, useRef, useCallback, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTimeline } from "../hooks/useTimeline";
import { interleavePapers } from "../utils/interleavePapers";
import api from "../api/client";
import PaperCard from "../components/PaperCard";
import "../components/FilterBar.css";
import "./AllFeedPage.css";

export default function AllFeedPage() {
  const [sourceType, setSourceType] = useState("");
  const [starredStatus, setStarredStatus] = useState("");
  const [showRead, setShowRead] = useState(false);
  const [viewMode, setViewMode] = useState<"card" | "compact">("card");

  const queryClient = useQueryClient();

  // Always fetch ALL papers — read filtering is client-side only
  // exclude_home_hidden filters out feeds the user marked as hidden
  const filters = {
    source_type: sourceType || undefined,
    is_starred: starredStatus === "starred" ? true : undefined,
    exclude_home_hidden: true,
  };

  const {
    items,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    lastVisitedAt,
  } = useTimeline(filters);

  // Client-side filtering: unread feed excludes read, dismissed, and saved papers
  const unreadCount = useMemo(
    () => items.filter((p) => !p.is_read && !p.is_dismissed && !p.is_in_reading_list).length,
    [items]
  );
  const displayItems = useMemo(
    () => (showRead ? items : items.filter((p) => !p.is_read && !p.is_dismissed && !p.is_in_reading_list)),
    [items, showRead]
  );

  // Positive framing: count unread papers published in the last 24 hours
  const newTodayCount = useMemo(() => {
    const oneDayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
    return items.filter(
      (p) => !p.is_read && !p.is_dismissed && !p.is_in_reading_list && p.published_at && new Date(p.published_at) > oneDayAgo
    ).length;
  }, [items]);

  // Subtitle text — positive framing instead of "X unread of Y papers"
  const subtitle = newTodayCount > 0
    ? `${newTodayCount} new today`
    : unreadCount > 0
      ? `${unreadCount} to read`
      : null;

  // Source-diversified interleaving on filtered items
  const { featured, feed } = useMemo(
    () => interleavePapers(displayItems),
    [displayItems]
  );

  // Compute the "new since last visit" divider index in the feed array
  // The divider appears once, right before the first paper whose timestamp
  // is at or before lastVisitedAt. Index -1 means no divider needed.
  const newSinceDividerIndex = useMemo(() => {
    if (!lastVisitedAt || feed.length === 0) return -1;
    const visitDate = new Date(lastVisitedAt);
    for (let i = 0; i < feed.length; i++) {
      const paperTime = feed[i].timestamp || feed[i].published_at;
      if (paperTime && new Date(paperTime) <= visitDate) {
        // Only show divider if there is at least one "new" paper before it
        return i > 0 ? i : -1;
      }
    }
    return -1;
  }, [lastVisitedAt, feed]);

  // Fetch lab signals for visible papers (featured + first 30 feed items)
  const visiblePaperIds = useMemo(() => {
    const ids = [
      ...featured.map((p) => p.id),
      ...feed.slice(0, 30).map((p) => p.id),
    ];
    // Deduplicate
    return [...new Set(ids)].join(",");
  }, [featured, feed]);

  const { data: labSignals } = useQuery<
    Record<string, { read_count: number; saved_by: string[] }>
  >({
    queryKey: ["lab-signals", visiblePaperIds],
    queryFn: () =>
      api
        .get("/social/lab-signals", { params: { paper_ids: visiblePaperIds } })
        .then((r) => r.data),
    enabled: !!visiblePaperIds,
    staleTime: 60_000,
  });

  // Show featured section only when no filters active and hiding read items
  const isDefaultView = sourceType === "" && starredStatus === "" && !showRead;
  const showFeatured = isDefaultView && featured.length > 1;

  // Empty state logic
  const hasItems = items.length > 0;
  const isFilteredEmpty = !isLoading && displayItems.length === 0 && hasItems;
  const isTrulyEmpty = !isLoading && items.length === 0;

  // Dismiss all mutation
  const dismissAllMutation = useMutation({
    mutationFn: () => {
      const params: Record<string, string> = {};
      if (sourceType) params.source_type = sourceType;
      return api.post("/papers/dismiss-all", null, { params });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      void queryClient.invalidateQueries({ queryKey: ["sidebar-counts"] });
    },
  });

  // Infinite scroll with IntersectionObserver
  const observerRef = useRef<IntersectionObserver | null>(null);
  const sentinelRef = useCallback(
    (node: HTMLDivElement | null) => {
      if (observerRef.current) observerRef.current.disconnect();
      if (!node) return;
      observerRef.current = new IntersectionObserver(
        (entries) => {
          if (entries[0].isIntersecting && hasNextPage && !isFetchingNextPage) {
            void fetchNextPage();
          }
        },
        { threshold: 0.1 }
      );
      observerRef.current.observe(node);
    },
    [hasNextPage, isFetchingNextPage, fetchNextPage]
  );

  // Cleanup observer on unmount
  useEffect(() => {
    return () => {
      if (observerRef.current) observerRef.current.disconnect();
    };
  }, []);

  return (
    <div>
      <div className="page-header-editorial">
        <div className="page-header-text">
          <h1 className="page-title">All Feed</h1>
          <p className="page-subtitle">
            {!isLoading && items.length > 0 && subtitle
              ? subtitle
              : "Your research feed"}
          </p>
        </div>
        <div className="page-header-actions">
          <div className="view-toggle">
            <button
              className={`view-toggle-btn ${viewMode === "card" ? "active" : ""}`}
              onClick={() => setViewMode("card")}
              title="Card view"
            >
              <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                <path d="M5 3a2 2 0 00-2 2v2a2 2 0 002 2h2a2 2 0 002-2V5a2 2 0 00-2-2H5zM5 11a2 2 0 00-2 2v2a2 2 0 002 2h2a2 2 0 002-2v-2a2 2 0 00-2-2H5zM11 5a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V5zM11 13a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
              </svg>
            </button>
            <button
              className={`view-toggle-btn ${viewMode === "compact" ? "active" : ""}`}
              onClick={() => setViewMode("compact")}
              title="List view"
            >
              <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                <path fillRule="evenodd" d="M3 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1z" clipRule="evenodd" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {/* Integrated feed toolbar — read filtering is client-side */}
      <div className="feed-toolbar-editorial">
        {/* Read toggle */}
        <div className="filter-group">
          <button
            className={`filter-chip ${!showRead ? "active" : ""}`}
            onClick={() => setShowRead(false)}
          >
            Unread{unreadCount > 0 ? ` (${unreadCount})` : ""}
          </button>
          <button
            className={`filter-chip ${showRead ? "active" : ""}`}
            onClick={() => setShowRead(true)}
          >
            All
          </button>
        </div>

        {/* Source type filter */}
        <div className="filter-group">
          {[
            { label: "All", value: "" },
            { label: "RSS", value: "rss" },
            { label: "Recs", value: "recommendation" },
            { label: "PDFs", value: "pdf_upload" },
          ].map((opt) => (
            <button
              key={opt.value}
              className={`filter-chip ${sourceType === opt.value ? "active" : ""}`}
              onClick={() => setSourceType(opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {/* Starred filter */}
        <div className="filter-group">
          <button
            className={`filter-chip ${starredStatus === "" ? "active" : ""}`}
            onClick={() => setStarredStatus("")}
          >
            All
          </button>
          <button
            className={`filter-chip ${starredStatus === "starred" ? "active" : ""}`}
            onClick={() => setStarredStatus("starred")}
          >
            Starred
          </button>
        </div>

        <div className="filter-bar-spacer" />

        <button
          className="mark-all-read-btn"
          onClick={() => dismissAllMutation.mutate()}
          disabled={dismissAllMutation.isPending || unreadCount === 0}
        >
          {dismissAllMutation.isPending ? "Dismissing..." : "Dismiss all"}
        </button>
      </div>

      {/* Loading skeleton */}
      {isLoading && (
        <div className="timeline-skeleton">
          {[1, 2, 3].map((i) => (
            <div key={i} className="skeleton-card">
              <div className="skeleton-line skeleton-tag" />
              <div className="skeleton-line skeleton-title" />
              <div className="skeleton-line skeleton-meta" />
              <div className="skeleton-line skeleton-abstract" />
            </div>
          ))}
        </div>
      )}

      {/* "All caught up" — items exist but filters show nothing */}
      {isFilteredEmpty && (
        <div className="all-caught-up">
          <div className="all-caught-up-icon">
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path
                fillRule="evenodd"
                d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                clipRule="evenodd"
              />
            </svg>
          </div>
          <h3>All caught up!</h3>
          <p>
            {!showRead && unreadCount === 0
              ? "You've read everything. Nice work!"
              : "Nothing matches your current filters."}
          </p>
          <button
            className="all-caught-up-btn"
            onClick={() => {
              setShowRead(true);
              setSourceType("");
              setStarredStatus("");
            }}
          >
            Show all papers
          </button>
        </div>
      )}

      {/* Truly empty — no subscriptions at all */}
      {isTrulyEmpty && (
        <div className="timeline-empty">
          <p>No papers yet</p>
          <p className="timeline-empty-sub">
            Subscribe to an RSS feed or join a lab to start seeing papers here.
          </p>
        </div>
      )}

      {/* Featured section — newest from each source, default view only */}
      {!isLoading && showFeatured && (
        <section className="featured-section">
          <h2 className="section-heading">Latest from your sources</h2>
          <div className="featured-grid">
            {featured.map((paper) => (
              <PaperCard key={paper.id} paper={paper} labSignal={labSignals?.[paper.id]} />
            ))}
          </div>
        </section>
      )}

      {/* Main interleaved feed */}
      {!isLoading && feed.length > 0 && (
        <>
          {showFeatured && (
            <h2 className="section-heading section-heading-feed">All papers</h2>
          )}
          <div className={`paper-list ${viewMode === "compact" ? "paper-list-compact" : ""}`}>
            {feed.map((paper, index) => (
              <div key={paper.id}>
                {index === newSinceDividerIndex && (
                  <div className="new-since-divider">
                    <span>New since your last visit</span>
                  </div>
                )}
                <PaperCard paper={paper} labSignal={labSignals?.[paper.id]} />
              </div>
            ))}
          </div>
        </>
      )}

      {/* Infinite scroll sentinel */}
      {hasNextPage && (
        <div ref={sentinelRef} className="timeline-load-more">
          {isFetchingNextPage && <span>Loading more...</span>}
        </div>
      )}
    </div>
  );
}
