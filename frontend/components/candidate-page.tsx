import type { ReactNode } from "react";

import { ErrorBox, Loading } from "@/components/ui";
import type { LoadState } from "@/lib/use-load";

const tones = {
  white: "bg-white text-ink",
  brand: "bg-brand text-white",
  highlight: "bg-highlight text-ink",
};

/** Phone-first column. On desktop it stays a readable width in the middle. */
export function CandidatePage({ tone = "white", children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return (
    <div className={`min-h-dvh ${tones[tone]}`}>
      <main className="mx-auto flex min-h-dvh max-w-lg flex-col px-6 py-8 sm:py-12">{children}</main>
    </div>
  );
}

/** Loading and error screens shared by every candidate step. */
export function CandidateStatus({ state, onRetry }: { state: LoadState<unknown>; onRetry: () => void }) {
  return (
    <CandidatePage>
      <p className="text-xl font-extrabold">Hiring desk</p>
      <div className="mt-12">
        {state.kind === "loading" && <Loading />}
        {state.kind === "error" && (
          <ErrorBox message={state.message ?? "This page did not load."} onRetry={onRetry} />
        )}
      </div>
    </CandidatePage>
  );
}
