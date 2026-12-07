/** @type {import('next').NextConfig} */
const PRODUCTION_API = "https://checkmoto-api.onrender.com";

// `.env.local` is for local dev and points at 127.0.0.1. A production build must
// never bake that address in: phone and laptop visitors cannot reach it, and the
// CSP blocks the request. Override it instead of shipping a dead app.
const configuredApi = process.env.NEXT_PUBLIC_API_URL;
const localApi = Boolean(
  configuredApi && /^https?:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(configuredApi),
);
const apiUrl =
  process.env.NODE_ENV === "production" && (!configuredApi || localApi)
    ? PRODUCTION_API
    : configuredApi;

if (localApi && process.env.NODE_ENV === "production") {
  console.warn(
    `[checkmoto] Ignoring localhost NEXT_PUBLIC_API_URL in the production build; using ${PRODUCTION_API}.`,
  );
}

const nextConfig = {
  output: "export",
  images: { unoptimized: true },
  // Firebase Hosting cleanUrls serves /privacy from privacy.html; the SPA rewrite
  // would otherwise catch the path and serve the app shell instead.
  trailingSlash: false,
  env: apiUrl ? { NEXT_PUBLIC_API_URL: apiUrl } : {},
};

export default nextConfig;
