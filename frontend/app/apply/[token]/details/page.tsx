"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { CandidatePage, CandidateStatus } from "@/components/candidate-page";
import { Button, ErrorBox, inputClass } from "@/components/ui";
import { api, errorMessage } from "@/lib/api/client";
import { START_CHOICES, stepPath, useCandidate, type CandidateView } from "@/lib/candidate";

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-lg font-semibold">
        {label}
      </label>
      {children}
    </div>
  );
}

function DetailsForm({ token, view }: { token: string; view: CandidateView }) {
  const router = useRouter();
  const saved = view.details;
  const [salary, setSalary] = useState(saved ? String(saved.salary_wanted) : "");
  const [start, setStart] = useState(String(saved?.start_in_days ?? 14));
  const [permit, setPermit] = useState(saved?.needs_work_permit ? "yes" : "no");
  const [email, setEmail] = useState(saved?.email ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const salaryWanted = Number.parseInt(salary.replace(/[$,\s]/g, ""), 10);
    if (Number.isNaN(salaryWanted) || salaryWanted < 0) {
      setError("Write the monthly salary as a number, for example 4500.");
      return;
    }
    setBusy(true);
    setError(null);
    const { data, error: failed } = await api.PUT("/apply/{token}/details", {
      params: { path: { token } },
      body: {
        salary_wanted: salaryWanted,
        start_in_days: Number(start),
        needs_work_permit: permit === "yes",
        email,
      },
    });
    if (!data) {
      setBusy(false);
      setError(errorMessage(failed));
      return;
    }
    router.push(`/apply/${token}/test`);
  }

  return (
    <form onSubmit={submit} className="flex flex-1 flex-col">
      <div className="space-y-7">
        <Field id="salary" label="Monthly salary you want">
          <input
            id="salary"
            inputMode="numeric"
            required
            placeholder="$4,500"
            value={salary}
            onChange={(e) => setSalary(e.target.value)}
            className={`${inputClass} text-lg`}
          />
        </Field>
        <Field id="start" label="When can you start?">
          <select id="start" value={start} onChange={(e) => setStart(e.target.value)} className={`${inputClass} text-lg`}>
            {START_CHOICES.map((choice) => (
              <option key={choice.days} value={choice.days}>
                {choice.label}
              </option>
            ))}
          </select>
        </Field>
        <Field id="permit" label="Do you need a work permit?">
          <select id="permit" value={permit} onChange={(e) => setPermit(e.target.value)} className={`${inputClass} text-lg`}>
            <option value="no">No</option>
            <option value="yes">Yes</option>
          </select>
        </Field>
        <Field id="email" label="Email for interview times">
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={`${inputClass} text-lg`}
          />
        </Field>
        {error && <ErrorBox message={error} />}
      </div>
      <div className="mt-auto pt-12">
        <Button type="submit" disabled={busy} className="w-full py-4 text-lg">
          {busy ? "Saving…" : "Go to the test"}
        </Button>
      </div>
    </form>
  );
}

export default function DetailsPage() {
  const router = useRouter();
  const { token, state, reload } = useCandidate();
  const moveOn = state.kind === "loaded" && state.data.started;

  useEffect(() => {
    // Details are fixed once the test starts.
    if (moveOn && state.kind === "loaded") router.replace(stepPath(token, state.data));
  }, [moveOn, router, state, token]);

  if (state.kind !== "loaded" || moveOn) {
    return <CandidateStatus state={moveOn ? { kind: "loading" } : state} onRetry={reload} />;
  }

  return (
    <CandidatePage>
      <Link href={`/apply/${token}`} className="w-fit text-lg text-brand underline underline-offset-4">
        Back
      </Link>
      <h1 className="mt-10 text-4xl font-extrabold tracking-tight">A few details first</h1>
      <p className="mb-8 mt-3 text-lg text-muted">These don&apos;t change your test score.</p>
      <DetailsForm token={token} view={state.data} />
    </CandidatePage>
  );
}
