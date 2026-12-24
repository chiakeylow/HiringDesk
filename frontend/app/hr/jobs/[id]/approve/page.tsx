"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";

import { FiltersForm } from "@/components/approve/filters";
import type { QuestionEdit } from "@/components/approve/question-editor";
import { TestQuestions } from "@/components/approve/test-questions";
import { Weights } from "@/components/approve/weights";
import { HrNav } from "@/components/hr-nav";
import { Button, ErrorBox, Loading } from "@/components/ui";
import { api, errorMessage } from "@/lib/api/client";
import type { ApprovalSettings, ApprovalView } from "@/lib/types";
import { useLoad } from "@/lib/use-load";

function settingsOf(view: ApprovalView): ApprovalSettings {
  return {
    weights: Object.fromEntries(view.skills.map((s) => [s.id, s.weight])),
    filters: view.filters,
    pass_mark: view.pass_mark,
    reply_by: view.reply_by,
  };
}

export default function ApprovePage() {
  const { id } = useParams<{ id: string }>();
  const path = { params: { path: { job_id: id } } };
  const load = useCallback(async () => {
    const { data, error } = await api.GET("/jobs/{job_id}/approval", {
      params: { path: { job_id: id } },
    });
    if (!data) throw new Error(errorMessage(error));
    return data;
  }, [id]);
  const { state, reload, replace } = useLoad(load);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Runs one change; the backend answers with the whole updated page. */
  async function change(call: () => Promise<{ data?: ApprovalView; error?: unknown }>) {
    setBusy(true);
    setError(null);
    const { data, error: failed } = await call();
    setBusy(false);
    if (data) replace(data);
    else setError(errorMessage(failed));
    return Boolean(data);
  }

  if (state.kind !== "loaded") {
    return (
      <>
        <HrNav />
        <main className="mx-auto max-w-7xl px-6 py-12">
          {state.kind === "loading" && <Loading />}
          {state.kind === "error" && (
            <div className="space-y-4">
              <ErrorBox message={state.message ?? "The scoring did not load."} onRetry={reload} />
              <Link href={`/hr/jobs/${id}/describe`} className="font-semibold text-brand underline">
                Back to Describe
              </Link>
            </div>
          )}
        </main>
      </>
    );
  }

  const view = state.data;
  const settings = settingsOf(view);
  const save = (changes: Partial<ApprovalSettings>) =>
    change(() => api.PUT("/jobs/{job_id}/approval", { ...path, body: { ...settings, ...changes } }));
  const setWeight = (skillId: string, weight: number) =>
    save({ weights: { ...settings.weights, [skillId]: weight } });
  const total = view.weights_total;

  return (
    <>
      <HrNav job={{ id, title: view.title, status: view.status }} active="approve" />
      <main className="mx-auto max-w-7xl px-6 py-12">
        <h1 className="text-5xl font-extrabold tracking-tight">How should candidates be scored?</h1>
        <p className="mt-4 max-w-3xl text-lg text-muted">
          Everyone gets the same test and the same scoring. After you approve, it&apos;s locked so
          results stay fair.
        </p>
        {view.locked && (
          <div className="mt-6 flex flex-wrap items-center gap-4 rounded-2xl bg-brand-soft p-5">
            <p className="font-semibold">
              Version {view.version} was approved
              {view.approved_at ? ` on ${new Date(view.approved_at).toLocaleDateString()}` : ""} and
              is locked. Changes go into a new version; candidates already invited keep this one.
            </p>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => void change(() => api.POST("/jobs/{job_id}/versions", path))}
            >
              Make changes
            </Button>
          </div>
        )}
        {error && (
          <div className="mt-6">
            <ErrorBox message={error} />
          </div>
        )}
        <div className="mt-10">
          <Weights skills={view.skills} disabled={view.locked || busy} onChange={setWeight} />
        </div>
        <div className="mt-12 grid gap-12 border-t border-line pt-10 lg:grid-cols-2">
          <section aria-labelledby="filters-title">
            <h2 id="filters-title" className="text-3xl font-extrabold">
              Filters
            </h2>
            <p className="mb-6 mt-2 text-lg text-muted">
              Candidates outside a filter get a flag. They are not removed.
            </p>
            <FiltersForm key={view.version_id} settings={settings} disabled={view.locked || busy} onChange={save} />
          </section>
          <section aria-labelledby="questions-title">
            <h2 id="questions-title" className="text-3xl font-extrabold">
              Test questions
            </h2>
            <div className="mt-2">
              <TestQuestions
                key={view.version_id}
                view={view}
                busy={busy}
                onEdit={(questionId: string, edit: QuestionEdit) =>
                  change(() =>
                    api.PUT("/jobs/{job_id}/questions/{question_id}", {
                      params: { path: { job_id: id, question_id: questionId } },
                      body: edit,
                    }),
                  )
                }
                onSwap={async (questionId: string) => {
                  await change(() =>
                    api.POST("/jobs/{job_id}/questions/{question_id}/swap", {
                      params: { path: { job_id: id, question_id: questionId } },
                    }),
                  );
                }}
              />
            </div>
          </section>
        </div>
        {!view.locked && (
          <div className="mt-12 flex flex-wrap items-center gap-6 border-t border-line pt-8">
            <Button
              disabled={busy || total !== 100}
              onClick={() => void change(() => api.POST("/jobs/{job_id}/approve", path))}
            >
              Approve and open the job
            </Button>
            <p className="text-lg" aria-live="polite">
              Weights add up to {total}%.{total !== 100 && " They must add up to 100% to approve."}
            </p>
          </div>
        )}
      </main>
    </>
  );
}
