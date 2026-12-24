import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type JobView = Schemas["JobView"];
export type JobDraft = Schemas["JobDraft"];
export type JobSummary = Schemas["JobSummary"];
export type ApprovalView = Schemas["ApprovalView"];
export type ApprovalSettings = Schemas["ApprovalSettings"];
export type ApprovalQuestion = Schemas["ApprovalQuestion"];
export type Filters = Schemas["Filters"];

export const STATUS_LABELS: Record<JobView["status"], string> = {
  drafting: "draft",
  awaiting_approval: "waiting for approval",
  open: "open",
  closed: "closed",
};

export const START_OPTIONS: { days: number | null; label: string }[] = [
  { days: 30, label: "Within 1 month" },
  { days: 90, label: "Within 3 months" },
  { days: null, label: "No rush" },
];

export function startLabel(days: number | null | undefined): string {
  return START_OPTIONS.find((o) => o.days === (days ?? null))?.label ?? `Within ${days} days`;
}

export function money(value: number): string {
  return `$${value.toLocaleString("en-US")}`;
}
