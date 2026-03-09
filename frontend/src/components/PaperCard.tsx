import { useState, useRef, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import { useAuth } from "../hooks/useAuth";
import { timeAgo } from "../utils/timeAgo";
import type { Paper } from "../types";
import "./PaperCard.css";

interface LabSignal {
  read_count: number;
  saved_by: string[];
}

interface PaperCardProps {
  paper: Paper;
  labSignal?: LabSignal;
  mode?: "feed" | "reading-list";
}

export default function PaperCard({ paper, labSignal, mode = "feed" }: PaperCardProps) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [zoteroOpen, setZoteroOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const abstractRef = useRef<HTMLDivElement>(null);
  const [isClamped, setIsClamped] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Check Unpaywall for open access PDF when DOI is available and no feed-level PDF URL exists
  const needsUnpaywall = !!paper.doi && !paper.full_text_url;

  interface OaLocation {
    url?: string;
    url_for_pdf?: string;
    url_for_landing_page?: string;
    host_type?: string;
  }

  interface UnpaywallResponse {
    is_oa?: boolean;
    best_oa_location?: OaLocation;
    oa_locations?: OaLocation[];
  }

  const { data: oaData } = useQuery<UnpaywallResponse | null>({
    queryKey: ["unpaywall", paper.doi],
    queryFn: () =>
      fetch(`https://api.unpaywall.org/v2/${paper.doi}?email=quorum@example.com`)
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null),
    enabled: needsUnpaywall,
    staleTime: 24 * 60 * 60 * 1000,
    retry: false,
  });

  // Extract the best OA URL from Unpaywall response:
  // 1. best_oa_location.url_for_pdf (direct PDF)
  // 2. Any oa_location with url_for_pdf (scan alternatives — e.g. PMC, arXiv)
  // 3. best_oa_location.url (may be a landing page, but still OA accessible)
  const oaUrl = (() => {
    if (!oaData?.is_oa) return null;
    // Prefer direct PDF from best location
    if (oaData.best_oa_location?.url_for_pdf) return oaData.best_oa_location.url_for_pdf;
    // Scan all OA locations for any direct PDF
    const pdfLoc = oaData.oa_locations?.find((loc) => loc.url_for_pdf);
    if (pdfLoc?.url_for_pdf) return pdfLoc.url_for_pdf;
    // Fall back to best location URL (landing page with OA access)
    if (oaData.best_oa_location?.url) return oaData.best_oa_location.url;
    return null;
  })();

  // Resolve full-text URL: prefer feed-level PDF (arXiv), then Unpaywall OA
  const fullTextUrl = paper.full_text_url ?? oaUrl;
  const isOpenAccess = !!paper.full_text_url || oaData?.is_oa === true;

  // Institutional access links — constructed from user settings, no API calls needed
  const hasEzproxy = !!user?.ezproxy_prefix && !!paper.doi;
  const hasOpenUrl = !!user?.openurl_base && !!paper.doi;
  const hasInstitutionalAccess = hasEzproxy || hasOpenUrl;

  // EZproxy: prepend proxy prefix to DOI URL for authenticated access
  const ezproxyUrl = hasEzproxy
    ? `${user!.ezproxy_prefix}https://doi.org/${paper.doi}`
    : null;

  // OpenURL: construct standards-based link resolver URL
  const openUrlLink = hasOpenUrl
    ? `${user!.openurl_base}?url_ver=Z39.88-2004&rft_id=info:doi/${paper.doi}`
    : null;

  // Google Scholar: universal fallback, always available when DOI exists
  const scholarUrl = paper.doi
    ? `https://scholar.google.com/scholar?q=${encodeURIComponent(paper.doi)}`
    : null;

  // Detect if the abstract is actually truncated (needs "Read more")
  useEffect(() => {
    const el = abstractRef.current;
    if (!el) return;
    setIsClamped(el.scrollHeight > el.clientHeight + 1);
  }, [paper.abstract]);

  // Close dropdown on outside click
  useEffect(() => {
    if (!zoteroOpen) return;
    function handleClick(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setZoteroOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [zoteroOpen]);

  function invalidateAll() {
    void queryClient.invalidateQueries({ queryKey: ["timeline"] });
    void queryClient.invalidateQueries({ queryKey: ["feed-papers"] });
    void queryClient.invalidateQueries({ queryKey: ["reading-list"] });
  }

  // Read mutation — marks as read, clears reading list
  const readMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_read: true }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["timeline"] });
      await queryClient.cancelQueries({ queryKey: ["reading-list"] });
    },
    onSettled: invalidateAll,
  });

  // Save to reading list mutation
  const saveMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_in_reading_list: true }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["timeline"] });
    },
    onSettled: invalidateAll,
  });

  // Dismiss mutation
  const dismissMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_dismissed: true }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["timeline"] });
    },
    onSettled: invalidateAll,
  });

  // Remove from reading list mutation (put back in feed)
  const removeMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_in_reading_list: false }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["reading-list"] });
    },
    onSettled: invalidateAll,
  });

  // Source tag rendering
  function renderSourceTag() {
    if (!paper.source_type) return null;
    switch (paper.source_type) {
      case "rss":
        return (
          <span className="paper-source-tag source-rss">{paper.source_name}</span>
        );
      case "recommendation":
        return (
          <span className="paper-source-tag source-recommendation">
            {paper.source_name}
            {paper.recommended_by ? ` > Recommended by ${paper.recommended_by}` : ""}
          </span>
        );
      case "pdf_upload":
        return (
          <span className="paper-source-tag source-pdf">
            {paper.source_name} &gt; PDF
          </span>
        );
      default:
        return null;
    }
  }

  // Authors display: first 3 names, then "+ N more"
  const authorNames = paper.authors?.map((a) => a.name) ?? [];
  const authorsDisplay =
    authorNames.length <= 3
      ? authorNames.join(", ")
      : `${authorNames.slice(0, 3).join(", ")} + ${authorNames.length - 3} more`;

  const sourceClass = paper.source_type
    ? `source-${paper.source_type.replace("_", "-")}`
    : "source-rss";

  const cardClass = [
    "paper-card",
    paper.is_read ? "is-read" : "",
    isExpanded ? "is-expanded" : "",
    sourceClass,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={cardClass}>
      <div className="paper-source-line">
        <div className="paper-source-tags">
          {renderSourceTag()}
          {isOpenAccess && (
            <span className="paper-oa-badge" title="Open Access — full text available">
              <svg viewBox="0 0 20 20" fill="currentColor" width="11" height="11">
                <path d="M10 2a5 5 0 00-5 5v2a2 2 0 00-2 2v5a2 2 0 002 2h10a2 2 0 002-2v-5a2 2 0 00-2-2H7V7a3 3 0 015.905-.75 1 1 0 001.937-.5A5.002 5.002 0 0010 2z" />
              </svg>
              Open Access
            </span>
          )}
          {hasInstitutionalAccess && !fullTextUrl && (
            <span className="paper-library-badge" title="Institutional library access available">
              <svg viewBox="0 0 20 20" fill="currentColor" width="11" height="11">
                <path d="M10.394 2.08a1 1 0 00-.788 0l-7 3a1 1 0 000 1.84L5.25 8.051a.999.999 0 01.356-.257l4-1.714a1 1 0 11.788 1.838L7.667 9.088l1.94.831a1 1 0 00.787 0l7-3a1 1 0 000-1.838l-7-3zM3.31 9.397L5 10.12v4.102a8.969 8.969 0 00-1.05-.174 1 1 0 01-.89-.89 11.115 11.115 0 01.25-3.762zM9.3 16.573A9.026 9.026 0 007 14.935v-3.957l1.818.78a3 3 0 002.364 0l5.508-2.361a11.026 11.026 0 01.25 3.762 1 1 0 01-.89.89 8.968 8.968 0 00-5.35 2.524 1 1 0 01-1.4 0z" />
              </svg>
              Library
            </span>
          )}
          {paper.categories && paper.categories.length > 0 && (
            <>
              {paper.categories.slice(0, 3).map((cat) => (
                <span key={cat} className="paper-category-tag">{cat}</span>
              ))}
            </>
          )}
        </div>
        <span className="paper-timestamp">
          {(paper.timestamp || paper.published_at) ? timeAgo(paper.timestamp || paper.published_at!) : ""}
        </span>
      </div>

      {labSignal && (labSignal.read_count > 0 || labSignal.saved_by.length > 0) && (
        <div className="paper-social-proof">
          {labSignal.saved_by.length > 0
            ? `Saved by ${labSignal.saved_by.join(", ")}`
            : `${labSignal.read_count} in your lab read this`}
        </div>
      )}

      <h3 className="paper-title">
        {paper.url ? (
          <a href={paper.url} target="_blank" rel="noopener noreferrer">
            {paper.title}
          </a>
        ) : (
          paper.title
        )}
      </h3>

      {authorsDisplay && (
        <div className="paper-authors">{authorsDisplay}</div>
      )}

      {paper.abstract && (
        <div className="paper-abstract-wrapper">
          <div
            ref={abstractRef}
            className={`paper-abstract ${isExpanded ? "expanded" : ""}`}
          >
            {paper.abstract}
          </div>
          {(isClamped || isExpanded) && (
            <button
              className="paper-read-more-btn"
              onClick={(e) => {
                e.stopPropagation();
                setIsExpanded((v) => !v);
              }}
            >
              {isExpanded ? "Show less" : "Read more"}
            </button>
          )}
        </div>
      )}

      {paper.source_type === "recommendation" && paper.recommendation_note && (
        <blockquote className="paper-rec-note">
          &ldquo;{paper.recommendation_note}&rdquo;
        </blockquote>
      )}

      <div className="paper-actions">
        {/* Open / View PDF */}
        {paper.source_type === "pdf_upload" && paper.pdf_id ? (
          <button
            className="paper-action-btn"
            onClick={() =>
              window.open(`/api/labs/pdf/${paper.pdf_id}/file`, "_blank")
            }
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z" />
            </svg>
            View PDF
          </button>
        ) : paper.url ? (
          <button
            className="paper-action-btn"
            onClick={() => window.open(paper.url!, "_blank")}
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
              <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
            </svg>
            Open
          </button>
        ) : null}

        {/* Full Text PDF (from feed or Unpaywall) */}
        {fullTextUrl && (
          <button
            className="paper-action-btn action-oa-pdf"
            onClick={() => window.open(fullTextUrl, "_blank")}
            title={isOpenAccess ? "Open access — view full text PDF" : "View full text PDF"}
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z" />
            </svg>
            PDF
          </button>
        )}

        {/* Institutional access — only show when no OA full text is available */}
        {!fullTextUrl && paper.doi && (ezproxyUrl || openUrlLink) && (
          <button
            className="paper-action-btn action-library-pdf"
            onClick={() => window.open(ezproxyUrl ?? openUrlLink!, "_blank")}
            title={ezproxyUrl ? "Access via your institution's proxy" : "Find via your library's link resolver"}
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M10.394 2.08a1 1 0 00-.788 0l-7 3a1 1 0 000 1.84L5.25 8.051a.999.999 0 01.356-.257l4-1.714a1 1 0 11.788 1.838L7.667 9.088l1.94.831a1 1 0 00.787 0l7-3a1 1 0 000-1.838l-7-3zM3.31 9.397L5 10.12v4.102a8.969 8.969 0 00-1.05-.174 1 1 0 01-.89-.89 11.115 11.115 0 01.25-3.762zM9.3 16.573A9.026 9.026 0 007 14.935v-3.957l1.818.78a3 3 0 002.364 0l5.508-2.361a11.026 11.026 0 01.25 3.762 1 1 0 01-.89.89 8.968 8.968 0 00-5.35 2.524 1 1 0 01-1.4 0z" />
            </svg>
            Library
          </button>
        )}

        {/* Google Scholar fallback — last resort when no full text and no institutional access */}
        {!fullTextUrl && !ezproxyUrl && !openUrlLink && scholarUrl && (
          <button
            className="paper-action-btn action-scholar"
            onClick={() => window.open(scholarUrl, "_blank")}
            title="Search Google Scholar for this paper"
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path fillRule="evenodd" d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z" clipRule="evenodd" />
            </svg>
            Scholar
          </button>
        )}

        {/* Zotero Dropdown */}
        <div className="zotero-dropdown-wrapper" ref={dropdownRef}>
          <button
            className="paper-action-btn"
            onClick={() => setZoteroOpen((prev) => !prev)}
          >
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M6 2a2 2 0 00-2 2v12a2 2 0 002 2h8a2 2 0 002-2V7.414A2 2 0 0015.414 6L12 2.586A2 2 0 0010.586 2H6zm5 6a1 1 0 10-2 0v2H7a1 1 0 100 2h2v2a1 1 0 102 0v-2h2a1 1 0 100-2h-2V8z" />
            </svg>
            Zotero
            <svg viewBox="0 0 20 20" fill="currentColor" style={{ width: 10, height: 10 }}>
              <path
                fillRule="evenodd"
                d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z"
                clipRule="evenodd"
              />
            </svg>
          </button>
          {zoteroOpen && (
            <div className="zotero-dropdown">
              <button
                className="zotero-dropdown-item"
                onClick={() => {
                  setZoteroOpen(false);
                  void api.post(`/papers/${paper.id}/zotero`);
                }}
              >
                Push to Zotero
              </button>
              <button
                className="zotero-dropdown-item"
                onClick={() => {
                  setZoteroOpen(false);
                  window.open(`/api/papers/${paper.id}/export?format=ris`);
                }}
              >
                Export RIS
              </button>
              <button
                className="zotero-dropdown-item"
                onClick={() => {
                  setZoteroOpen(false);
                  window.open(`/api/papers/${paper.id}/export?format=bibtex`);
                }}
              >
                Export BibTeX
              </button>
            </div>
          )}
        </div>

        <div className="paper-actions-spacer" />

        {/* Mode-specific action buttons */}
        {mode === "feed" ? (
          <>
            {/* Read — marks as read, visible to lab as social proof */}
            <button
              className="paper-action-btn action-read"
              onClick={() => readMutation.mutate()}
              disabled={readMutation.isPending}
              title="Mark as read"
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path
                  fillRule="evenodd"
                  d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                  clipRule="evenodd"
                />
              </svg>
              Read
            </button>

            {/* Save — adds to reading list */}
            <button
              className="paper-action-btn action-save"
              onClick={() => saveMutation.mutate()}
              disabled={saveMutation.isPending}
              title="Save to reading list"
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path d="M5 4a2 2 0 012-2h6a2 2 0 012 2v14l-5-2.5L5 18V4z" />
              </svg>
              Save
            </button>

            {/* Dismiss — hides from feed, invisible to lab */}
            <button
              className="paper-action-btn action-dismiss"
              onClick={() => dismissMutation.mutate()}
              disabled={dismissMutation.isPending}
              title="Dismiss — won't appear as read to lab members"
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path
                  fillRule="evenodd"
                  d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                  clipRule="evenodd"
                />
              </svg>
              Dismiss
            </button>
          </>
        ) : (
          <>
            {/* Reading list mode — Mark Read + Remove */}
            <button
              className="paper-action-btn action-read"
              onClick={() => readMutation.mutate()}
              disabled={readMutation.isPending}
              title="Mark as read (removes from reading list)"
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path
                  fillRule="evenodd"
                  d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                  clipRule="evenodd"
                />
              </svg>
              Mark Read
            </button>

            <button
              className="paper-action-btn action-dismiss"
              onClick={() => removeMutation.mutate()}
              disabled={removeMutation.isPending}
              title="Remove from reading list (back to feed)"
            >
              <svg viewBox="0 0 20 20" fill="currentColor">
                <path
                  fillRule="evenodd"
                  d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                  clipRule="evenodd"
                />
              </svg>
              Remove
            </button>
          </>
        )}
      </div>
    </div>
  );
}
