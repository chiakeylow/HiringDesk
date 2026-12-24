"use client";

import { useState, type FormEvent } from "react";

import { Button, inputClass } from "@/components/ui";
import type { ApprovalQuestion } from "@/lib/types";

export type QuestionEdit = { text: string; options: string[]; correct_option: number };

type Props = {
  question: ApprovalQuestion;
  busy: boolean;
  onSave: (edit: QuestionEdit) => void;
  onCancel: () => void;
};

export function QuestionEditor({ question, busy, onSave, onCancel }: Props) {
  const [text, setText] = useState(question.text);
  const [options, setOptions] = useState(question.options);
  const [correct, setCorrect] = useState(question.correct_option);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave({ text, options, correct_option: correct });
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div>
        <label htmlFor="question-text" className="mb-1.5 block font-semibold">
          Question
        </label>
        <textarea
          id="question-text"
          required
          maxLength={500}
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className={inputClass}
        />
      </div>
      <fieldset className="space-y-2">
        <legend className="mb-1.5 font-semibold">Options (choose the correct one)</legend>
        {options.map((option, i) => (
          <div key={i} className="flex items-center gap-3">
            <input
              type="radio"
              name="correct"
              id={`correct-${i}`}
              checked={correct === i}
              onChange={() => setCorrect(i)}
              className="size-5 accent-brand"
              aria-label={`Option ${i + 1} is correct`}
            />
            <label htmlFor={`option-${i}`} className="sr-only">
              Option {i + 1}
            </label>
            <input
              id={`option-${i}`}
              required
              value={option}
              onChange={(e) => setOptions(options.map((o, j) => (j === i ? e.target.value : o)))}
              className={inputClass}
            />
          </div>
        ))}
      </fieldset>
      <div className="flex gap-3">
        <Button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save question"}
        </Button>
        <Button variant="secondary" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
