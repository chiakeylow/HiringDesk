import type { ButtonHTMLAttributes } from "react";

const focus = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";
const disabled = "disabled:cursor-not-allowed disabled:opacity-50";

const variants = {
  primary: `rounded-lg bg-brand px-6 py-3 font-semibold text-white ${focus} ${disabled}`,
  secondary: `rounded-lg border border-ink/20 bg-white px-5 py-2.5 font-semibold ${focus} ${disabled}`,
  link: `font-semibold text-brand underline-offset-4 hover:underline ${focus} ${disabled}`,
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants };

export function Button({ variant = "primary", className = "", type = "button", ...props }: ButtonProps) {
  return <button type={type} className={`${variants[variant]} ${className}`} {...props} />;
}

export const inputClass = `w-full rounded-lg border border-ink/20 bg-white px-4 py-3 ${focus} ${disabled}`;

export function Loading({ text = "Loading…" }: { text?: string }) {
  return (
    <p role="status" className="text-muted">
      {text}
    </p>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4">
      <p className="font-semibold text-red-900">{message}</p>
      {onRetry && (
        <Button variant="secondary" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
