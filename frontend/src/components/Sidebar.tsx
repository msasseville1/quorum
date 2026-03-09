import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import api from "../api/client";
import AddFeedModal from "./AddFeedModal";
import CreateLabModal from "./CreateLabModal";
import QuorumLogo from "./QuorumLogo";
import type { Feed, Lab } from "../types";
import "./Sidebar.css";

interface SidebarCounts {
  feeds: Record<string, number>;
  labs: Record<string, number>;
  reading_list: number;
}

export default function Sidebar() {
  const [showAddFeed, setShowAddFeed] = useState(false);
  const [showCreateLab, setShowCreateLab] = useState(false);
  const [feedsOpen, setFeedsOpen] = useState(true);
  const [labsOpen, setLabsOpen] = useState(true);

  const { data: feedsData } = useQuery<{ feeds: Feed[] }>({
    queryKey: ["feeds"],
    queryFn: async () => {
      const res = await api.get("/feeds");
      return res.data;
    },
  });

  const { data: labsData } = useQuery<{ labs: Lab[] }>({
    queryKey: ["labs"],
    queryFn: async () => {
      const res = await api.get("/labs");
      return res.data;
    },
  });

  // Sidebar unread counts per feed and lab
  const { data: counts } = useQuery<SidebarCounts>({
    queryKey: ["sidebar-counts"],
    queryFn: async () => {
      const res = await api.get("/papers/sidebar-counts");
      return res.data;
    },
    refetchInterval: 60_000, // Refresh every minute
  });

  // Reading streak
  const { data: streakData } = useQuery<{ streak: number }>({
    queryKey: ["reading-streak"],
    queryFn: async () => {
      const res = await api.get("/papers/streak");
      return res.data;
    },
    staleTime: 5 * 60_000,
  });

  const feeds = feedsData?.feeds ?? [];
  const labs = labsData?.labs ?? [];
  const streak = streakData?.streak ?? 0;
  const readingListCount = counts?.reading_list ?? 0;

  return (
    <>
      <aside className="sidebar">
        <div className="sidebar-logo">
          <NavLink to="/" className="sidebar-brand-link">
            <span className="sidebar-brand-icon">
              <QuorumLogo size={20} />
            </span>
            <h2 className="sidebar-brand-name">Quorum</h2>
          </NavLink>
        </div>

        <nav className="sidebar-nav">
          <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <svg className="nav-icon" viewBox="0 0 20 20" fill="currentColor" width="18" height="18">
              <path d="M10.707 2.293a1 1 0 00-1.414 0l-7 7a1 1 0 001.414 1.414L4 10.414V17a1 1 0 001 1h2a1 1 0 001-1v-2a1 1 0 011-1h2a1 1 0 011 1v2a1 1 0 001 1h2a1 1 0 001-1v-6.586l.293.293a1 1 0 001.414-1.414l-7-7z" />
            </svg>
            All Feed
          </NavLink>

          <NavLink to="/reading-list" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <svg className="nav-icon" viewBox="0 0 20 20" fill="currentColor" width="18" height="18">
              <path d="M5 4a2 2 0 012-2h6a2 2 0 012 2v14l-5-2.5L5 18V4z" />
            </svg>
            Reading List
            {readingListCount > 0 && (
              <span className="nav-badge">{readingListCount}</span>
            )}
          </NavLink>

          <div className="sidebar-section">
            <button className="sidebar-section-header" onClick={() => setFeedsOpen(!feedsOpen)}>
              <span className="sidebar-section-title">My Feeds</span>
              <div className="sidebar-section-right">
                <button
                  className="add-btn"
                  title="Add Feed"
                  onClick={(e) => {
                    e.stopPropagation();
                    setShowAddFeed(true);
                  }}
                >
                  <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                    <path
                      fillRule="evenodd"
                      d="M10 3a1 1 0 011 1v5h5a1 1 0 110 2h-5v5a1 1 0 11-2 0v-5H4a1 1 0 110-2h5V4a1 1 0 011-1z"
                      clipRule="evenodd"
                    />
                  </svg>
                </button>
                <svg className={`sidebar-chevron ${feedsOpen ? "open" : ""}`} viewBox="0 0 20 20" fill="currentColor" width="12" height="12">
                  <path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd" />
                </svg>
              </div>
            </button>
            <div className={`sidebar-section-list ${feedsOpen ? "expanded" : "collapsed"}`}>
              {feeds.length === 0 && <span className="sidebar-empty">No feeds yet</span>}
              {feeds.map((feed) => {
                const unread = counts?.feeds[feed.id] ?? 0;
                return (
                  <NavLink
                    key={feed.id}
                    to={`/feeds/${feed.id}`}
                    className={({ isActive }) => `nav-link nav-link-sub ${isActive ? "active" : ""}`}
                  >
                    <svg className="nav-icon" viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                      <path d="M5 3a1 1 0 000 2c5.523 0 10 4.477 10 10a1 1 0 102 0C17 8.373 11.627 3 5 3z" />
                      <path d="M4 9a1 1 0 011-1 8 8 0 018 8 1 1 0 11-2 0 6 6 0 00-6-6 1 1 0 01-1-1z" />
                      <path d="M3 15a2 2 0 114 0 2 2 0 01-4 0z" />
                    </svg>
                    {feed.title}
                    {unread > 0 && (
                      <span className="nav-badge">{unread > 99 ? "99+" : unread}</span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>

          <div className="sidebar-section">
            <button className="sidebar-section-header" onClick={() => setLabsOpen(!labsOpen)}>
              <span className="sidebar-section-title">Labs</span>
              <div className="sidebar-section-right">
                <button
                  className="add-btn"
                  title="Create Lab"
                  onClick={(e) => {
                    e.stopPropagation();
                    setShowCreateLab(true);
                  }}
                >
                  <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                    <path
                      fillRule="evenodd"
                      d="M10 3a1 1 0 011 1v5h5a1 1 0 110 2h-5v5a1 1 0 11-2 0v-5H4a1 1 0 110-2h5V4a1 1 0 011-1z"
                      clipRule="evenodd"
                    />
                  </svg>
                </button>
                <svg className={`sidebar-chevron ${labsOpen ? "open" : ""}`} viewBox="0 0 20 20" fill="currentColor" width="12" height="12">
                  <path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd" />
                </svg>
              </div>
            </button>
            <div className={`sidebar-section-list ${labsOpen ? "expanded" : "collapsed"}`}>
              {labs.length === 0 && <span className="sidebar-empty">No labs yet</span>}
              {labs.map((lab) => {
                const unread = counts?.labs[lab.id] ?? 0;
                return (
                  <NavLink
                    key={lab.id}
                    to={`/labs/${lab.id}`}
                    className={({ isActive }) => `nav-link nav-link-sub ${isActive ? "active" : ""}`}
                  >
                    <svg className="nav-icon" viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
                      <path d="M13 6a3 3 0 11-6 0 3 3 0 016 0zM18 8a2 2 0 11-4 0 2 2 0 014 0zM14 15a4 4 0 00-8 0v3h8v-3zM6 8a2 2 0 11-4 0 2 2 0 014 0zM16 18v-3a5.972 5.972 0 00-.75-2.906A3.005 3.005 0 0119 15v3h-3zM4.75 12.094A5.973 5.973 0 004 15v3H1v-3a3 3 0 013.75-2.906z" />
                    </svg>
                    {lab.name}
                    {unread > 0 && (
                      <span className="nav-badge">{unread > 99 ? "99+" : unread}</span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        </nav>

        <div className="sidebar-footer">
          {streak > 0 && (
            <div className="sidebar-streak">
              <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                <path fillRule="evenodd" d="M12.395 2.553a1 1 0 00-1.45-.385c-.345.23-.614.558-.822.88-.214.33-.403.713-.57 1.116-.334.804-.614 1.768-.84 2.734a31.365 31.365 0 00-.613 3.58 2.64 2.64 0 01-.945-1.067c-.328-.68-.398-1.534-.398-2.654A1 1 0 005.05 6.05 6.981 6.981 0 003 11a7 7 0 1011.95-4.95c-.592-.591-.98-.985-1.348-1.467-.363-.476-.724-1.063-1.207-2.03zM12.12 15.12A3 3 0 017 13s.879.5 2.5.5c0-1 .5-4 1.25-4.5.5 1 .786 1.293 1.371 1.879A2.99 2.99 0 0113 13a2.99 2.99 0 01-.879 2.121z" clipRule="evenodd" />
              </svg>
              {streak}-day streak
            </div>
          )}
          <NavLink to="/settings" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <svg className="nav-icon" viewBox="0 0 20 20" fill="currentColor" width="18" height="18">
              <path
                fillRule="evenodd"
                d="M11.49 3.17c-.38-1.56-2.6-1.56-2.98 0a1.532 1.532 0 01-2.286.948c-1.372-.836-2.942.734-2.106 2.106.54.886.061 2.042-.947 2.287-1.561.379-1.561 2.6 0 2.978a1.532 1.532 0 01.947 2.287c-.836 1.372.734 2.942 2.106 2.106a1.532 1.532 0 012.287.947c.379 1.561 2.6 1.561 2.978 0a1.533 1.533 0 012.287-.947c1.372.836 2.942-.734 2.106-2.106a1.533 1.533 0 01.947-2.287c1.561-.379 1.561-2.6 0-2.978a1.532 1.532 0 01-.947-2.287c.836-1.372-.734-2.942-2.106-2.106a1.532 1.532 0 01-2.287-.947zM10 13a3 3 0 100-6 3 3 0 000 6z"
                clipRule="evenodd"
              />
            </svg>
            Settings
          </NavLink>
        </div>
      </aside>

      {showAddFeed && <AddFeedModal onClose={() => setShowAddFeed(false)} />}
      {showCreateLab && <CreateLabModal onClose={() => setShowCreateLab(false)} />}
    </>
  );
}
