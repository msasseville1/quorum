import { useInfiniteQuery } from "@tanstack/react-query";
import api from "../api/client";
import type { Paper } from "../types";

interface TimelineResponse {
  items: Paper[];
  next_cursor: string | null;
  has_more: boolean;
  last_visited_at: string | null;
}

interface TimelineFilters {
  source_type?: string;
  is_read?: boolean;
  is_starred?: boolean;
  exclude_home_hidden?: boolean;
  lab_id?: string;
}

export function useTimeline(filters: TimelineFilters = {}) {
  const query = useInfiniteQuery<TimelineResponse>({
    queryKey: ["timeline", filters],
    queryFn: async ({ pageParam }) => {
      const params: Record<string, string> = { limit: "20" };
      if (pageParam) params.cursor = pageParam as string;
      if (filters.source_type) params.source_type = filters.source_type;
      if (filters.is_read !== undefined) params.is_read = String(filters.is_read);
      if (filters.is_starred !== undefined) params.is_starred = String(filters.is_starred);
      if (filters.exclude_home_hidden) params.exclude_home_hidden = "true";
      if (filters.lab_id) params.lab_id = filters.lab_id;

      const res = await api.get("/papers/timeline", { params });
      return res.data as TimelineResponse;
    },
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) =>
      lastPage.has_more ? (lastPage.next_cursor ?? undefined) : undefined,
  });

  const items = query.data?.pages.flatMap((page) => page.items) ?? [];

  // last_visited_at comes from the first page response only (fresh visit)
  const lastVisitedAt = query.data?.pages[0]?.last_visited_at ?? null;

  return {
    ...query,
    items,
    lastVisitedAt,
  };
}
