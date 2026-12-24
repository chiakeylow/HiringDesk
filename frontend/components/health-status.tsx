"use client";

import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { useLoad } from "@/lib/use-load";

type Health = components["schemas"]["HealthResponse"];

async function fetchHealth(): Promise<Health | undefined> {
  // A 503 still carries a health body, so both branches can be shown.
  const { data, error } = await api.GET("/health");
  return data ?? error;
}

export function HealthStatus() {
  const { state, reload } = useLoad(fetchHealth);

  return (
    <section aria-live="polite" className="mt-10 rounded-2xl border border-line p-8">
      {state.kind === "loading" && <p className="text-muted">Checking…</p>}
      {state.kind === "error" && (
        <div>
          <p className="font-semibold">The API did not answer.</p>
          <p className="mt-1 text-muted">Check that the backend is running, then try again.</p>
          <button
            type="button"
            onClick={reload}
            className="mt-4 rounded-lg bg-brand px-5 py-2.5 font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            Try again
          </button>
        </div>
      )}
      {state.kind === "loaded" && (
        <dl className="grid grid-cols-[8rem_1fr] gap-y-3">
          <dt className="text-muted">API</dt>
          <dd className="font-semibold">{state.data.status === "ok" ? "OK" : "Degraded"}</dd>
          <dt className="text-muted">Database</dt>
          <dd className="font-semibold">{state.data.database === "ok" ? "OK" : "Unreachable"}</dd>
        </dl>
      )}
    </section>
  );
}
