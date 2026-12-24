"use client";

import { useParams } from "next/navigation";
import { useCallback } from "react";

import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { useLoad } from "@/lib/use-load";

export type CandidateView = components["schemas"]["CandidateView"];
export type TestView = components["schemas"]["TestView"];

export const NOT_SURE = "I am not sure";

export const START_CHOICES: { days: number; label: string }[] = [
  { days: 0, label: "Now" },
  { days: 14, label: "In 2 weeks" },
  { days: 30, label: "In 1 month" },
  { days: 60, label: "In 2 months" },
  { days: 90, label: "In 3 months or more" },
];

/** The private token from the URL, and the candidate's view loaded with it. */
export function useCandidate() {
  const { token } = useParams<{ token: string }>();
  const load = useCallback(
    async () => unwrap(await api.GET("/apply/{token}", { params: { path: { token } } })),
    [token],
  );
  return { token, ...useLoad(load) };
}

/** Which screen a candidate belongs on, so a reload or old tab lands in the right place. */
export function stepPath(token: string, view: CandidateView): string {
  if (view.finished) return `/apply/${token}/done`;
  if (view.started) return `/apply/${token}/test`;
  return `/apply/${token}`;
}

export function joinNames(names: string[]): string {
  const lower = names.map((n, i) => (i === 0 || n === n.toUpperCase() ? n : n.toLowerCase()));
  return lower.length < 2 ? lower.join("") : `${lower.slice(0, -1).join(", ")} and ${lower.at(-1)}`;
}
