import type { ApprovalView } from "@/lib/types";

// Design colours first; extra skills get two more that stay readable.
const COLOURS = [
  { bar: "bg-brand", text: "text-white" },
  { bar: "bg-ink", text: "text-white" },
  { bar: "bg-highlight", text: "text-ink" },
  { bar: "bg-[#8d96f0]", text: "text-ink" },
  { bar: "bg-[#c9c9c2]", text: "text-ink" },
];
const STEP = 5;

// Snap to the next multiple of 5, so equal starting weights like 34/33/33 can reach 40/40/20.
const up = (weight: number) => Math.min(100, (Math.floor(weight / STEP) + 1) * STEP);
const down = (weight: number) => Math.max(0, (Math.ceil(weight / STEP) - 1) * STEP);

type Props = {
  skills: ApprovalView["skills"];
  disabled: boolean;
  onChange: (skillId: string, weight: number) => void;
};

const stepper =
  "size-12 rounded-lg border border-ink/20 text-xl focus-visible:outline-2 focus-visible:outline-brand disabled:opacity-40";

export function Weights({ skills, disabled, onChange }: Props) {
  return (
    <section aria-labelledby="weights-title">
      <h2 id="weights-title" className="sr-only">
        Skill weights
      </h2>
      <div className="flex h-20 overflow-hidden rounded-2xl bg-paper" aria-hidden="true">
        {skills.map((skill, i) =>
          skill.weight > 0 ? (
            <div
              key={skill.id}
              style={{ width: `${skill.weight}%` }}
              className={`${COLOURS[i % COLOURS.length].bar} ${COLOURS[i % COLOURS.length].text} flex items-center overflow-hidden px-6 text-3xl font-extrabold`}
            >
              {skill.weight}%
            </div>
          ) : null,
        )}
      </div>
      <div className="mt-8 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
        {skills.map((skill, i) => (
          <div key={skill.id}>
            <h3 className="flex items-center gap-3 text-2xl font-bold">
              <span className={`size-5 rounded ${COLOURS[i % COLOURS.length].bar}`} aria-hidden="true" />
              {skill.name}
            </h3>
            <p className="mt-2 text-lg text-muted">
              {skill.sub_skills.map((s, j) => (j === 0 ? s.name : s.name.toLowerCase())).join(", ")}
            </p>
            <div className="mt-4 flex items-center gap-6">
              <button
                type="button"
                className={stepper}
                disabled={disabled || skill.weight <= 0}
                aria-label={`Lower ${skill.name} weight`}
                onClick={() => onChange(skill.id, down(skill.weight))}
              >
                −
              </button>
              <output aria-label={`${skill.name} weight`} className="w-16 text-center text-2xl font-bold">
                {skill.weight}%
              </output>
              <button
                type="button"
                className={stepper}
                disabled={disabled || skill.weight >= 100}
                aria-label={`Raise ${skill.name} weight`}
                onClick={() => onChange(skill.id, up(skill.weight))}
              >
                +
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
