import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

// Same-origin: next.config.ts forwards /api/* to the FastAPI backend.
export const api = createClient<paths>({ baseUrl: "/api" });

export const LOGIN_PATH = "/hr/login";

// Any HR call without a valid session sends the person to the login page, then back.
api.use({
  onResponse({ response, schemaPath }) {
    if (response.status === 401 && schemaPath !== "/auth/login" && typeof window !== "undefined") {
      const next = encodeURIComponent(window.location.pathname);
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- outside React there is no router, and a full load drops stale page state.
      window.location.href = `${LOGIN_PATH}?next=${next}`;
    }
  },
});

type ErrorResponse = components["schemas"]["ErrorResponse"];

/** The backend's message for a failed call, or a plain fallback. */
export function errorMessage(error: unknown): string {
  const message = (error as Partial<ErrorResponse> | undefined)?.error?.message;
  if (typeof message === "string") return message;
  // FastAPI's own 422 shape: a field did not pass the schema.
  if (Array.isArray((error as { detail?: unknown } | undefined)?.detail)) {
    return "Some of what you entered is not valid. Check it and try again.";
  }
  return "Something went wrong. Please try again.";
}

/** The data of a successful call; otherwise throws an Error with the backend's message. */
export function unwrap<T>(result: { data?: T; error?: unknown }): T {
  if (result.data === undefined) throw new Error(errorMessage(result.error));
  return result.data;
}
