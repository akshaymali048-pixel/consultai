/**
 * CONSULTAI API Client
 * Purpose: Typed HTTP client for FastAPI backend v1 endpoints.
 * Why it exists: Single integration point for auth, workspaces, projects, runs.
 * Dependencies: fetch API, NEXT_PUBLIC_API_URL.
 * Future extension: OpenAPI-generated client; retry middleware; SSE helper class.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public body?: unknown,
  ) {
    super(message);
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new ApiError(
      `Cannot reach API at ${API_URL}. Check that the backend is running and CORS allows this origin.`,
      0,
    );
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const errBody = body as { title?: string; detail?: string };
    const message =
      errBody.title ??
      (typeof errBody.detail === "string" ? errBody.detail : undefined) ??
      res.statusText ??
      "Request failed";
    throw new ApiError(message, res.status, body);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  register: (data: { email: string; password: string; full_name: string }) =>
    request<{ access_token: string; refresh_token: string; workspace: { id: string } }>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(data) },
    ),
  login: (data: { email: string; password: string }) =>
    request<{ access_token: string; refresh_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  me: (token: string) => request<{ email: string; full_name: string; workspaces: { id: string; name: string }[] }>("/auth/me", {}, token),
  listProjects: (workspaceId: string, token: string) =>
    request<Array<{ id: string; title: string; status: string }>>(`/workspaces/${workspaceId}/projects`, {}, token),
  createProject: (
    workspaceId: string,
    token: string,
    data: { title: string; product_idea: string },
  ) =>
    request<{ id: string }>(`/workspaces/${workspaceId}/projects`, {
      method: "POST",
      body: JSON.stringify(data),
    }, token),
  listRuns: (projectId: string, token: string) =>
    request<
      Array<{
        id: string;
        status: string;
        created_at?: string;
        completed_at?: string | null;
        error_summary?: string | null;
      }>
    >(`/projects/${projectId}/runs`, {}, token),
  cancelRun: (runId: string, token: string) =>
    request<{ id: string; status: string }>(`/runs/${runId}/cancel`, { method: "POST" }, token),
  retryRun: (runId: string, token: string) =>
    request<{ id: string; status: string }>(`/runs/${runId}/retry`, { method: "POST" }, token),
  startRun: (projectId: string, token: string) =>
    request<{ id: string; status: string }>(`/projects/${projectId}/runs`, {
      method: "POST",
      body: JSON.stringify({ config: {} }),
    }, token),
  getRun: (runId: string, token: string) =>
    request<{
      id: string;
      status: string;
      error_summary?: string | null;
      executions: Array<{
        agent_type: string;
        status: string;
        error_message?: string | null;
      }>;
    }>(`/runs/${runId}`, {}, token),
  getRunUsage: (runId: string, token: string) =>
    request<{ total_tokens: number; estimated_cost_usd: string; agents: unknown[] }>(
      `/runs/${runId}/usage`,
      {},
      token,
    ),
  listArtifacts: (runId: string, token: string) =>
    request<{
      artifacts: Array<{ id: string; artifact_type: string; title: string; agent_type: string }>;
    }>(`/runs/${runId}/artifacts`, {}, token),
  getArtifact: (runId: string, artifactType: string, token: string) =>
    request<{
      title: string;
      artifact_type: string;
      content_markdown: string | null;
    }>(`/runs/${runId}/artifacts/${artifactType}`, {}, token),
  getPackage: (runId: string, token: string) =>
    request<{
      package_ready: boolean;
      content_markdown: string | null;
      manifest: unknown[];
    }>(`/runs/${runId}/package`, {}, token),
};
