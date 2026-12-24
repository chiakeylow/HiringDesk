"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { Button, ErrorBox } from "@/components/ui";
import type { JobView } from "@/lib/types";

type Props = {
  job: JobView;
  sending: boolean;
  error: string | null;
  /** Resolves true when the message was saved, so the box can be cleared. */
  onSend: (text: string) => Promise<boolean>;
};

export function Chat({ job, sending, error, onSend }: Props) {
  const [text, setText] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  const canWrite = job.status === "drafting";
  const last = job.messages.at(-1);
  const chips = canWrite && last?.role === "assistant" ? last.suggested_answers : [];

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [job.messages.length]);

  async function send(message: string) {
    if (!message.trim() || sending) return;
    if (await onSend(message.trim())) setText("");
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send(text);
  }

  return (
    <div>
      <ol aria-label="Conversation" aria-live="polite" className="space-y-6">
        {job.messages.length === 0 && (
          <li className="text-lg text-muted">
            Describe the job in your own words: what the person will do and what they need to be
            good at. I will ask about anything missing, one question at a time.
          </li>
        )}
        {job.messages.map((message, i) =>
          message.role === "hr" ? (
            <li key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-brand px-6 py-4 text-lg text-white">
              {message.text}
            </li>
          ) : (
            <li key={i} className="max-w-[85%] text-lg">
              <p>{message.text}</p>
              {message.question && <p className="mt-3 font-bold">{message.question}</p>}
            </li>
          ),
        )}
        {sending && (
          <li role="status" className="text-muted">
            Updating the job description…
          </li>
        )}
      </ol>
      <div ref={endRef} />
      {chips.length > 0 && (
        <div className="mt-6 flex flex-wrap gap-3" aria-label="Suggested answers">
          {chips.map((chip) => (
            <button
              key={chip}
              type="button"
              disabled={sending}
              onClick={() => void send(chip)}
              className="rounded-full border-2 border-brand px-6 py-2.5 text-lg font-semibold text-brand hover:bg-brand-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50"
            >
              {chip}
            </button>
          ))}
        </div>
      )}
      {error && (
        <div className="mt-6">
          <ErrorBox message={error} />
        </div>
      )}
      {canWrite && (
        <form onSubmit={submit} className="mt-6 flex gap-2 rounded-2xl border border-ink/20 p-2">
          <label htmlFor="message" className="sr-only">
            Message about the job
          </label>
          <input
            id="message"
            value={text}
            maxLength={4000}
            onChange={(e) => setText(e.target.value)}
            placeholder="Write anything about the job"
            className="min-w-0 flex-1 rounded-lg px-4 text-lg focus-visible:outline-2 focus-visible:outline-brand"
          />
          <Button type="submit" disabled={sending || !text.trim()}>
            Send
          </Button>
        </form>
      )}
    </div>
  );
}
