import { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import { useAuth } from "../hooks/useAuth";
import { useTimeline } from "../hooks/useTimeline";
import { timeAgo } from "../utils/timeAgo";
import PaperCard from "../components/PaperCard";
import RecommendPaperModal from "../components/RecommendPaperModal";
import PdfUploadButton from "../components/PdfUploadButton";
import PdfViewer from "../components/PdfViewer";
import type { Feed, Lab, Paper } from "../types";
import "./LabPage.css";

function getInitials(name: string): string {
  return name
    .split(" ")
    .map((n) => n[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

function getAvatarColor(name: string): string {
  const colors = ["#e85d04", "#2563eb", "#16a34a", "#dc2626", "#8b5cf6", "#d97706"];
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }
  return colors[Math.abs(hash) % colors.length];
}

interface LabMember {
  user_id: string;
  display_name: string;
  role: "admin" | "member";
}

interface LabFeed {
  id: string;
  title: string;
  url: string;
}

interface Recommendation {
  id: string;
  paper_id: string;
  title: string;
  doi: string | null;
  url: string | null;
  recommended_by: string;
  recommender_id: string;
  note: string | null;
  created_at: string;
}

export default function LabPage() {
  const { labId } = useParams<{ labId: string }>();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<"feed" | "recommendations">("feed");
  const [showManage, setShowManage] = useState(false);
  const [showRecommendModal, setShowRecommendModal] = useState(false);
  const [inviteLink, setInviteLink] = useState<string | null>(null);
  const [selectedFeedId, setSelectedFeedId] = useState("");
  const [pdfViewer, setPdfViewer] = useState<{ pdfId: string; title: string } | null>(null);
  const [editLabName, setEditLabName] = useState("");
  const [editLabDescription, setEditLabDescription] = useState("");
  const [labSaveMsg, setLabSaveMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showRead, setShowRead] = useState(false);

  const navigate = useNavigate();

  // Fetch lab details
  const { data: lab } = useQuery<Lab>({
    queryKey: ["lab", labId],
    queryFn: async () => {
      const res = await api.get(`/labs/${labId}`);
      return res.data;
    },
    enabled: !!labId,
  });

  useEffect(() => {
    if (lab) {
      setEditLabName(lab.name);
      setEditLabDescription(lab.description ?? "");
    }
  }, [lab]);

  // Fetch lab members
  const { data: membersData } = useQuery<{ members: LabMember[] }>({
    queryKey: ["lab-members", labId],
    queryFn: async () => {
      const res = await api.get(`/labs/${labId}/members`);
      return res.data;
    },
    enabled: !!labId,
  });

  // Fetch lab feeds
  const { data: labFeedsData } = useQuery<{ feeds: LabFeed[] }>({
    queryKey: ["lab-feeds", labId],
    queryFn: async () => {
      const res = await api.get(`/labs/${labId}/feeds`);
      return res.data;
    },
    enabled: !!labId,
  });

  // Fetch user's personal feeds (for the picker)
  const { data: userFeedsData } = useQuery<{ feeds: Feed[] }>({
    queryKey: ["feeds"],
    queryFn: async () => {
      const res = await api.get("/feeds");
      return res.data;
    },
  });

  // Use timeline for feed tab — server-side filtering by lab_id
  const {
    items: timelineItems,
    isLoading: timelineLoading,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    lastVisitedAt,
  } = useTimeline(labId ? { lab_id: labId } : {});

  // Fetch recommendations
  const { data: recsData, isLoading: recsLoading } = useQuery<{ recommendations: Recommendation[] }>({
    queryKey: ["lab-recommendations", labId],
    queryFn: async () => {
      const res = await api.get(`/labs/${labId}/recommendations`);
      return res.data;
    },
    enabled: !!labId && activeTab === "recommendations",
  });

  const recommendations = recsData?.recommendations ?? [];
  const members = membersData?.members ?? [];
  const labFeeds = labFeedsData?.feeds ?? [];
  const userFeeds = userFeedsData?.feeds ?? [];

  // Timeline is already filtered server-side by lab_id
  const allLabFeedItems = timelineItems;
  const labFeedItems = showRead
    ? allLabFeedItems
    : allLabFeedItems.filter((item) => !item.is_read && !item.is_dismissed && !item.is_in_reading_list);
  const labUnreadCount = allLabFeedItems.filter(
    (item) => !item.is_read && !item.is_dismissed && !item.is_in_reading_list
  ).length;

  // Positive framing: count unread papers published in the last 24 hours
  const newTodayCount = useMemo(() => {
    const oneDayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
    return allLabFeedItems.filter(
      (p) => !p.is_read && !p.is_dismissed && !p.is_in_reading_list && p.published_at && new Date(p.published_at) > oneDayAgo
    ).length;
  }, [allLabFeedItems]);

  const labSubtitle = newTodayCount > 0
    ? `${newTodayCount} new today`
    : labUnreadCount > 0
      ? `${labUnreadCount} to read`
      : null;

  // Compute "new since last visit" divider index
  const newSinceDividerIndex = useMemo(() => {
    if (!lastVisitedAt || labFeedItems.length === 0) return -1;
    const visitDate = new Date(lastVisitedAt);
    for (let i = 0; i < labFeedItems.length; i++) {
      const paperTime = labFeedItems[i].timestamp || labFeedItems[i].published_at;
      if (paperTime && new Date(paperTime) <= visitDate) {
        return i > 0 ? i : -1;
      }
    }
    return -1;
  }, [lastVisitedAt, labFeedItems]);

  // Fetch lab signals for visible papers
  const visiblePaperIds = useMemo(() => {
    return [...new Set(labFeedItems.slice(0, 30).map((p) => p.id))].join(",");
  }, [labFeedItems]);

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

  // Dismiss all lab feed items
  const dismissAllLabMutation = useMutation({
    mutationFn: async () => {
      const unread = allLabFeedItems.filter((item) => !item.is_read && !item.is_dismissed && !item.is_in_reading_list);
      await Promise.all(
        unread.map((p) => api.patch(`/papers/${p.id}/state`, { is_dismissed: true }))
      );
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      void queryClient.invalidateQueries({ queryKey: ["sidebar-counts"] });
    },
  });

  // Feeds the user subscribes to that are NOT already in this lab
  const labFeedIds = new Set(labFeeds.map((f) => f.id));
  const availableFeeds = userFeeds.filter((f) => !labFeedIds.has(f.id));

  // Check if current user is admin
  const isAdmin = members.some((m) => m.user_id === user?.id && m.role === "admin");

  // Invite mutation
  const inviteMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post(`/labs/${labId}/members/invite`);
      return res.data as { invite_link: string };
    },
    onSuccess: (data) => {
      setInviteLink(data.invite_link);
    },
  });

  // Delete recommendation mutation
  const deleteRecMutation = useMutation({
    mutationFn: (recId: string) => api.delete(`/labs/${labId}/recommendations/${recId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lab-recommendations", labId] });
    },
  });

  // Add feed to lab mutation
  const addFeedMutation = useMutation({
    mutationFn: () => api.post(`/labs/${labId}/feeds`, { feed_id: selectedFeedId }),
    onSuccess: () => {
      setSelectedFeedId("");
      void queryClient.invalidateQueries({ queryKey: ["lab-feeds", labId] });
    },
  });

  // Remove feed from lab mutation
  const removeFeedMutation = useMutation({
    mutationFn: (feedId: string) => api.delete(`/labs/${labId}/feeds/${feedId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lab-feeds", labId] });
    },
  });

  const updateLabMutation = useMutation({
    mutationFn: async (body: { name?: string; description?: string }) => {
      const res = await api.patch(`/labs/${labId}`, body);
      return res.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lab", labId] });
      void queryClient.invalidateQueries({ queryKey: ["labs"] });
      setLabSaveMsg({ type: "success", text: "Lab details saved" });
      setTimeout(() => setLabSaveMsg(null), 3000);
    },
    onError: () => {
      setLabSaveMsg({ type: "error", text: "Failed to save" });
    },
  });

  const deleteLabMutation = useMutation({
    mutationFn: () => api.delete(`/labs/${labId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["labs"] });
      navigate("/");
    },
  });

  // Promote/demote member mutation
  const changeRoleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      api.patch(`/labs/${labId}/members/${userId}`, { role }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lab-members", labId] });
    },
  });

  function handleLabSave() {
    const updates: Record<string, string> = {};
    if (editLabName !== lab?.name) updates.name = editLabName;
    if (editLabDescription !== (lab?.description ?? "")) updates.description = editLabDescription;
    if (Object.keys(updates).length === 0) {
      setLabSaveMsg({ type: "success", text: "No changes to save" });
      setTimeout(() => setLabSaveMsg(null), 3000);
      return;
    }
    updateLabMutation.mutate(updates);
  }

  function handleCopyInvite() {
    if (inviteLink) {
      void navigator.clipboard.writeText(inviteLink);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }

  return (
    <div>
      {/* Lab Header */}
      <div className="lab-header">
        <div className="lab-header-info">
          <h1 className="lab-name">{lab?.name ?? "Lab"}</h1>
          {labSubtitle && <p className="lab-subtitle-positive">{labSubtitle}</p>}
          {lab?.description && <p className="lab-description">{lab.description}</p>}
          <div className="lab-members-avatars">
            {members.slice(0, 5).map((m) => (
              <div
                key={m.user_id}
                className="member-avatar"
                style={{ background: getAvatarColor(m.display_name) }}
                title={m.display_name}
              >
                {getInitials(m.display_name)}
              </div>
            ))}
            {members.length > 5 && (
              <div className="member-avatar member-avatar-overflow">
                +{members.length - 5}
              </div>
            )}
            <span className="lab-member-count-text">
              {lab?.member_count ?? members.length} members
            </span>
          </div>
        </div>
        <button className={`lab-manage-btn ${showManage ? "active" : ""}`} onClick={() => setShowManage((v) => !v)}>
          Manage
        </button>
      </div>

      {/* Settings Panel (inline) */}
      {showManage && (
        <div className="lab-settings-panel">
          <h3>Lab Settings</h3>

          {/* Lab Details (admin only) */}
          {isAdmin && (
            <div className="lab-settings-section">
              <h4>Lab Details</h4>
              <div className="lab-details-edit">
                <div className="feed-settings-field">
                  <label>Name</label>
                  <input
                    className="modal-input"
                    value={editLabName}
                    onChange={(e) => setEditLabName(e.target.value)}
                  />
                </div>
                <div className="feed-settings-field">
                  <label>Description</label>
                  <textarea
                    className="modal-input lab-details-textarea"
                    value={editLabDescription}
                    onChange={(e) => setEditLabDescription(e.target.value)}
                    rows={3}
                  />
                </div>
                {labSaveMsg && (
                  <div className={`feed-save-msg ${labSaveMsg.type}`}>
                    {labSaveMsg.text}
                  </div>
                )}
                <div className="feed-settings-actions">
                  <button
                    className="modal-submit-btn"
                    onClick={handleLabSave}
                    disabled={!editLabName.trim() || updateLabMutation.isPending}
                  >
                    {updateLabMutation.isPending ? "Saving..." : "Save Details"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Members */}
          <div className="lab-settings-section">
            <h4>Members</h4>
            <div className="lab-members-list">
              {members.map((member) => (
                <div key={member.user_id} className="lab-member-row">
                  <div className="lab-member-info">
                    <span>{member.display_name}</span>
                    <span
                      className={`lab-member-role ${
                        member.role === "admin" ? "role-admin" : "role-member"
                      }`}
                    >
                      {member.role}
                    </span>
                  </div>
                  {isAdmin && member.user_id !== user?.id && (
                    <div className="lab-member-actions">
                      <button
                        className="lab-member-action-btn"
                        onClick={() =>
                          changeRoleMutation.mutate({
                            userId: member.user_id,
                            role: member.role === "admin" ? "member" : "admin",
                          })
                        }
                      >
                        {member.role === "admin" ? "Demote" : "Promote"}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* Invite */}
            <div className="lab-invite-row">
              <button
                className="lab-invite-btn"
                onClick={() => inviteMutation.mutate()}
                disabled={inviteMutation.isPending}
              >
                {inviteMutation.isPending ? "Generating..." : "Generate Invite Link"}
              </button>
              {inviteLink && (
                <>
                  <span className="lab-invite-link">{inviteLink}</span>
                  <button className="lab-invite-copy-btn" onClick={handleCopyInvite}>
                    {copied ? "Copied!" : "Copy"}
                  </button>
                </>
              )}
            </div>
          </div>

          {/* Feeds Management */}
          <div className="lab-settings-section">
            <h4>Feeds</h4>
            <div className="lab-feeds-list">
              {labFeeds.map((feed) => (
                <div key={feed.id} className="lab-feed-row">
                  <span>{feed.title}</span>
                  {isAdmin && (
                    <button
                      className="lab-member-action-btn danger"
                      onClick={() => removeFeedMutation.mutate(feed.id)}
                    >
                      Remove
                    </button>
                  )}
                </div>
              ))}
              {labFeeds.length === 0 && (
                <span style={{ fontSize: 13, color: "var(--color-text-secondary)" }}>
                  No feeds added yet
                </span>
              )}
            </div>
            <div className="lab-add-feed-row">
              <select
                className="lab-add-feed-select"
                value={selectedFeedId}
                onChange={(e) => setSelectedFeedId(e.target.value)}
                disabled={availableFeeds.length === 0}
              >
                <option value="">
                  {availableFeeds.length === 0
                    ? "All your feeds are already added"
                    : "Select a feed to add…"}
                </option>
                {availableFeeds.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.title}
                  </option>
                ))}
              </select>
              <button
                className="lab-add-feed-btn"
                onClick={() => addFeedMutation.mutate()}
                disabled={addFeedMutation.isPending || !selectedFeedId}
              >
                {addFeedMutation.isPending ? "Adding..." : "Add"}
              </button>
            </div>
          </div>

          {/* Delete Lab (admin only) */}
          {isAdmin && (
            <div className="lab-settings-section lab-delete-section">
              <h4>Danger Zone</h4>
              {!showDeleteConfirm ? (
                <button
                  className="lab-delete-btn"
                  onClick={() => setShowDeleteConfirm(true)}
                >
                  Delete this lab
                </button>
              ) : (
                <div className="lab-delete-confirm">
                  <p>This will permanently delete the lab and all its data (members, feeds, recommendations). This cannot be undone.</p>
                  <div className="feed-confirm-actions">
                    <button
                      className="modal-cancel-btn"
                      onClick={() => setShowDeleteConfirm(false)}
                    >
                      Cancel
                    </button>
                    <button
                      className="feed-unsubscribe-btn-confirm"
                      onClick={() => deleteLabMutation.mutate()}
                      disabled={deleteLabMutation.isPending}
                    >
                      {deleteLabMutation.isPending ? "Deleting..." : "Yes, Delete Lab"}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="lab-tabs">
        <button
          className={`lab-tab ${activeTab === "feed" ? "active" : ""}`}
          onClick={() => setActiveTab("feed")}
        >
          Feed
        </button>
        <button
          className={`lab-tab ${activeTab === "recommendations" ? "active" : ""}`}
          onClick={() => setActiveTab("recommendations")}
        >
          Recommendations
        </button>
      </div>

      {/* Feed Tab */}
      {activeTab === "feed" && (
        <>
          <div className="feed-toolbar">
            <button
              className={`filter-chip ${!showRead ? "active" : ""}`}
              onClick={() => setShowRead(false)}
            >
              Unread{labUnreadCount > 0 ? ` (${labUnreadCount})` : ""}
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
              onClick={() => dismissAllLabMutation.mutate()}
              disabled={dismissAllLabMutation.isPending || labUnreadCount === 0}
            >
              {dismissAllLabMutation.isPending ? "Dismissing..." : "Dismiss all"}
            </button>
          </div>

          {timelineLoading && (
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

          {!timelineLoading && labFeedItems.length === 0 && (
            <div className="timeline-empty">
              <p>No papers in this lab yet</p>
              <p className="timeline-empty-sub">
                Add RSS feeds to this lab or recommend papers to get started.
              </p>
            </div>
          )}

          <div className="paper-list">
            {labFeedItems.map((paper: Paper, index: number) => (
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

          {/* Infinite scroll sentinel */}
          {hasNextPage && (
            <div ref={sentinelRef} className="timeline-load-more">
              {isFetchingNextPage && <span>Loading more...</span>}
            </div>
          )}
        </>
      )}

      {/* Recommendations Tab */}
      {activeTab === "recommendations" && (
        <>
          <div className="lab-rec-actions">
            <button
              className="lab-rec-btn"
              onClick={() => setShowRecommendModal(true)}
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path
                  fillRule="evenodd"
                  d="M10 3a1 1 0 011 1v5h5a1 1 0 110 2h-5v5a1 1 0 11-2 0v-5H4a1 1 0 110-2h5V4a1 1 0 011-1z"
                  clipRule="evenodd"
                />
              </svg>
              Recommend a Paper
            </button>
            {labId && <PdfUploadButton labId={labId} />}
          </div>

          {recsLoading && (
            <div className="timeline-skeleton">
              {[1, 2, 3].map((i) => (
                <div key={i} className="skeleton-card">
                  <div className="skeleton-line skeleton-title" />
                  <div className="skeleton-line skeleton-meta" />
                </div>
              ))}
            </div>
          )}

          {!recsLoading && recommendations.length === 0 && (
            <div className="timeline-empty">
              <p>No recommendations yet</p>
              <p className="timeline-empty-sub">
                Be the first to recommend a paper to this lab.
              </p>
            </div>
          )}

          <div className="paper-list">
            {recommendations.map((rec) => (
              <div key={rec.id} className="rec-card-social">
                <div className="rec-avatar" style={{ background: getAvatarColor(rec.recommended_by) }}>
                  {getInitials(rec.recommended_by)}
                </div>
                <div className="rec-content">
                  <div className="rec-attribution">
                    <span className="rec-author-name">{rec.recommended_by}</span>
                    <span className="rec-time">{timeAgo(rec.created_at)}</span>
                  </div>
                  <h4 className="rec-card-title">
                    {rec.url ? (
                      <a href={rec.url} target="_blank" rel="noopener noreferrer">{rec.title}</a>
                    ) : (
                      rec.title
                    )}
                  </h4>
                  {rec.note && <blockquote className="rec-card-note">{rec.note}</blockquote>}
                  {rec.doi && <span className="rec-doi">{rec.doi}</span>}
                </div>
                {(rec.recommender_id === user?.id || isAdmin) && (
                  <button
                    className="rec-delete-btn"
                    onClick={() => deleteRecMutation.mutate(rec.id)}
                    disabled={deleteRecMutation.isPending}
                    title="Delete recommendation"
                  >
                    <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                      <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
                    </svg>
                  </button>
                )}
              </div>
            ))}
          </div>
        </>
      )}

      {/* Recommend Paper Modal */}
      {showRecommendModal && labId && (
        <RecommendPaperModal
          labId={labId}
          onClose={() => setShowRecommendModal(false)}
        />
      )}

      {/* PDF Viewer Overlay */}
      {pdfViewer && labId && (
        <PdfViewer
          labId={labId}
          pdfId={pdfViewer.pdfId}
          title={pdfViewer.title}
          onClose={() => setPdfViewer(null)}
        />
      )}
    </div>
  );
}
