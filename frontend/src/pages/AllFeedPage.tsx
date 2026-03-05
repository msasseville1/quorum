import { useState, useMemo, useRef, useCallback, useEffect } from "react";
import { useTimeline } from "../hooks/useTimeline";
import { interleavePapers } from "../utils/interleavePapers";
import PaperCard from "../components/PaperCard";
import FilterBar from "../components/FilterBar";
import "./AllFeedPage.css";

export default function AllFeedPage() {
  const [sourceType, setSourceType] = useState("");
  const [readStatus, setReadStatus] = useState("");
  const [starredStatus, setStarredStatus] = useState("");
  const [viewMode, setViewMode] = useState<"card" | "compact">("card");

  const filters = {
    source_type: sourceType || undefined,
    is_read: readStatus === "read" ? true : readStatus === "unread" ? false : undefined,
    is_starred: starredStatus === "starred" ? true : undefined,
  };

  const {
    items,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
  } = useTimeline(filters);

  // Source-diversified interleaving
  const { featured, feed } = useMemo(() => interleavePapers(items), [items]);

  // Show featured section only when no filters are active
  const isDefaultView = readStatus === "" && sourceType === "" && starredStatus === "";
  const showFeatured = isDefaultView && featured.length > 1;

  // Empty state logic
  const isFilteredEmpty = !isLoading && items.length === 0 && !isDefaultView;
  const isTrulyEmpty = !isLoading && items.length === 0 && isDefaultView;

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
            {!isLoading && items.length > 0
              ? `${items.length} papers from your subscriptions`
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

      <FilterBar
        sourceType={sourceType}
        onSourceTypeChange={setSourceType}
        readStatus={readStatus}
        onReadStatusChange={setReadStatus}
        starredStatus={starredStatus}
        onStarredStatusChange={setStarredStatus}
      />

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

      {/* "All caught up" — filter active but nothing matches */}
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
          <p>Nothing matches your current filters.</p>
          <button
            className="all-caught-up-btn"
            onClick={() => {
              setReadStatus("");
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
              <PaperCard key={paper.id} paper={paper} />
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
            {feed.map((paper) => (
              <PaperCard key={paper.id} paper={paper} />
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
