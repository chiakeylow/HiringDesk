import type { ReactNode } from "react";

import { inputClass } from "@/components/ui";
import { START_OPTIONS, startLabel, type ApprovalSettings } from "@/lib/types";

type Props = {
  settings: ApprovalSettings;
  disabled: boolean;
  onChange: (changes: Partial<ApprovalSettings>) => void;
};

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-lg font-semibold">
        {label}
      </label>
      {children}
    </div>
  );
}

/** Empty means "not set"; anything else must be a whole number. */
function toNumber(value: string): number | null {
  const cleaned = value.replace(/[$,\s%]/g, "");
  return cleaned === "" ? null : Number.parseInt(cleaned, 10);
}

export function FiltersForm({ settings, disabled, onChange }: Props) {
  const { filters } = settings;
  const startDays = filters.start_within_days ?? null;
  const startOptions = START_OPTIONS.some((o) => o.days === startDays)
    ? START_OPTIONS
    : [...START_OPTIONS, { days: startDays, label: startLabel(startDays) }];
  const setFilters = (changes: Partial<ApprovalSettings["filters"]>) =>
    onChange({ filters: { ...filters, ...changes } });

  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <Field id="salary-min" label="Lowest salary">
        <input
          id="salary-min"
          inputMode="numeric"
          defaultValue={filters.salary_min ?? ""}
          disabled={disabled}
          onBlur={(e) => setFilters({ salary_min: toNumber(e.target.value) })}
          className={inputClass}
        />
      </Field>
      <Field id="salary-max" label="Highest salary">
        <input
          id="salary-max"
          inputMode="numeric"
          defaultValue={filters.salary_max ?? ""}
          disabled={disabled}
          onBlur={(e) => setFilters({ salary_max: toNumber(e.target.value) })}
          className={inputClass}
        />
      </Field>
      <Field id="start" label="Can start">
        <select
          id="start"
          value={startDays ?? ""}
          disabled={disabled}
          onChange={(e) => setFilters({ start_within_days: toNumber(e.target.value) })}
          className={inputClass}
        >
          {startOptions.map((o) => (
            <option key={o.label} value={o.days ?? ""}>
              {o.label}
            </option>
          ))}
        </select>
      </Field>
      <Field id="permit" label="Work permit">
        <select
          id="permit"
          value={filters.work_permit_required ? "needed" : "not-needed"}
          disabled={disabled}
          onChange={(e) => setFilters({ work_permit_required: e.target.value === "needed" })}
          className={inputClass}
        >
          <option value="needed">Needed</option>
          <option value="not-needed">Not needed, we can help</option>
        </select>
      </Field>
      <Field id="pass-mark" label="Shortlist at (match %)">
        <input
          id="pass-mark"
          inputMode="numeric"
          defaultValue={settings.pass_mark ?? ""}
          disabled={disabled}
          aria-describedby="pass-mark-help"
          onBlur={(e) => onChange({ pass_mark: toNumber(e.target.value) })}
          className={inputClass}
        />
        <p id="pass-mark-help" className="mt-1.5 text-sm text-muted">
          Everyone stays visible and you decide on every candidate. Leave it empty to shortlist
          nobody automatically.
        </p>
      </Field>
      <Field id="reply-by" label="Reply to candidates by">
        <input
          id="reply-by"
          type="date"
          defaultValue={settings.reply_by ?? ""}
          disabled={disabled}
          onBlur={(e) => onChange({ reply_by: e.target.value || null })}
          className={inputClass}
        />
      </Field>
    </div>
  );
}
