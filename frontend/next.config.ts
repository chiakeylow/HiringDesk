import type { NextConfig } from "next";

// Read at build time: rewrites are baked into the build output.
const apiUrl = process.env.API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  // The browser only talks to Next.js; /api/* is forwarded to FastAPI so
  // cookies stay on one origin and no business logic lives here.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
