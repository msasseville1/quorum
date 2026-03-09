import { useState, useMemo, useRef, useCallback, useEffect } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import api from "../api/client";
import PaperCard from "../components/PaperCard";
import type { Paper } from "../types";
import "./ReadingListPage.css";

interface ReadingListResponse {
  items: Paper[];
  next_cursor: string | null;
  has_more: boolean;
}

export default function ReadingListPage() {
  const [viewMode, setViewMode] = useState<"card" | "compact">("card");

  const {
    data,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
  } = useInfiniteQuery<ReadingListResponse>({
    queryKey: ["reading-list"],
    queryFn: ({ pageParam }) =>
      api
        .get("/papers/reading-list", {
          params: { cursor: pageParam || undefined, limit: 20 },
        })
        .then((r) => r.data),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) =>
      lastPage.has_more ? lastPage.next_cursor : undefined,
  });

  const items = useMemo(
    () => data?.pages.flatMap((p) => p.items) ?? [],
    [data]
  );

  // Fetch lab signals for visible papers
  const visiblePaperIds = useMemo(() => {
    return [...new Set(items.slice(0, 30).map((p) => p.id))].join(",");
  }, [items]);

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
          <h1 className="page-title">Reading List</h1>
          <p className="page-subtitle">
            {!isLoading && items.length > 0
              ? `${items.length} saved`
              : "Papers you've saved for later"}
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

      {/* Empty state */}
      {!isLoading && items.length === 0 && (
        <div className="reading-list-empty">
          <div className="reading-list-empty-icon">
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M5 4a2 2 0 012-2h6a2 2 0 012 2v14l-5-2.5L5 18V4z" />
            </svg>
          </div>
          <h3>Your reading list is empty</h3>
          <p>Save papers from your feed to read later.</p>
        </div>
      )}

      {/* Paper list */}
      {!isLoading && items.length > 0 && (
        <div className={`paper-list ${viewMode === "compact" ? "paper-list-compact" : ""}`}>
          {items.map((paper) => (
            <PaperCard
              key={paper.id}
              paper={paper}
              mode="reading-list"
              labSignal={labSignals?.[paper.id]}
            />
          ))}
        </div>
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
