"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";

import { CandidatePage, CandidateStatus } from "@/components/candidate-page";
import { Button, ErrorBox } from "@/components/ui";
import { api, errorMessage, unwrap } from "@/lib/api/client";
import { NOT_SURE, type TestView } from "@/lib/candidate";
import { useLoad } from "@/lib/use-load";

type Choice = number | "not-sure";

function TestRunner({ token, test }: { token: string; test: TestView }) {
  const router = useRouter();
  const total = test.questions.length;
  // Resume at the first question without an answer.
  const [index, setIndex] = useState(() => {
    const first = test.questions.findIndex((q) => !test.answered.includes(q.id));
    return first === -1 ? total : first;
  });
  const [choice, setChoice] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function finish() {
    const { error: failed } = await api.POST("/apply/{token}/finish", { params: { path: { token } } });
    if (failed) throw new Error(errorMessage(failed));
    router.push(`/apply/${token}/done`);
  }

  async function next(event: FormEvent) {
    event.preventDefault();
    if (choice === null) return;
    setBusy(true);
    setError(null);
    try {
      const question = test.questions[index];
      const { error: failed } = await api.PUT("/apply/{token}/answers/{question_id}", {
        params: { path: { token, question_id: question.id } },
        body: { choice: choice === "not-sure" ? null : choice },
      });
      if (failed) throw new Error(errorMessage(failed));
      if (index + 1 >= total) {
        await finish();
        return;
      }
      setIndex(index + 1);
      setChoice(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Your answer was not saved.");
    }
    setBusy(false);
  }

  async function send() {
    setBusy(true);
    setError(null);
    try {
      await finish();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Your answers were not sent.");
      setBusy(false);
    }
  }

  if (index >= total) {
    return (
      <CandidatePage>
        <h1 className="text-4xl font-extrabold tracking-tight">You answered every question</h1>
        <p className="mt-4 text-lg text-muted">Send your answers to the hiring team.</p>
        {error && <div className="mt-6"><ErrorBox message={error} /></div>}
        <div className="mt-auto pt-12">
          <Button onClick={send} disabled={busy} className="w-full py-4 text-lg">
            {busy ? "Sending…" : "Send my answers"}
          </Button>
        </div>
      </CandidatePage>
    );
  }

  const question = test.questions[index];
  const options: { value: Choice; label: string }[] = [
    ...question.options.map((label, i) => ({ value: i as Choice, label })),
    { value: "not-sure", label: NOT_SURE },
  ];

  return (
    <CandidatePage>
      <div className="flex justify-between text-lg">
        <span className="font-semibold">
          Question {question.number} of {total}
        </span>
        <span className="text-muted">{question.skill}</span>
      </div>
      <div
        role="progressbar"
        aria-label="Progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={index}
        className="mt-4 h-2.5 rounded-full bg-paper"
      >
        <div className="h-full rounded-full bg-brand" style={{ width: `${(index / total) * 100}%` }} />
      </div>
      <form onSubmit={next} className="mt-8 flex flex-1 flex-col">
        <fieldset>
          <legend className="mb-6 text-3xl font-extrabold leading-tight tracking-tight">{question.text}</legend>
          <div className="space-y-3">
            {options.map((option) => {
              const checked = choice === option.value;
              return (
                <label
                  key={String(option.value)}
                  className={`flex cursor-pointer items-center gap-4 rounded-xl border-2 px-5 py-4 text-lg has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-brand ${
                    checked ? "border-brand bg-brand-soft" : "border-ink/20"
                  }`}
                >
                  <input
                    type="radio"
                    name={`question-${question.id}`}
                    checked={checked}
                    onChange={() => setChoice(option.value)}
                    className="size-6 shrink-0 accent-brand"
                  />
                  {option.label}
                </label>
              );
            })}
          </div>
        </fieldset>
        {error && <div className="mt-6"><ErrorBox message={error} /></div>}
        <div className="mt-auto pt-10">
          <Button type="submit" disabled={busy || choice === null} className="w-full py-4 text-lg">
            {busy ? "Saving…" : index + 1 >= total ? "Send my answers" : "Next"}
          </Button>
        </div>
      </form>
    </CandidatePage>
  );
}

export default function TestPage() {
  const { token } = useParams<{ token: string }>();
  // Starting is safe to repeat: it resumes a test already under way.
  const load = useCallback(
    async () => unwrap(await api.POST("/apply/{token}/start", { params: { path: { token } } })),
    [token],
  );
  const { state, reload } = useLoad(load);

  if (state.kind === "error") {
    return (
      <CandidatePage>
        <p className="text-xl font-extrabold">Hiring desk</p>
        <div className="mt-12 space-y-4">
          <ErrorBox message={state.message ?? "The test did not load."} onRetry={reload} />
          <Link href={`/apply/${token}`} className="block text-lg text-brand underline underline-offset-4">
            Back to your invitation
          </Link>
        </div>
      </CandidatePage>
    );
  }
  if (state.kind === "loading") return <CandidateStatus state={state} onRetry={reload} />;
  return <TestRunner token={token} test={state.data} />;
}
