import Link from "next/link";

import { HealthStatus } from "@/components/health-status";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-16">
      <p className="text-lg font-bold">Hiring desk</p>
      <h1 className="mt-10 text-4xl font-extrabold tracking-tight">System check</h1>
      <p className="mt-3 text-muted">Shows whether the API and the database are reachable.</p>
      <HealthStatus />
      <p className="mt-10">
        <Link href="/hr" className="font-semibold text-brand underline-offset-4 hover:underline">
          Go to the HR desk
        </Link>
      </p>
    </main>
  );
}
