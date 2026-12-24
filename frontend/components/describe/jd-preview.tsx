import type { ReactNode } from "react";

import { money, type JobView } from "@/lib/types";

const START_LABELS = {
  within_1_month: "Within 1 month",
  within_3_months: "Within 3 months",
  no_rush: "No rush",
} as const;

const WAITING = "Waiting for your answer";

function Mark({ on, children }: { on: boolean; children: ReactNode }) {
  return on ? <mark className="bg-highlight px-1 text-ink">{children}</mark> : <>{children}</>;
}

function List({ title, items, marked }: { title: string; items: string[]; marked: string[] }) {
  if (items.length === 0) return null;
  return (
    <>
      <h3 className="mt-8 text-xl font-bold">{title}</h3>
      <ul className="mt-3 list-disc space-y-1.5 pl-5">
        {items.map((item) => (
          <li key={item}>
            <Mark on={marked.includes(item)}>{item}</Mark>
          </li>
        ))}
      </ul>
    </>
  );
}

export function JdPreview({ job }: { job: JobView }) {
  const { draft, highlight, missing_topics: missing } = job;
  const changed = (field: string) => highlight.fields.includes(field);
  const salary =
    draft.salary_min != null && draft.salary_max != null
      ? `${money(draft.salary_min)} to ${money(draft.salary_max)} a month`
      : null;
  const permit =
    draft.work_permit_required == null
      ? null
      : draft.work_permit_required
        ? "Must already have the right to work"
        : "We can help with a permit";
  const rows: [string, string, string | null][] = [
    ["Salary", "salary", salary],
    ["Level", "level", draft.level ? draft.level[0].toUpperCase() + draft.level.slice(1) : null],
    ["Start", "start", draft.start ? START_LABELS[draft.start] : null],
    ["Work permit", "work_permit_required", permit],
    ["Shortlist at", "pass_mark", draft.pass_mark != null ? `${draft.pass_mark}% match or more` : null],
  ];

  return (
    <div>
      <article aria-label="Job description preview" className="rounded-2xl border border-line bg-white p-8">
        <div className="flex justify-between gap-4 text-muted">
          <span>Job description preview</span>
          <span>
            {missing.length === 0
              ? "Nothing missing"
              : `${missing.length} detail${missing.length === 1 ? "" : "s"} missing`}
          </span>
        </div>
        <h2 className="mt-6 text-4xl font-extrabold tracking-tight">
          <Mark on={changed("title")}>{draft.title || "Job title"}</Mark>
        </h2>
        {draft.summary && (
          <p className="mt-4 text-lg">
            <Mark on={changed("summary")}>{draft.summary}</Mark>
          </p>
        )}
        <List title="What you will do" items={draft.duties ?? []} marked={highlight.items} />
        <List title="What you need" items={draft.needs ?? []} marked={highlight.items} />
        <dl className="mt-8 grid grid-cols-[9rem_1fr] gap-y-3 border-t border-line pt-6">
          {rows.map(([label, field, value]) => (
            <div key={field} className="contents">
              <dt className="text-muted">{label}</dt>
              <dd className="font-semibold">
                <Mark on={changed(field)}>{value ?? WAITING}</Mark>
              </dd>
            </div>
          ))}
        </dl>
      </article>
      <p className="mt-4 text-muted">
        <mark className="bg-highlight px-1 text-ink">Highlighted</mark> text came from your latest
        answers.
      </p>
    </div>
  );
}
