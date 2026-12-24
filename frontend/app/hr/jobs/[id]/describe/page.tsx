"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";

import { Chat } from "@/components/describe/chat";
import { JdPreview } from "@/components/describe/jd-preview";
import { HrNav } from "@/components/hr-nav";
import { Button, ErrorBox, Loading } from "@/components/ui";
import { api, errorMessage, unwrap } from "@/lib/api/client";
import type { JobView } from "@/lib/types";
import { useLoad } from "@/lib/use-load";

/** The same minimum the backend checks before it writes the test. */
function readyForApproval(job: JobView): boolean {
  const { draft } = job;
  return Boolean(draft.title && draft.level && draft.skills?.length && draft.duties?.length);
}

export default function DescribePage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const load = useCallback(
    async () => unwrap(await api.GET("/jobs/{job_id}", { params: { path: { job_id: id } } })),
    [id],
  );
  const { state, reload, replace } = useLoad(load);
  const [sending, setSending] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(text: string): Promise<boolean> {
    setSending(true);
    setError(null);
    const { data, error: failed } = await api.POST("/jobs/{job_id}/messages", {
      params: { path: { job_id: id } },
      body: { text },
    });
    setSending(false);
    if (!data) {
      setError(errorMessage(failed));
      return false;
    }
    replace(data);
    return true;
  }

  async function finish() {
    setFinishing(true);
    setError(null);
    const { data, error: failed } = await api.POST("/jobs/{job_id}/finish-describing", {
      params: { path: { job_id: id } },
    });
    if (!data) {
      setError(errorMessage(failed));
      setFinishing(false);
      return;
    }
    router.push(`/hr/jobs/${id}/approve`);
  }

  if (state.kind !== "loaded") {
    return (
      <>
        <HrNav />
        <main className="mx-auto max-w-7xl px-6 py-12">
          {state.kind === "loading" ? (
            <Loading />
          ) : (
            <ErrorBox message={state.message ?? "The job did not load."} onRetry={reload} />
          )}
        </main>
      </>
    );
  }

  const job = state.data;
  const drafting = job.status === "drafting";
  return (
    <>
      <HrNav job={job} active="describe" unavailable={drafting ? ["approve"] : []} />
      <main className="mx-auto grid max-w-7xl lg:grid-cols-2">
        <section className="px-6 py-12 lg:pr-12">
          <h1 className="mb-10 text-5xl font-extrabold tracking-tight">Who do you want to hire?</h1>
          <Chat job={job} sending={sending} error={error} onSend={send} />
          <div className="mt-10 border-t border-line pt-6">
            {drafting ? (
              <>
                <Button onClick={finish} disabled={!readyForApproval(job) || finishing || sending}>
                  {finishing ? "Writing the 15 test questions…" : "Continue to Approve"}
                </Button>
                <p className="mt-3 text-muted">
                  {readyForApproval(job)
                    ? "Next you set the scoring and check the test. Missing details can be set there."
                    : "Tell me the title, duties, skills and level first."}
                </p>
              </>
            ) : (
              <p className="text-muted">
                This description is finished.{" "}
                <Link href={`/hr/jobs/${id}/approve`} className="font-semibold text-brand underline">
                  Go to Approve
                </Link>{" "}
                to change scoring, filters or questions.
              </p>
            )}
          </div>
        </section>
        <section aria-label="Preview" className="bg-paper px-6 py-12 lg:px-12">
          <JdPreview job={job} />
        </section>
      </main>
    </>
  );
}
