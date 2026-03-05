import { useState, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { Feed } from "../types";
import "./SettingsPage.css";

export default function SettingsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  // Profile state
  const [displayName, setDisplayName] = useState("");
  const [profileMsg, setProfileMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Zotero state
  const [zoteroKey, setZoteroKey] = useState("");
  const [zoteroUserId, setZoteroUserId] = useState("");
  const [zoteroMsg, setZoteroMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Initialize form values from user data
  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name ?? "");
      setZoteroUserId(user.zotero_user_id ?? "");
      // Don't pre-fill the API key - keep it empty (show placeholder with last 4 chars)
    }
  }, [user]);

  // Feeds query
  const { data: feedsData } = useQuery<{ feeds: Feed[] }>({
    queryKey: ["feeds"],
    queryFn: async () => {
      const res = await api.get("/feeds");
      return res.data;
    },
  });

  const feeds = feedsData?.feeds ?? [];

  // Profile save mutation
  const profileMutation = useMutation({
    mutationFn: () => api.patch("/auth/me", { display_name: displayName.trim() }),
    onSuccess: () => {
      setProfileMsg({ type: "success", text: "Profile updated successfully." });
      void queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
      setTimeout(() => setProfileMsg(null), 3000);
    },
    onError: () => {
      setProfileMsg({ type: "error", text: "Failed to update profile." });
      setTimeout(() => setProfileMsg(null), 3000);
    },
  });

  // Zotero save/test mutation
  const zoteroMutation = useMutation({
    mutationFn: () => {
      const payload: Record<string, string> = {};
      if (zoteroKey.trim()) payload.zotero_api_key = zoteroKey.trim();
      if (zoteroUserId.trim()) payload.zotero_user_id = zoteroUserId.trim();
      return api.patch("/auth/me", payload);
    },
    onSuccess: () => {
      setZoteroMsg({ type: "success", text: "Zotero settings saved and connection verified." });
      setZoteroKey("");
      void queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
      setTimeout(() => setZoteroMsg(null), 3000);
    },
    onError: () => {
      setZoteroMsg({ type: "error", text: "Failed to save Zotero settings. Please check your credentials." });
      setTimeout(() => setZoteroMsg(null), 3000);
    },
  });

  // Unsubscribe from feed mutation
  const unsubscribeMutation = useMutation({
    mutationFn: (feedId: string) => api.delete(`/feeds/${feedId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feeds"] });
    },
  });

  function handleProfileSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!displayName.trim()) return;
    profileMutation.mutate();
  }

  function handleZoteroSubmit(e: React.FormEvent) {
    e.preventDefault();
    zoteroMutation.mutate();
  }

  // Mask API key — show only last 4 chars if set
  const maskedKey = user?.zotero_api_key
    ? "****" + user.zotero_api_key.slice(-4)
    : "";

  const isZoteroConnected = !!user?.zotero_api_key && !!user?.zotero_user_id;

  // OAuth provider badge class
  function providerBadgeClass(provider: string) {
    switch (provider) {
      case "google":
        return "settings-badge settings-badge-google";
      case "github":
        return "settings-badge settings-badge-github";
      case "orcid":
        return "settings-badge settings-badge-orcid";
      default:
        return "settings-badge";
    }
  }

  return (
    <div className="settings-page">
      <h1 className="page-title">Settings</h1>

      {/* Profile Section */}
      <div className="settings-section">
        <h2>Profile</h2>
        <form className="settings-form" onSubmit={handleProfileSubmit}>
          <div className="settings-field">
            <label className="settings-label">Display Name</label>
            <input
              className="settings-input"
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Your display name"
            />
          </div>

          <div className="settings-field">
            <label className="settings-label">Email</label>
            <input
              className="settings-input"
              type="email"
              value={user?.email ?? ""}
              readOnly
            />
          </div>

          <div className="settings-field">
            <label className="settings-label">OAuth Provider</label>
            <div>
              <span className={providerBadgeClass(user?.oauth_provider ?? "")}>
                {user?.oauth_provider ?? "unknown"}
              </span>
            </div>
          </div>

          {profileMsg && (
            <div className={profileMsg.type === "success" ? "settings-success" : "settings-error"}>
              {profileMsg.text}
            </div>
          )}

          <button
            type="submit"
            className="settings-save-btn"
            disabled={profileMutation.isPending || !displayName.trim()}
          >
            {profileMutation.isPending ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </div>

      {/* Zotero Connection Section */}
      <div className="settings-section">
        <h2>Zotero Connection</h2>
        <form className="settings-form" onSubmit={handleZoteroSubmit}>
          <div className="settings-field">
            <label className="settings-label">Status</label>
            <div className="zotero-status">
              <span
                className={`zotero-status-dot ${isZoteroConnected ? "connected" : "disconnected"}`}
              />
              {isZoteroConnected ? "Connected" : "Not connected"}
            </div>
          </div>

          <div className="settings-field">
            <label className="settings-label">Zotero API Key</label>
            <input
              className="settings-input"
              type="password"
              value={zoteroKey}
              onChange={(e) => setZoteroKey(e.target.value)}
              placeholder={maskedKey || "Enter your Zotero API key"}
            />
          </div>

          <div className="settings-field">
            <label className="settings-label">Zotero User ID</label>
            <input
              className="settings-input"
              type="text"
              value={zoteroUserId}
              onChange={(e) => setZoteroUserId(e.target.value)}
              placeholder="Your Zotero user ID"
            />
          </div>

          <div>
            <a
              className="zotero-link"
              href="https://www.zotero.org/settings/keys"
              target="_blank"
              rel="noopener noreferrer"
            >
              Get your API key at zotero.org/settings/keys
            </a>
          </div>

          {zoteroMsg && (
            <div className={zoteroMsg.type === "success" ? "settings-success" : "settings-error"}>
              {zoteroMsg.text}
            </div>
          )}

          <div className="settings-btn-row">
            <button
              type="submit"
              className="settings-test-btn"
              disabled={zoteroMutation.isPending}
            >
              {zoteroMutation.isPending ? "Testing..." : "Test Connection"}
            </button>
          </div>
        </form>
      </div>

      {/* My Feeds Section */}
      <div className="settings-section">
        <h2>My Feeds</h2>
        <div className="settings-feeds-list">
          {feeds.length === 0 && (
            <span className="settings-feeds-empty">No feeds subscribed yet.</span>
          )}
          {feeds.map((feed) => (
            <div key={feed.id} className="settings-feed-row">
              <div className="settings-feed-info">
                <span className="settings-feed-title">{feed.title}</span>
                <span className="settings-feed-url">{feed.url}</span>
              </div>
              <button
                className="settings-unsubscribe-btn"
                onClick={() => unsubscribeMutation.mutate(feed.id)}
                disabled={unsubscribeMutation.isPending}
              >
                Unsubscribe
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
