"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { api, LOGIN_PATH } from "@/lib/api/client";
import { STATUS_LABELS, type JobView } from "@/lib/types";

type Tab = "describe" | "approve" | "shortlist";

const TABS: { key: Tab; label: string }[] = [
  { key: "describe", label: "Describe" },
  { key: "approve", label: "Approve" },
  { key: "shortlist", label: "Shortlist" },
];

const tabClass = "rounded-lg px-4 py-2 font-semibold focus-visible:outline-2 focus-visible:outline-brand";

type Props = {
  job?: { id: string; title: string; status: JobView["status"] };
  active?: Tab;
  /** Tabs that cannot be opened yet, e.g. Approve before the test exists. */
  unavailable?: Tab[];
};

export function HrNav({ job, active, unavailable = [] }: Props) {
  const router = useRouter();

  async function logOut() {
    await api.POST("/auth/logout");
    router.push(LOGIN_PATH);
  }

  return (
    <header className="border-b border-line">
      <nav aria-label="Main" className="mx-auto flex max-w-7xl flex-wrap items-center gap-2 px-6 py-4">
        <Link href="/hr" className="mr-6 text-xl font-extrabold">
          Hiring desk
        </Link>
        {job &&
          TABS.map(({ key, label }) => {
            // The shortlist arrives in a later phase.
            const blocked = unavailable.includes(key) || key === "shortlist";
            if (key === active) {
              return (
                <span key={key} aria-current="page" className={`${tabClass} bg-ink text-white`}>
                  {label}
                </span>
              );
            }
            if (blocked) {
              return (
                <span key={key} aria-disabled="true" className={`${tabClass} text-muted/60`}>
                  {label}
                </span>
              );
            }
            return (
              <Link key={key} href={`/hr/jobs/${job.id}/${key}`} className={`${tabClass} hover:bg-paper`}>
                {label}
              </Link>
            );
          })}
        <span className="ml-auto text-muted">
          {job ? `${job.title}, ${STATUS_LABELS[job.status]}` : ""}
        </span>
        <button
          type="button"
          onClick={logOut}
          className="ml-4 text-sm font-semibold text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-brand"
        >
          Log out
        </button>
      </nav>
    </header>
  );
}
