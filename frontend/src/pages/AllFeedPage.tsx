import { useState, useRef, useCallback, useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTimeline } from "../hooks/useTimeline";
import PaperCard from "../components/PaperCard";
import FilterBar from "../components/FilterBar";

export default function AllFeedPage() {
  const queryClient = useQueryClient();
  const [sourceType, setSourceType] = useState("");
  const [readStatus, setReadStatus] = useState("");
  const [starredStatus, setStarredStatus] = useState("");
  const [viewMode, setViewMode] = useState<"card" | "compact">("card");
  const [exitingAll, setExitingAll] = useState(false);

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

  // Handle mark-all-read with cascade exit animation
  const handleMarkAllRead = useCallback(() => {
    if (readStatus === "unread" && items.length > 0) {
      setExitingAll(true);
      // Wait for the longest animation (last card delay + animation duration)
      const totalDuration = Math.min(items.length * 60, 800) + 650;
      setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ["timeline"] });
        setExitingAll(false);
      }, totalDuration);
    }
  }, [readStatus, items.length, queryClient]);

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
        onMarkAllRead={handleMarkAllRead}
      />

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

      {!isLoading && items.length === 0 && (
        <div className="timeline-empty">
          <p>No papers yet</p>
          <p className="timeline-empty-sub">
            Subscribe to an RSS feed or join a lab to start seeing papers here.
          </p>
        </div>
      )}

      <div className={`paper-list ${viewMode === "compact" ? "paper-list-compact" : ""}`}>
        {items.map((paper, index) => (
          <PaperCard
            key={paper.id}
            paper={paper}
            filterActive={readStatus === "unread"}
            forceExit={exitingAll}
            exitDelay={exitingAll ? Math.min(index * 60, 800) : 0}
          />
        ))}
      </div>

      {/* Infinite scroll sentinel */}
      {hasNextPage && (
        <div ref={sentinelRef} className="timeline-load-more">
          {isFetchingNextPage && <span>Loading more...</span>}
        </div>
      )}
    </div>
  );
}
