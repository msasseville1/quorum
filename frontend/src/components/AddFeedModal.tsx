import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import type { Feed } from "../types";
import "./AddFeedModal.css";

interface AddFeedModalProps {
  onClose: () => void;
}

interface CategorySummary {
  id: string;
  name: string;
  description: string;
  journal_count: number;
}

interface JournalEntry {
  name: string;
  publisher: string;
  feed_url: string;
  alternate_feeds?: Record<string, string>;
  category_id?: string;
  category_name?: string;
}

export default function AddFeedModal({ onClose }: AddFeedModalProps) {
  const [activeTab, setActiveTab] = useState<"url" | "browse">("url");
  const [url, setUrl] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [importResult, setImportResult] = useState<{
    imported: number;
    skipped: number;
    failed: number;
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();

  // Debounce search
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchQuery), 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Get user's existing feeds to check overlap
  const { data: feedsData } = useQuery<{ feeds: Feed[] }>({
    queryKey: ["feeds"],
  });
  const subscribedUrls = new Set(feedsData?.feeds?.map((f) => f.url) ?? []);

  // Fetch categories
  const { data: categoriesData } = useQuery<{
    categories: CategorySummary[];
  }>({
    queryKey: ["catalog", "categories"],
    queryFn: () => api.get("/catalog/categories").then((r) => r.data),
    staleTime: Infinity,
  });

  // Fetch category detail
  const { data: categoryDetail, isFetching: isFetchingCategory } = useQuery<{
    id: string;
    name: string;
    description: string;
    journals: JournalEntry[];
  }>({
    queryKey: ["catalog", "category", selectedCategory],
    queryFn: () =>
      api.get(`/catalog/categories/${selectedCategory}`).then((r) => r.data),
    enabled: !!selectedCategory && !debouncedSearch,
    staleTime: Infinity,
  });

  // Search journals
  const { data: searchResults, isFetching: isSearching } = useQuery<{
    query: string;
    results: JournalEntry[];
  }>({
    queryKey: ["catalog", "search", debouncedSearch],
    queryFn: () =>
      api
        .get(`/catalog/search`, { params: { q: debouncedSearch } })
        .then((r) => r.data),
    enabled: debouncedSearch.length >= 2,
    staleTime: 30_000,
  });

  // Subscribe by URL mutation
  const subscribeMutation = useMutation({
    mutationFn: (feedUrl: string) => api.post("/feeds", { url: feedUrl }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feeds"] });
    },
  });

  // URL tab submit
  function handleUrlSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;
    subscribeMutation.mutate(url, {
      onSuccess: () => onClose(),
    });
  }

  // Subscribe from catalog
  function handleCatalogSubscribe(feedUrl: string) {
    subscribeMutation.mutate(feedUrl);
  }

  // OPML import
  const handleImportOpml = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file) return;

      const formData = new FormData();
      formData.append("file", file);

      try {
        const resp = await api.post("/feeds/import-opml", formData, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        setImportResult(resp.data);
        void queryClient.invalidateQueries({ queryKey: ["feeds"] });
      } catch {
        setImportResult({ imported: 0, skipped: 0, failed: 1 });
      }

      // Reset file input
      if (fileInputRef.current) fileInputRef.current.value = "";
    },
    [queryClient],
  );

  // OPML export
  async function handleExportOpml() {
    const resp = await api.get("/feeds/export-opml", {
      responseType: "blob",
    });
    const blob = new Blob([resp.data], { type: "application/xml" });
    const downloadUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    a.download = "quorum-subscriptions.opml";
    a.click();
    URL.revokeObjectURL(downloadUrl);
  }

  function handleOverlayClick(e: React.MouseEvent) {
    if (e.target === e.currentTarget) onClose();
  }

  // Determine which journals to show
  const journals: JournalEntry[] = debouncedSearch.length >= 2
    ? (searchResults?.results ?? [])
    : (categoryDetail?.journals ?? []);
  const showJournals = debouncedSearch.length >= 2 || selectedCategory;

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-content afm-modal">
        {/* Header */}
        <div className="modal-header">
          <h2 className="modal-title">Add RSS Feed</h2>
          <button className="modal-close-btn" onClick={onClose}>
            <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
              <path
                fillRule="evenodd"
                d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                clipRule="evenodd"
              />
            </svg>
          </button>
        </div>

        {/* Tabs */}
        <div className="afm-tabs">
          <button
            className={`afm-tab ${activeTab === "url" ? "afm-tab-active" : ""}`}
            onClick={() => setActiveTab("url")}
          >
            URL
          </button>
          <button
            className={`afm-tab ${activeTab === "browse" ? "afm-tab-active" : ""}`}
            onClick={() => setActiveTab("browse")}
          >
            Browse
          </button>
        </div>

        {/* URL Tab */}
        {activeTab === "url" && (
          <form className="modal-form" onSubmit={handleUrlSubmit}>
            <input
              className="modal-input"
              type="url"
              placeholder="Paste a feed URL or journal homepage"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              autoFocus
              required
            />
            <div className="afm-url-hint">
              RSS/Atom feed URLs or journal pages — we'll find the feed automatically
            </div>
            {subscribeMutation.isError && (
              <div className="modal-error">
                {(subscribeMutation.error as Error)?.message ??
                  "Failed to subscribe. Please check the URL and try again."}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="modal-cancel-btn" onClick={onClose}>
                Cancel
              </button>
              <button
                type="submit"
                className="modal-submit-btn"
                disabled={subscribeMutation.isPending || !url.trim()}
              >
                {subscribeMutation.isPending ? "Finding feed..." : "Subscribe"}
              </button>
            </div>
          </form>
        )}

        {/* Browse Tab */}
        {activeTab === "browse" && (
          <div className="afm-browse">
            {/* Search */}
            <input
              className="modal-input afm-search"
              type="text"
              placeholder="Search journals..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              autoFocus
            />

            {/* Category chips */}
            {!debouncedSearch && (
              <div className="afm-chips">
                {categoriesData?.categories?.map((cat) => (
                  <button
                    key={cat.id}
                    className={`afm-chip ${selectedCategory === cat.id ? "afm-chip-active" : ""}`}
                    onClick={() =>
                      setSelectedCategory(
                        selectedCategory === cat.id ? null : cat.id,
                      )
                    }
                  >
                    {cat.name}
                    <span className="afm-chip-count">{cat.journal_count}</span>
                  </button>
                ))}
              </div>
            )}

            {/* Journal list */}
            {showJournals && (
              <div className="afm-journals">
                {(isFetchingCategory || isSearching) && (
                  <div className="afm-loading">Loading...</div>
                )}
                {journals.map((j) => {
                  const isSubscribed = subscribedUrls.has(j.feed_url);
                  return (
                    <div key={j.feed_url} className="afm-journal-row">
                      <div className="afm-journal-info">
                        <span className="afm-journal-name">{j.name}</span>
                        <span className="afm-journal-publisher">
                          {j.publisher}
                          {j.category_name && ` · ${j.category_name}`}
                        </span>
                      </div>
                      {isSubscribed ? (
                        <span className="afm-subscribed" title="Subscribed">✓</span>
                      ) : (
                        <button
                          className="afm-subscribe-btn"
                          onClick={() => handleCatalogSubscribe(j.feed_url)}
                          disabled={subscribeMutation.isPending}
                        >
                          Subscribe
                        </button>
                      )}
                    </div>
                  );
                })}
                {!isFetchingCategory &&
                  !isSearching &&
                  journals.length === 0 &&
                  debouncedSearch.length >= 2 && (
                    <div className="afm-empty">No journals found</div>
                  )}
              </div>
            )}

            {/* Empty state when no category selected and no search */}
            {!showJournals && (
              <div className="afm-empty">
                Select a category or search to browse journals
              </div>
            )}
          </div>
        )}

        {/* OPML section */}
        <div className="afm-opml-section">
          <div className="afm-opml-divider" />
          <div className="afm-opml-buttons">
            <button
              className="afm-opml-btn"
              onClick={() => fileInputRef.current?.click()}
            >
              <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                <path
                  fillRule="evenodd"
                  d="M3 17a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zM6.293 6.707a1 1 0 010-1.414l3-3a1 1 0 011.414 0l3 3a1 1 0 01-1.414 1.414L11 5.414V13a1 1 0 11-2 0V5.414L7.707 6.707a1 1 0 01-1.414 0z"
                  clipRule="evenodd"
                />
              </svg>
              Import OPML
            </button>
            <button className="afm-opml-btn" onClick={handleExportOpml}>
              <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                <path
                  fillRule="evenodd"
                  d="M3 17a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm3.293-7.707a1 1 0 011.414 0L9 10.586V3a1 1 0 112 0v7.586l1.293-1.293a1 1 0 111.414 1.414l-3 3a1 1 0 01-1.414 0l-3-3a1 1 0 010-1.414z"
                  clipRule="evenodd"
                />
              </svg>
              Export OPML
            </button>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".opml,.xml"
            style={{ display: "none" }}
            onChange={handleImportOpml}
          />
          {importResult && (
            <div className="afm-import-result">
              Imported {importResult.imported} feed{importResult.imported !== 1 ? "s" : ""}
              {importResult.skipped > 0 &&
                `, skipped ${importResult.skipped} duplicate${importResult.skipped !== 1 ? "s" : ""}`}
              {importResult.failed > 0 &&
                `, ${importResult.failed} failed`}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
