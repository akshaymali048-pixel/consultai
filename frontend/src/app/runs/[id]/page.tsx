/**
 * CONSULTAI Run Detail Page (Phase 1.5)
 * Purpose: Live SSE stream of agent progress and run usage summary.
 * Why it exists: Real-time UX per ADR-0016; replaces one-shot polling.
 * Dependencies: api-client, auth, EventSource.
 * Future extension: Markdown renderer; token refresh.
 */
"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/v1";

type StreamEvent = { type: string; raw: string };

export default function RunDetailPage() {
  const params = useParams();
  const router = useRouter();
  const runId = params.id as string;
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [usage, setUsage] = useState<Record<string, unknown> | null>(null);
  const [runStatus, setRunStatus] = useState<string>("unknown");
  const [executions, setExecutions] = useState<
    Array<{ agent_type: string; status: string; error_message?: string | null }>
  >([]);
  const [artifacts, setArtifacts] = useState<
    Array<{ id: string; artifact_type: string; title: string }>
  >([]);
  const [selectedArtifact, setSelectedArtifact] = useState<string | null>(null);
  const [artifactContent, setArtifactContent] = useState<string | null>(null);
  const [packageMarkdown, setPackageMarkdown] = useState<string | null>(null);
  const [errorSummary, setErrorSummary] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }

    const loadResults = (status: string) => {
      if (!["completed", "partial"].includes(status)) return;
      api
        .listArtifacts(runId, token)
        .then((res) => setArtifacts(res.artifacts))
        .catch(() => {});
      api
        .getPackage(runId, token)
        .then((pkg) => setPackageMarkdown(pkg.content_markdown))
        .catch(() => {});
    };

    const refreshUsage = () => {
      api
        .getRunUsage(runId, token)
        .then(setUsage)
        .catch(() => {});
    };

    const refreshRun = () => {
      api
        .getRun(runId, token)
        .then((run) => {
          setRunStatus(run.status);
          setExecutions(run.executions ?? []);
          setErrorSummary(run.error_summary ?? null);
          loadResults(run.status);
        })
        .catch(() => {});
      refreshUsage();
    };
    refreshRun();
    const poll = setInterval(refreshRun, 3000);

    const streamUrl = `${API_URL}/runs/${runId}/stream`;
    const controller = new AbortController();

    async function consumeSSE() {
      const res = await fetch(streamUrl, {
        headers: { Authorization: `Bearer ${token}`, Accept: "text/event-stream" },
        signal: controller.signal,
      });
      if (!res.body) return;
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";
        for (const block of parts) {
          const line = block.trim();
          if (!line.startsWith("event:")) continue;
          const eventType = line.split("\n")[0].replace("event:", "").trim();
          const dataLine = line.split("\n").find((l) => l.startsWith("data:"));
          const raw = dataLine?.replace("data:", "").trim() || "";
          setEvents((prev) => [...prev, { type: eventType, raw }]);
        }
      }
    }

    consumeSSE().catch(() => {});
    return () => {
      controller.abort();
      clearInterval(poll);
    };
  }, [runId, router]);

  async function cancelRun() {
    const token = getAccessToken();
    if (!token) return;
    setActionLoading(true);
    setActionMessage(null);
    try {
      await api.cancelRun(runId, token);
      setActionMessage("Run cancelled.");
      setRunStatus("cancelled");
    } catch (err) {
      setActionMessage(err instanceof ApiError ? err.message : "Cancel failed");
    } finally {
      setActionLoading(false);
    }
  }

  async function retryRun() {
    const token = getAccessToken();
    if (!token) return;
    setActionLoading(true);
    setActionMessage(null);
    try {
      const run = await api.retryRun(runId, token);
      setActionMessage("Run re-queued.");
      setRunStatus(run.status);
      setErrorSummary(null);
    } catch (err) {
      setActionMessage(err instanceof ApiError ? err.message : "Retry failed");
    } finally {
      setActionLoading(false);
    }
  }

  async function viewArtifact(artifactType: string) {
    const token = getAccessToken();
    if (!token) return;
    setSelectedArtifact(artifactType);
    const art = await api.getArtifact(runId, artifactType, token);
    setArtifactContent(art.content_markdown ?? "(No content)");
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/dashboard" className="text-sm text-primary">
        ← Back to dashboard
      </Link>
      <h1 className="mt-4 text-2xl font-bold">Consultation Run</h1>
      <p className="text-sm text-muted-foreground">Run ID: {runId}</p>
      <p className="mt-2 text-sm">
        Status: <span className="font-semibold text-primary">{runStatus}</span>
        {["queued", "running"].includes(runStatus) && (
          <span className="text-muted-foreground"> — worker is processing (LLM calls can take 1–3 min per agent)</span>
        )}
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {["pending", "queued", "running"].includes(runStatus) && (
          <Button variant="destructive" size="sm" disabled={actionLoading} onClick={cancelRun}>
            Cancel run
          </Button>
        )}
        {["failed", "partial", "cancelled"].includes(runStatus) && (
          <Button variant="outline" size="sm" disabled={actionLoading} onClick={retryRun}>
            Retry run
          </Button>
        )}
      </div>
      {actionMessage && <p className="mt-2 text-sm text-muted-foreground">{actionMessage}</p>}

      {errorSummary && (
        <Card className="mt-4 border-destructive/50">
          <CardHeader>
            <CardTitle className="text-destructive">Run errors</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap text-xs">{errorSummary}</pre>
          </CardContent>
        </Card>
      )}

      {executions.length > 0 && (
        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Agents</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {executions.map((ex) => (
              <div key={ex.agent_type} className="border-b border-border py-2">
                <div className="flex justify-between gap-4">
                  <span className="font-medium">{ex.agent_type}</span>
                  <span className={ex.status === "failed" ? "text-destructive" : "text-muted-foreground"}>
                    {ex.status}
                  </span>
                </div>
                {ex.error_message && (
                  <p className="mt-1 text-xs text-destructive">{ex.error_message}</p>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {["completed", "partial"].includes(runStatus) && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Consultation results</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Deliverables are saved in the database. Open each document below (Plan, BRD, Architecture, or full package).
            </p>
            {artifacts.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {artifacts.map((a) => (
                  <Button
                    key={a.id}
                    size="sm"
                    variant={selectedArtifact === a.artifact_type ? "default" : "outline"}
                    onClick={() => viewArtifact(a.artifact_type)}
                  >
                    {a.title || a.artifact_type}
                  </Button>
                ))}
              </div>
            )}
            {artifactContent && selectedArtifact && (
              <div className="max-h-[480px] overflow-y-auto rounded-md border border-border bg-muted/30 p-4">
                <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">{selectedArtifact}</p>
                <pre className="whitespace-pre-wrap text-sm">{artifactContent}</pre>
              </div>
            )}
            {packageMarkdown && !artifactContent && (
              <div className="max-h-[480px] overflow-y-auto rounded-md border border-border bg-muted/30 p-4">
                <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">Full package</p>
                <pre className="whitespace-pre-wrap text-sm">{packageMarkdown}</pre>
              </div>
            )}
            {artifacts.length === 0 && !packageMarkdown && (
              <p className="text-sm text-muted-foreground">No artifacts found for this run yet.</p>
            )}
          </CardContent>
        </Card>
      )}

      {usage && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Usage</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm">
              Total tokens: {(usage as { total_tokens?: number }).total_tokens ?? 0} · Est. cost: $
              {(usage as { estimated_cost_usd?: string }).estimated_cost_usd ?? "0"}
            </p>
            {["queued", "running"].includes(runStatus) && (
              <p className="text-xs text-muted-foreground">
                Tokens are recorded when each agent finishes (updates every few seconds).
              </p>
            )}
            {Array.isArray((usage as { agents?: unknown[] }).agents) &&
              (usage as { agents: Array<{ agent_type: string; total_tokens: number; status?: string }> }).agents
                .length > 0 && (
                <div className="space-y-1 border-t border-border pt-2 text-xs">
                  {(usage as { agents: Array<{ agent_type: string; total_tokens: number }> }).agents.map((a) => (
                    <div key={a.agent_type} className="flex justify-between">
                      <span>{a.agent_type}</span>
                      <span className="text-muted-foreground">{a.total_tokens.toLocaleString()} tokens</span>
                    </div>
                  ))}
                </div>
              )}
          </CardContent>
        </Card>
      )}

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Live events</CardTitle>
        </CardHeader>
        <CardContent className="max-h-96 space-y-2 overflow-y-auto font-mono text-xs">
          {events.length === 0 && <p className="text-muted-foreground">Waiting for events...</p>}
          {events.map((e, i) => (
            <div key={i} className="rounded border border-border p-2">
              <span className="font-semibold text-primary">{e.type}</span>
              <pre className="mt-1 whitespace-pre-wrap">{e.raw}</pre>
            </div>
          ))}
        </CardContent>
      </Card>
      <Button className="mt-4" variant="outline" onClick={() => router.push("/dashboard")}>
        Done
      </Button>
    </main>
  );
}
