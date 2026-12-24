import createClient from "openapi-fetch";

import type { paths } from "./schema";

// Same-origin: next.config.ts forwards /api/* to the FastAPI backend.
export const api = createClient<paths>({ baseUrl: "/api" });
