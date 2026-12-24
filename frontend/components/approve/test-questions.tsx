"use client";

import { useState } from "react";

import { QuestionEditor, type QuestionEdit } from "@/components/approve/question-editor";
import { Button } from "@/components/ui";
import type { ApprovalQuestion, ApprovalView } from "@/lib/types";

type Props = {
  view: ApprovalView;
  busy: boolean;
  onEdit: (questionId: string, edit: QuestionEdit) => Promise<boolean>;
  onSwap: (questionId: string) => Promise<void>;
};

function countsText(view: ApprovalView): string {
  const counts = view.skills.map((skill) => {
    const n = view.questions.filter((q) => q.skill === skill.name).length;
    return `${n} ${skill.name === skill.name.toUpperCase() ? skill.name : skill.name.toLowerCase()}`;
  });
  return `${view.questions.length} multiple choice: ${counts.join(", ")}.`;
}

function Options({ question }: { question: ApprovalQuestion }) {
  return (
    <ul className="mt-4 space-y-2">
      {question.options.map((option, i) => (
        <li
          key={i}
          className={`rounded-lg px-4 py-3 ${i === question.correct_option ? "bg-brand-soft" : "bg-paper"}`}
        >
          {option}
          {i === question.correct_option && " (correct answer)"}
        </li>
      ))}
    </ul>
  );
}

export function TestQuestions({ view, busy, onEdit, onSwap }: Props) {
  const [index, setIndex] = useState(0);
  const [editing, setEditing] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const total = view.questions.length;
  const question = view.questions[Math.min(index, total - 1)];

  if (!question) return <p className="text-muted">This test has no questions yet.</p>;

  async function save(edit: QuestionEdit) {
    if (await onEdit(question.id, edit)) setEditing(false);
  }

  return (
    <div>
      <p className="text-lg text-muted">{countsText(view)}</p>
      <article aria-label={`Question ${index + 1} of ${total}`} className="mt-5 rounded-2xl border border-line p-6">
        <div className="flex items-center justify-between gap-4 text-muted">
          <span>
            {question.skill}, {question.sub_skill.toLowerCase()}
          </span>
          <span className="flex items-center gap-1">
            <button
              type="button"
              aria-label="Previous question"
              disabled={index === 0 || editing}
              onClick={() => setIndex(index - 1)}
              className="rounded px-2 py-1 hover:bg-paper disabled:opacity-30"
            >
              ‹
            </button>
            {index + 1} of {total}
            <button
              type="button"
              aria-label="Next question"
              disabled={index >= total - 1 || editing}
              onClick={() => setIndex(index + 1)}
              className="rounded px-2 py-1 hover:bg-paper disabled:opacity-30"
            >
              ›
            </button>
          </span>
        </div>
        {editing ? (
          <div className="mt-4">
            <QuestionEditor key={question.id} question={question} busy={busy} onSave={save} onCancel={() => setEditing(false)} />
          </div>
        ) : (
          <>
            <p className="mt-3 text-xl font-bold">{question.text}</p>
            <Options question={question} />
            <div className="mt-5 flex flex-wrap items-center gap-3">
              {!view.locked && (
                <>
                  <Button variant="secondary" disabled={busy} onClick={() => setEditing(true)}>
                    Edit
                  </Button>
                  <Button variant="secondary" disabled={busy} onClick={() => void onSwap(question.id)}>
                    {busy ? "Working…" : "Swap for another"}
                  </Button>
                </>
              )}
              <Button variant="link" className="ml-2" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
                {showAll ? "Hide the list" : `See all ${total}`}
              </Button>
            </div>
          </>
        )}
      </article>
      {showAll && (
        <ol className="mt-6 space-y-6" aria-label="All questions">
          {view.questions.map((q, i) => (
            <li key={q.id}>
              <button
                type="button"
                onClick={() => setIndex(i)}
                className="text-left font-bold hover:text-brand focus-visible:outline-2 focus-visible:outline-brand"
              >
                {i + 1}. {q.text}
              </button>
              <p className="text-sm text-muted">
                {q.skill}, {q.sub_skill.toLowerCase()}
              </p>
              <Options question={q} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
