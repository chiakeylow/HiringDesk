"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { HrNav } from "@/components/hr-nav";
import { Button, ErrorBox, Loading } from "@/components/ui";
import { api, errorMessage, unwrap } from "@/lib/api/client";
import { STATUS_LABELS, type JobSummary } from "@/lib/types";
import { useLoad } from "@/lib/use-load";

async function loadJobs(): Promise<JobSummary[]> {
  return unwrap(await api.GET("/jobs"));
}

/** Where a job is worked on next: the chat while drafting, otherwise Approve. */
function jobHref(job: JobSummary): string {
  return `/hr/jobs/${job.id}/${job.status === "drafting" ? "describe" : "approve"}`;
}

export default function JobsPage() {
  const router = useRouter();
  const { state, reload } = useLoad(loadJobs);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  async function newJob() {
    setCreating(true);
    setCreateError(null);
    const { data, error } = await api.POST("/jobs");
    if (!data) {
      setCreateError(errorMessage(error));
      setCreating(false);
      return;
    }
    router.push(`/hr/jobs/${data.id}/describe`);
  }

  return (
    <>
      <HrNav />
      <main className="mx-auto max-w-4xl px-6 py-12">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h1 className="text-4xl font-extrabold tracking-tight">Jobs</h1>
          <Button onClick={newJob} disabled={creating}>
            {creating ? "Starting…" : "Describe a new job"}
          </Button>
        </div>
        {createError && (
          <div className="mt-6">
            <ErrorBox message={createError} />
          </div>
        )}
        <section className="mt-8" aria-live="polite">
          {state.kind === "loading" && <Loading />}
          {state.kind === "error" && (
            <ErrorBox message={state.message ?? "The jobs did not load."} onRetry={reload} />
          )}
          {state.kind === "loaded" && state.data.length === 0 && (
            <p className="rounded-2xl bg-paper p-8 text-muted">
              No jobs yet. Start by describing who you want to hire.
            </p>
          )}
          {state.kind === "loaded" && state.data.length > 0 && (
            <ul className="divide-y divide-line rounded-2xl border border-line">
              {state.data.map((job) => (
                <li key={job.id}>
                  <Link
                    href={jobHref(job)}
                    className="flex items-center justify-between gap-4 px-6 py-4 hover:bg-paper focus-visible:outline-2 focus-visible:outline-brand"
                  >
                    <span className="font-semibold">{job.title}</span>
                    <span className="text-muted">
                      {STATUS_LABELS[job.status]}
                      {job.version ? `, version ${job.version}` : ""}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </>
  );
}
