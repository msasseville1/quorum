import type { Paper } from "../types";

interface InterleavedResult {
  featured: Paper[];
  feed: Paper[];
}

/**
 * Takes a chronologically-sorted list of papers and reorganizes them
 * into a source-diversified layout:
 *
 * - `featured`: The newest paper from each unique source (max 4),
 *    giving immediate visibility to diverse sources.
 * - `feed`: The remaining papers interleaved via round-robin across
 *    sources, so no single prolific source dominates the list.
 */
export function interleavePapers(papers: Paper[]): InterleavedResult {
  if (papers.length === 0) return { featured: [], feed: [] };

  // Step 1: Group papers by source_name
  const sourceGroups = new Map<string, Paper[]>();
  for (const paper of papers) {
    const key = paper.source_name || "Unknown";
    const group = sourceGroups.get(key);
    if (group) {
      group.push(paper);
    } else {
      sourceGroups.set(key, [paper]);
    }
  }
  // Each group preserves the server's chronological order (newest first)

  // Step 2: Extract featured papers — newest from each source, max 4
  const featured: Paper[] = [];
  for (const [, group] of sourceGroups) {
    featured.push(group[0]);
  }
  // Sort featured by timestamp descending (most recent overall first)
  featured.sort((a, b) => {
    const tA = a.timestamp || a.published_at || "";
    const tB = b.timestamp || b.published_at || "";
    return tB.localeCompare(tA);
  });
  featured.splice(4); // Cap at 4

  // Step 3: Build set of featured IDs to exclude from main feed
  const featuredIds = new Set(featured.map((p) => p.id));

  // Step 4: Rebuild source groups excluding featured papers
  const remainingGroups = new Map<string, Paper[]>();
  for (const [sourceName, group] of sourceGroups) {
    const filtered = group.filter((p) => !featuredIds.has(p.id));
    if (filtered.length > 0) {
      remainingGroups.set(sourceName, filtered);
    }
  }

  // Step 5: Round-robin interleave
  // Sort source names by group size descending so larger sources spread evenly
  const sortedNames = [...remainingGroups.keys()].sort(
    (a, b) => (remainingGroups.get(b)?.length ?? 0) - (remainingGroups.get(a)?.length ?? 0)
  );

  const pointers = new Map<string, number>();
  for (const name of sortedNames) {
    pointers.set(name, 0);
  }

  let totalRemaining = 0;
  for (const [, group] of remainingGroups) {
    totalRemaining += group.length;
  }

  const feed: Paper[] = [];
  while (feed.length < totalRemaining) {
    let addedThisRound = false;
    for (const name of sortedNames) {
      const idx = pointers.get(name)!;
      const group = remainingGroups.get(name)!;
      if (idx < group.length) {
        feed.push(group[idx]);
        pointers.set(name, idx + 1);
        addedThisRound = true;
      }
    }
    if (!addedThisRound) break; // Safety: all groups exhausted
  }

  return { featured, feed };
}
