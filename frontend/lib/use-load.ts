"use client";

import { useCallback, useEffect, useState } from "react";

export type LoadState<T> = { kind: "loading" } | { kind: "error" } | { kind: "loaded"; data: T };

/** Runs `load` on mount and on `reload`, tracking loading and error states. */
export function useLoad<T>(load: () => Promise<T | undefined>) {
  const [state, setState] = useState<LoadState<T>>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    load()
      .then((data) => {
        if (!cancelled) setState(data === undefined ? { kind: "error" } : { kind: "loaded", data });
      })
      .catch(() => {
        if (!cancelled) setState({ kind: "error" });
      });
    return () => {
      cancelled = true;
    };
  }, [load, attempt]);

  const reload = useCallback(() => {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  return { state, reload };
}
