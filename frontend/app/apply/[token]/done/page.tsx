"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { CandidatePage, CandidateStatus } from "@/components/candidate-page";
import { Button, ErrorBox, inputClass } from "@/components/ui";
import { api, errorMessage } from "@/lib/api/client";
import { useCandidate, type CandidateView } from "@/lib/candidate";

function replyDate(view: CandidateView): string {
  if (!view.reply_by) return "the date in your invitation";
  // A plain date: show it as written, not shifted by the reader's time zone.
  return new Date(`${view.reply_by}T00:00:00`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function EmailBox({ token, view, onSaved }: { token: string; view: CandidateView; onSaved: (v: CandidateView) => void }) {
  const [editing, setEditing] = useState(false);
  const [email, setEmail] = useState(view.details?.email ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const { data, error: failed } = await api.PUT("/apply/{token}/email", {
      params: { path: { token } },
      body: { email },
    });
    setBusy(false);
    if (!data) {
      setError(errorMessage(failed));
      return;
    }
    onSaved(data);
    setEditing(false);
  }

  return (
    <section aria-labelledby="email-title" className="mt-10 rounded-2xl bg-white p-6">
      <h2 id="email-title" className="text-lg font-bold">
        Interview times go to
      </h2>
      {editing ? (
        <form onSubmit={save} className="mt-3 space-y-3">
          <label htmlFor="new-email" className="sr-only">
            New email
          </label>
          <input
            id="new-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={inputClass}
          />
          {error && <ErrorBox message={error} />}
          <div className="flex gap-3">
            <Button type="submit" disabled={busy}>
              {busy ? "Saving…" : "Save email"}
            </Button>
            <Button variant="secondary" onClick={() => setEditing(false)} disabled={busy}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <>
          <p className="mt-2 break-all text-lg">{view.details?.email}</p>
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="mt-3 text-lg font-semibold underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-brand"
          >
            Change email
          </button>
        </>
      )}
    </section>
  );
}

export default function DonePage() {
  const { token, state, reload, replace } = useCandidate();
  if (state.kind !== "loaded") return <CandidateStatus state={state} onRetry={reload} />;

  const view = state.data;
  if (!view.finished) {
    return (
      <CandidatePage>
        <p className="text-xl font-extrabold">Hiring desk</p>
        <p className="mt-12 text-lg">Your answers have not been sent yet.</p>
        <Link href={`/apply/${token}`} className="mt-4 text-lg text-brand underline underline-offset-4">
          Back to your invitation
        </Link>
      </CandidatePage>
    );
  }

  return (
    <CandidatePage tone="highlight">
      <p className="text-xl font-extrabold">Hiring desk</p>
      <h1 className="mt-14 text-5xl font-extrabold leading-tight tracking-tight">Your answers are in</h1>
      <p className="mt-4 text-lg">
        Thank you, {view.first_name}.{" "}
        {view.answered_count === view.question_count
          ? `You answered all ${view.question_count} questions.`
          : `You answered ${view.answered_count} of ${view.question_count} questions.`}
      </p>
      <h2 className="mt-10 text-2xl font-bold">What happens next</h2>
      <ol className="mt-4 list-decimal space-y-3 pl-6 text-lg">
        <li>Our hiring team reads your result.</li>
        <li>We email you by {replyDate(view)}, whatever the outcome.</li>
        <li>If it&apos;s a match, you pick an interview time from the email.</li>
      </ol>
      <EmailBox token={token} view={view} onSaved={replace} />
      <p className="mt-auto pt-12 text-lg">You can close this page.</p>
    </CandidatePage>
  );
}
