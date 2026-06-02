/**
 * CONSULTAI Dashboard Page
 * Purpose: List projects, run history, and trigger consultation runs.
 */
"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api-client";
import { clearSession, getAccessToken, getWorkspaceId } from "@/lib/auth";

type Project = { id: string; title: string; status: string };
type RunRow = {
  id: string;
  status: string;
  created_at?: string;
  completed_at?: string | null;
};

export default function DashboardPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [title, setTitle] = useState("");
  const [idea, setIdea] = useState("");
  const [runStatus, setRunStatus] = useState<string | null>(null);
  const [expandedProject, setExpandedProject] = useState<string | null>(null);
  const [runsByProject, setRunsByProject] = useState<Record<string, RunRow[]>>({});

  const loadRuns = useCallback(async (projectId: string) => {
    const token = getAccessToken();
    if (!token) return;
    try {
      const runs = await api.listRuns(projectId, token);
      setRunsByProject((prev) => ({ ...prev, [projectId]: runs }));
    } catch {
      setRunsByProject((prev) => ({ ...prev, [projectId]: [] }));
    }
  }, []);

  useEffect(() => {
    const token = getAccessToken();
    const workspaceId = getWorkspaceId();
    if (!token || !workspaceId) {
      router.replace("/login");
      return;
    }
    api.listProjects(workspaceId, token).then(setProjects).catch(() => router.replace("/login"));
  }, [router]);

  async function createProject() {
    const token = getAccessToken();
    const workspaceId = getWorkspaceId();
    if (!token || !workspaceId) return;
    try {
      const project = await api.createProject(workspaceId, token, { title, product_idea: idea });
      setProjects((p) => [{ id: project.id, title, status: "draft" }, ...p]);
      setTitle("");
      setIdea("");
    } catch (err) {
      setRunStatus(err instanceof ApiError ? err.message : "Failed to create project");
    }
  }

  async function startConsultation(projectId: string) {
    const token = getAccessToken();
    if (!token) return;
    setRunStatus("Starting run...");
    try {
      const run = await api.startRun(projectId, token);
      setRunStatus(`Run started: ${run.id}`);
      window.location.href = `/runs/${run.id}`;
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const runs = await api.listRuns(projectId, token);
        const active = runs.find((r) =>
          ["pending", "queued", "running"].includes(r.status),
        );
        if (active) {
          setRunStatus("A consultation is already running — opening it…");
          window.location.href = `/runs/${active.id}`;
          return;
        }
      }
      setRunStatus(err instanceof ApiError ? err.message : "Failed to start consultation");
    }
  }

  function toggleHistory(projectId: string) {
    if (expandedProject === projectId) {
      setExpandedProject(null);
      return;
    }
    setExpandedProject(projectId);
    if (!runsByProject[projectId]) {
      loadRuns(projectId);
    }
  }

  function logout() {
    clearSession();
    router.push("/login");
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <div className="mb-8 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Workspace Dashboard</h1>
        <Button variant="outline" onClick={logout}>
          Logout
        </Button>
      </div>

      <Card className="mb-8">
        <CardHeader>
          <CardTitle>New project</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Input placeholder="Project title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <textarea
            className="min-h-[100px] w-full rounded-md border border-border p-3 text-sm"
            placeholder="Describe your product idea (min 20 characters)..."
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
          />
          <Button onClick={createProject}>Create project</Button>
        </CardContent>
      </Card>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold">Projects</h2>
        {projects.map((p) => (
          <Card key={p.id}>
            <CardContent className="py-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium">{p.title}</p>
                  <p className="text-sm text-muted-foreground">Status: {p.status}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => toggleHistory(p.id)}>
                    {expandedProject === p.id ? "Hide runs" : "Run history"}
                  </Button>
                  <Button size="sm" onClick={() => startConsultation(p.id)}>
                    Run consultation
                  </Button>
                </div>
              </div>
              {expandedProject === p.id && (
                <div className="mt-4 border-t border-border pt-4">
                  <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
                    Consultation runs
                  </p>
                  {!runsByProject[p.id] && (
                    <p className="text-sm text-muted-foreground">Loading…</p>
                  )}
                  {runsByProject[p.id]?.length === 0 && (
                    <p className="text-sm text-muted-foreground">No runs yet.</p>
                  )}
                  <ul className="space-y-2">
                    {(runsByProject[p.id] ?? []).map((run) => (
                      <li
                        key={run.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border px-3 py-2 text-sm"
                      >
                        <div>
                          <span className="font-medium capitalize">{run.status}</span>
                          {run.created_at && (
                            <span className="ml-2 text-muted-foreground">
                              {new Date(run.created_at).toLocaleString()}
                            </span>
                          )}
                        </div>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => router.push(`/runs/${run.id}`)}
                        >
                          Open
                        </Button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </section>

      {runStatus && <p className="mt-6 text-sm text-muted-foreground">{runStatus}</p>}
    </main>
  );
}
