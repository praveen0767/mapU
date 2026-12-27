export interface PaginatedUserItem {
  id: string;
  display_name: string;
  email: string | null;
  username?: string | null;
  status: string;
  roles: string[];
}

export interface PaginatedUserListOut {
  items: PaginatedUserItem[];
  total: number;
  limit: number;
  offset: number;
}

const PAGE_LIMIT = 100;
const MAX_PAGES = 50;

/**
 * Fetch all active FIELD_WORKER accounts across paginated GET /users?status=active&limit=100&offset=...
 * responses, deduplicating by user ID and guarding against unexpected shapes or infinite loops.
 */
export async function loadAllEligibleSurveyors(
  fetchPage: (offset: number, limit: number) => Promise<PaginatedUserListOut>
): Promise<PaginatedUserItem[]> {
  const seen = new Set<string>();
  const eligible: PaginatedUserItem[] = [];
  let offset = 0;

  for (let pageIndex = 0; pageIndex < MAX_PAGES; pageIndex += 1) {
    const page = await fetchPage(offset, PAGE_LIMIT);
    if (
      !page ||
      !Array.isArray(page.items) ||
      typeof page.total !== 'number' ||
      !Number.isFinite(page.total)
    ) {
      throw new Error('Unexpected response format from /users endpoint.');
    }

    for (const user of page.items) {
      if (!user || typeof user.id !== 'string' || seen.has(user.id)) continue;
      seen.add(user.id);
      if (
        user.status === 'active' &&
        Array.isArray(user.roles) &&
        user.roles.includes('FIELD_WORKER')
      ) {
        eligible.push(user);
      }
    }

    if (page.items.length === 0) break;
    offset += page.items.length;
    if (offset >= page.total) break;
  }

  return eligible;
}

export function formatUserDirectoryError(err: unknown): string {
  if (err && typeof err === 'object' && 'status' in err && 'message' in err) {
    const status = Number((err as { status: unknown }).status);
    const msg = String((err as { message: unknown }).message || 'Request failed');
    if (status === 401) {
      return 'Session expired (401). Please sign in again to load surveyors.';
    }
    if (status === 403) {
      return 'Permission denied (403). Administrator access is required to list surveyors.';
    }
    if (status === 422) {
      return `Invalid surveyor directory query (422): ${msg}`;
    }
    return `${msg} (HTTP ${status})`;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return 'Unable to load field surveyors. Check your connection and retry.';
}
