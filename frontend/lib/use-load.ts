"use client";

import { useCallback, useEffect, useState } from "react";

export type LoadState<T> =
  | { kind: "loading" }
  | { kind: "error"; message?: string }
  | { kind: "loaded"; data: T };

/** Runs `load` on mount and on `reload`, tracking loading and error states.
 *  `load` may throw an Error whose message is shown to the person. */
export function useLoad<T>(load: () => Promise<T | undefined>) {
  const [state, setState] = useState<LoadState<T>>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    load()
      .then((data) => {
        if (!cancelled) setState(data === undefined ? { kind: "error" } : { kind: "loaded", data });
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setState({ kind: "error", message: error instanceof Error ? error.message : undefined });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [load, attempt]);

  const reload = useCallback(() => {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  /** Replace the loaded data after a successful change, without a reload. */
  const replace = useCallback((data: T) => setState({ kind: "loaded", data }), []);

  return { state, reload, replace };
}
