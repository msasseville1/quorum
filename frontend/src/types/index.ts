export interface User {
  id: string;
  email: string;
  display_name: string;
  oauth_provider: string | null;
  is_admin: boolean;
  zotero_api_key: string | null;
  zotero_user_id: string | null;
  libkey_library_id: string | null;
  ezproxy_prefix: string | null;
  openurl_base: string | null;
}

export interface Feed {
  id: string;
  url: string;
  title: string;
  description: string | null;
  feed_type: string;
  last_polled_at: string | null;
  error_count: number;
  poll_interval: number;
  exclude_from_home: boolean;
}

export interface Paper {
  id: string;
  title: string;
  authors: { name: string }[] | null;
  abstract: string | null;
  doi: string | null;
  url: string | null;
  published_at: string | null;
  source_type?: "rss" | "recommendation" | "pdf_upload";
  source_name?: string;
  is_read: boolean;
  is_starred: boolean;
  is_dismissed: boolean;
  is_in_reading_list: boolean;
  recommended_by?: string;
  recommendation_note?: string;
  pdf_id?: string;
  timestamp?: string;
  categories?: string[] | null;
  full_text_url?: string | null;
}

export interface Lab {
  id: string;
  name: string;
  description: string | null;
  created_by: string;
  created_at: string;
  member_count: number;
}
