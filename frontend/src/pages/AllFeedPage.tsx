import { useState, useRef, useCallback, useEffect } from "react";
import { useTimeline } from "../hooks/useTimeline";
import PaperCard from "../components/PaperCard";
import FilterBar from "../components/FilterBar";

export default function AllFeedPage() {
  const [sourceType, setSourceType] = useState("");
  const [readStatus, setReadStatus] = useState("");
  const [starredStatus, setStarredStatus] = useState("");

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
      <h1>All Feed</h1>

      <FilterBar
        sourceType={sourceType}
        onSourceTypeChange={setSourceType}
        readStatus={readStatus}
        onReadStatusChange={setReadStatus}
        starredStatus={starredStatus}
        onStarredStatusChange={setStarredStatus}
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

      <div className="paper-list">
        {items.map((paper) => (
          <PaperCard key={paper.id} paper={paper} />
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
