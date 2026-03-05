import { useState, useRef, useEffect } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import { timeAgo } from "../utils/timeAgo";
import type { Paper } from "../types";
import "./PaperCard.css";

interface LabSignal {
  read_count: number;
  starred_by: string[];
}

interface PaperCardProps {
  paper: Paper;
  labSignal?: LabSignal;
}

export default function PaperCard({ paper, labSignal }: PaperCardProps) {
  const queryClient = useQueryClient();
  const [zoteroOpen, setZoteroOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const abstractRef = useRef<HTMLDivElement>(null);
  const [isClamped, setIsClamped] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Detect if the abstract is actually truncated (needs "Read more")
  useEffect(() => {
    const el = abstractRef.current;
    if (!el) return;
    // scrollHeight > clientHeight means the content overflows the clamp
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

  // Star mutation
  const starMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_starred: !paper.is_starred }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["timeline"] });
      await queryClient.cancelQueries({ queryKey: ["feed-papers"] });
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      void queryClient.invalidateQueries({ queryKey: ["feed-papers"] });
    },
  });

  // Read mutation
  const readMutation = useMutation({
    mutationFn: () =>
      api.patch(`/papers/${paper.id}/state`, { is_read: !paper.is_read }),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["timeline"] });
      await queryClient.cancelQueries({ queryKey: ["feed-papers"] });
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
      void queryClient.invalidateQueries({ queryKey: ["feed-papers"] });
    },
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
        {renderSourceTag()}
        <span className="paper-timestamp">
          {(paper.timestamp || paper.published_at) ? timeAgo(paper.timestamp || paper.published_at!) : ""}
        </span>
      </div>

      {labSignal && (labSignal.read_count > 0 || labSignal.starred_by.length > 0) && (
        <div className="paper-social-proof">
          {labSignal.starred_by.length > 0
            ? `Starred by ${labSignal.starred_by.join(", ")}`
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

        {/* Star */}
        <button
          className={`paper-action-btn ${paper.is_starred ? "active" : ""}`}
          onClick={() => starMutation.mutate()}
          disabled={starMutation.isPending}
        >
          {paper.is_starred ? (
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
            </svg>
          ) : (
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
            </svg>
          )}
        </button>

        {/* Read */}
        <button
          className={`paper-action-btn ${paper.is_read ? "active" : ""}`}
          onClick={() => readMutation.mutate()}
          disabled={readMutation.isPending}
        >
          <svg viewBox="0 0 20 20" fill="currentColor">
            <path
              fillRule="evenodd"
              d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
              clipRule="evenodd"
            />
          </svg>
          {paper.is_read ? "Read" : "Mark Read"}
        </button>
      </div>
    </div>
  );
}
