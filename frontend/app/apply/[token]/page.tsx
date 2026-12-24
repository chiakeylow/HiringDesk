"use client";

import Link from "next/link";

import { CandidatePage, CandidateStatus } from "@/components/candidate-page";
import { joinNames, useCandidate } from "@/lib/candidate";
import { money } from "@/lib/types";

const startButton =
  "block w-full rounded-xl bg-white py-4 text-center text-lg font-bold text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white";

export default function InvitationPage() {
  const { token, state, reload } = useCandidate();
  if (state.kind !== "loaded") return <CandidateStatus state={state} onRetry={reload} />;

  const view = state.data;
  const level = view.level ? view.level[0].toUpperCase() + view.level.slice(1) : null;
  const salary =
    view.salary_min != null && view.salary_max != null
      ? `${money(view.salary_min)} to ${money(view.salary_max)} a month`
      : null;
  const next = view.finished
    ? { href: `/apply/${token}/done`, label: "See what happens next" }
    : view.started
      ? { href: `/apply/${token}/test`, label: "Continue the test" }
      : { href: `/apply/${token}/details`, label: "Start" };

  return (
    <CandidatePage tone="brand">
      <p className="text-xl font-extrabold">Hiring desk</p>
      <h1 className="mt-14 text-5xl font-extrabold leading-tight tracking-tight">{view.job_title}</h1>
      <p className="mt-4 text-lg">{[level, salary].filter(Boolean).join(", ")}</p>
      <p className="mt-8 text-lg">
        Hi {view.first_name}. Show us what you can do in a short test, about {view.question_count}{" "}
        minutes.
      </p>
      <ul className="mt-8 divide-y divide-white/40 border-y border-white/40 text-lg">
        <li className="py-5">
          <strong>4 quick details</strong> about salary and start date
        </li>
        <li className="py-5">
          <strong>{view.question_count} multiple choice questions</strong> on {joinNames(view.skills)}
        </li>
        <li className="py-5">
          <strong>A person decides.</strong> Our hiring team reads every result
        </li>
      </ul>
      <div className="mt-auto pt-12">
        {view.job_open || view.finished ? (
          <Link href={next.href} className={startButton}>
            {next.label}
          </Link>
        ) : (
          <p role="status" className="rounded-xl bg-white/15 p-4 text-lg">
            This job is no longer taking applications. Thank you for your interest.
          </p>
        )}
        <p className="mt-4 text-center">You can stop and come back. Answers are saved.</p>
      </div>
    </CandidatePage>
  );
}
