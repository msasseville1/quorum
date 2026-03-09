import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import PaperCard from "../components/PaperCard";
import type { Paper, Feed } from "../types";
import "./FeedPage.css";

interface FeedPapersResponse {
  papers: Paper[];
  total: number;
  page: number;
  page_size: number;
}

export default function FeedPage() {
  const { feedId } = useParams<{ feedId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [showSettings, setShowSettings] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editUrl, setEditUrl] = useState("");
  const [editPollInterval, setEditPollInterval] = useState(15);
  const [saveMsg, setSaveMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showUnsubConfirm, setShowUnsubConfirm] = useState(false);
  const [showRead, setShowRead] = useState(false);
  const [editExcludeFromHome, setEditExcludeFromHome] = useState(false);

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

  useEffect(() => {
    if (feedData) {
      setEditTitle(feedData.title);
      setEditUrl(feedData.url);
      setEditPollInterval(feedData.poll_interval);
      setEditExcludeFromHome(feedData.exclude_from_home);
    }
  }, [feedData]);

  const updateFeedMutation = useMutation({
    mutationFn: async (body: { title?: string; url?: string; poll_interval?: number; exclude_from_home?: boolean }) => {
      const res = await api.patch(`/feeds/${feedId}`, body);
      return res.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feed", feedId] });
      void queryClient.invalidateQueries({ queryKey: ["feeds"] });
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      setSaveMsg({ type: "success", text: "Settings saved" });
      setTimeout(() => setSaveMsg(null), 3000);
    },
    onError: () => {
      setSaveMsg({ type: "error", text: "Failed to save settings" });
    },
  });

  const unsubscribeMutation = useMutation({
    mutationFn: () => api.delete(`/feeds/${feedId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feeds"] });
      navigate("/");
    },
  });

  function handleSave() {
    const updates: Record<string, unknown> = {};
    if (editTitle !== feedData?.title) updates.title = editTitle;
    if (editUrl !== feedData?.url) updates.url = editUrl;
    if (editPollInterval !== feedData?.poll_interval) updates.poll_interval = editPollInterval;
    if (editExcludeFromHome !== feedData?.exclude_from_home) updates.exclude_from_home = editExcludeFromHome;
    if (Object.keys(updates).length === 0) {
      setSaveMsg({ type: "success", text: "No changes to save" });
      setTimeout(() => setSaveMsg(null), 3000);
      return;
    }
    updateFeedMutation.mutate(updates);
  }

  const allPapers = data?.papers ?? [];
  const papers = showRead ? allPapers : allPapers.filter((p) => !p.is_read);
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const unreadCount = allPapers.filter((p) => !p.is_read).length;

  // Dismiss all papers on current page
  const dismissAllMutation = useMutation({
    mutationFn: async () => {
      const unread = allPapers.filter((p) => !p.is_read && !p.is_dismissed && !p.is_in_reading_list);
      await Promise.all(
        unread.map((p) => api.patch(`/papers/${p.id}/state`, { is_dismissed: true }))
      );
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feed-papers"] });
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      void queryClient.invalidateQueries({ queryKey: ["sidebar-counts"] });
    },
  });

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">{feedData?.title ?? "Feed"}</h1>
        <button
          className={`feed-settings-btn ${showSettings ? "active" : ""}`}
          onClick={() => setShowSettings((v) => !v)}
        >
          <svg width="16" height="16" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M11.49 3.17c-.38-1.56-2.6-1.56-2.98 0a1.532 1.532 0 01-2.286.948c-1.372-.836-2.942.734-2.106 2.106.54.886.061 2.042-.947 2.287-1.561.379-1.561 2.6 0 2.978a1.532 1.532 0 01.947 2.287c-.836 1.372.734 2.942 2.106 2.106a1.532 1.532 0 012.287.947c.379 1.561 2.6 1.561 2.978 0a1.533 1.533 0 012.287-.947c1.372.836 2.942-.734 2.106-2.106a1.533 1.533 0 01.947-2.287c1.561-.379 1.561-2.6 0-2.978a1.532 1.532 0 01-.947-2.287c.836-1.372-.734-2.942-2.106-2.106a1.532 1.532 0 01-2.287-.947zM10 13a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
          </svg>
          Settings
        </button>
      </div>

      {showSettings && feedData && (
        <div className="feed-settings-panel">
          <h3>Feed Settings</h3>

          <div className="feed-settings-grid">
            <div className="feed-settings-field">
              <label>Title</label>
              <input
                className="modal-input"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
              />
            </div>

            <div className="feed-settings-field">
              <label>Feed URL</label>
              <input
                className="modal-input"
                value={editUrl}
                onChange={(e) => setEditUrl(e.target.value)}
              />
            </div>

            <div className="feed-settings-field">
              <label>Poll Interval</label>
              <select
                className="modal-input"
                value={editPollInterval}
                onChange={(e) => setEditPollInterval(Number(e.target.value))}
              >
                <option value={5}>Every 5 minutes</option>
                <option value={15}>Every 15 minutes</option>
                <option value={30}>Every 30 minutes</option>
                <option value={60}>Every hour</option>
                <option value={360}>Every 6 hours</option>
                <option value={1440}>Every 24 hours</option>
              </select>
            </div>

            <div className="feed-settings-field">
              <label className="feed-checkbox-label">
                <input
                  type="checkbox"
                  checked={editExcludeFromHome}
                  onChange={(e) => setEditExcludeFromHome(e.target.checked)}
                />
                <span>Hide from home feed</span>
              </label>
              <span className="feed-settings-hint">
                Papers from this source won't appear on your main feed
              </span>
            </div>

            <div className="feed-settings-readonly">
              <div>
                <span className="feed-settings-label">Type</span>
                <span className="feed-badge">{feedData.feed_type}</span>
              </div>
              {feedData.description && (
                <div>
                  <span className="feed-settings-label">Description</span>
                  <span className="feed-settings-value">{feedData.description}</span>
                </div>
              )}
              <div>
                <span className="feed-settings-label">Last polled</span>
                <span className="feed-settings-value">
                  {feedData.last_polled_at
                    ? new Date(feedData.last_polled_at).toLocaleString()
                    : "Never"}
                </span>
              </div>
              {feedData.error_count > 0 && (
                <div>
                  <span className="feed-settings-label">Errors</span>
                  <span className="feed-settings-value feed-error-count">
                    {feedData.error_count} consecutive errors
                  </span>
                </div>
              )}
            </div>
          </div>

          {saveMsg && (
            <div className={`feed-save-msg ${saveMsg.type}`}>
              {saveMsg.text}
            </div>
          )}

          <div className="feed-settings-actions">
            <button
              className="modal-submit-btn"
              onClick={handleSave}
              disabled={updateFeedMutation.isPending}
            >
              {updateFeedMutation.isPending ? "Saving..." : "Save Changes"}
            </button>
          </div>

          <div className="feed-unsubscribe-section">
            <div className="feed-unsubscribe-divider" />
            {!showUnsubConfirm ? (
              <button
                className="feed-unsubscribe-btn"
                onClick={() => setShowUnsubConfirm(true)}
              >
                Unsubscribe from this feed
              </button>
            ) : (
              <div className="feed-confirm-box">
                <p>Are you sure? This will remove the feed from your subscriptions.</p>
                <div className="feed-confirm-actions">
                  <button
                    className="modal-cancel-btn"
                    onClick={() => setShowUnsubConfirm(false)}
                  >
                    Cancel
                  </button>
                  <button
                    className="feed-unsubscribe-btn-confirm"
                    onClick={() => unsubscribeMutation.mutate()}
                    disabled={unsubscribeMutation.isPending}
                  >
                    {unsubscribeMutation.isPending ? "Removing..." : "Yes, Unsubscribe"}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="feed-toolbar">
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
        <div className="filter-bar-spacer" />
        <button
          className="mark-all-read-btn"
          onClick={() => dismissAllMutation.mutate()}
          disabled={dismissAllMutation.isPending || unreadCount === 0}
        >
          {dismissAllMutation.isPending ? "Dismissing..." : "Dismiss all"}
        </button>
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
