import { useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import "./FilterBar.css";

interface FilterBarProps {
  sourceType: string;
  onSourceTypeChange: (value: string) => void;
  readStatus: string;
  onReadStatusChange: (value: string) => void;
  starredStatus: string;
  onStarredStatusChange: (value: string) => void;
  /** Called when mark-all-read succeeds — parent can trigger exit animations */
  onMarkAllRead?: () => void;
}

export default function FilterBar({
  sourceType,
  onSourceTypeChange,
  readStatus,
  onReadStatusChange,
  starredStatus,
  onStarredStatusChange,
  onMarkAllRead,
}: FilterBarProps) {
  const queryClient = useQueryClient();

  const markAllReadMutation = useMutation({
    mutationFn: () => {
      const params: Record<string, string> = {};
      if (sourceType) params.source_type = sourceType;
      if (readStatus === "unread") params.is_read = "false";
      if (starredStatus === "starred") params.is_starred = "true";
      return api.post("/papers/mark-all-read", null, { params });
    },
    onSuccess: () => {
      if (onMarkAllRead) {
        // Let parent handle exit animation before query invalidation
        onMarkAllRead();
      } else {
        void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      }
    },
  });

  return (
    <div className="filter-bar">
      {/* Source type filter */}
      <div className="filter-group">
        {[
          { label: "All", value: "" },
          { label: "RSS", value: "rss" },
          { label: "Recommendations", value: "recommendation" },
          { label: "PDFs", value: "pdf_upload" },
        ].map((opt) => (
          <button
            key={opt.value}
            className={`filter-chip ${sourceType === opt.value ? "active" : ""}`}
            onClick={() => onSourceTypeChange(opt.value)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* Read status filter */}
      <div className="filter-group">
        {[
          { label: "All", value: "" },
          { label: "Unread", value: "unread" },
          { label: "Read", value: "read" },
        ].map((opt) => (
          <button
            key={opt.value}
            className={`filter-chip ${readStatus === opt.value ? "active" : ""}`}
            onClick={() => onReadStatusChange(opt.value)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* Starred filter */}
      <div className="filter-group">
        {[
          { label: "All", value: "" },
          { label: "Starred", value: "starred" },
        ].map((opt) => (
          <button
            key={opt.value}
            className={`filter-chip ${starredStatus === opt.value ? "active" : ""}`}
            onClick={() => onStarredStatusChange(opt.value)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      <div className="filter-bar-spacer" />

      <button
        className="mark-all-read-btn"
        onClick={() => markAllReadMutation.mutate()}
        disabled={markAllReadMutation.isPending}
      >
        {markAllReadMutation.isPending ? "Marking..." : "Mark all read"}
      </button>
    </div>
  );
}
