"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button, ErrorBox, inputClass } from "@/components/ui";
import { api, errorMessage } from "@/lib/api/client";

/** Only same-site paths, so the login page cannot send anyone elsewhere. */
function nextPath(): string {
  const next = new URLSearchParams(window.location.search).get("next") ?? "";
  return next.startsWith("/hr") && !next.startsWith("/hr/login") ? next : "/hr";
}

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const { error: failed } = await api.POST("/auth/login", { body: { email, password } });
    if (failed) {
      setError(errorMessage(failed));
      setBusy(false);
      return;
    }
    router.push(nextPath());
  }

  return (
    <main className="mx-auto max-w-md px-6 py-16">
      <p className="text-xl font-extrabold">Hiring desk</p>
      <h1 className="mt-10 text-4xl font-extrabold tracking-tight">Log in</h1>
      <p className="mt-3 text-muted">For HR. Candidates use the private link in their invitation.</p>
      <form onSubmit={submit} className="mt-8 space-y-5">
        <div>
          <label htmlFor="email" className="mb-1.5 block font-semibold">
            Email
          </label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={inputClass}
          />
        </div>
        <div>
          <label htmlFor="password" className="mb-1.5 block font-semibold">
            Password
          </label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={inputClass}
          />
        </div>
        {error && <ErrorBox message={error} />}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? "Logging in…" : "Log in"}
        </Button>
      </form>
    </main>
  );
}
