import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import api from "../api/client";
import PaperCard from "../components/PaperCard";
import type { Paper, Feed } from "../types";

interface FeedPapersResponse {
  papers: Paper[];
  total: number;
  page: number;
  page_size: number;
}

export default function FeedPage() {
  const { feedId } = useParams<{ feedId: string }>();
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const { data: feedData } = useQuery<Feed>({
    queryKey: ["feed", feedId],
    queryFn: async () => {
      const res = await api.get(`/feeds/${feedId}`);
      return res.data;
    },
    enabled: !!feedId,
  });

  const { data, isLoading } = useQuery<FeedPapersResponse>({
    queryKey: ["feed-papers", feedId, page],
    queryFn: async () => {
      const res = await api.get(`/feeds/${feedId}/papers`, {
        params: { page, page_size: pageSize },
      });
      return res.data;
    },
    enabled: !!feedId,
  });

  const papers = data?.papers ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div>
      <div className="page-header">
        <h1>{feedData?.title ?? "Feed"}</h1>
      </div>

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

      {!isLoading && papers.length === 0 && (
        <div className="timeline-empty">
          <p>No papers in this feed</p>
          <p className="timeline-empty-sub">
            Papers will appear here as the feed is polled.
          </p>
        </div>
      )}

      <div className="paper-list">
        {papers.map((paper) => (
          <PaperCard key={paper.id} paper={paper} />
        ))}
      </div>

      {totalPages > 1 && (
        <div className="pagination">
          <button
            className="pagination-btn"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            Previous
          </button>
          <span className="pagination-info">
            Page {page} of {totalPages}
          </span>
          <button
            className="pagination-btn"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
