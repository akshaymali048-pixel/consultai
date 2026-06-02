/**
 * CONSULTAI Client Auth Storage
 * Purpose: Persist JWT and workspace context in browser localStorage.
 * Why it exists: Phase 1 uses bearer tokens; cookies/OAuth deferred.
 * Dependencies: localStorage (browser only).
 * Future extension: httpOnly cookies; secure token refresh rotation.
 */

const TOKEN_KEY = "consultai_access_token";
const REFRESH_KEY = "consultai_refresh_token";
const WORKSPACE_KEY = "consultai_workspace_id";

export function saveSession(access: string, refresh: string, workspaceId?: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
  if (workspaceId) localStorage.setItem(WORKSPACE_KEY, workspaceId);
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(WORKSPACE_KEY);
}

export function clearSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(WORKSPACE_KEY);
}
