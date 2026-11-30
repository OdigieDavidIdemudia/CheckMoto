/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  images: { unoptimized: true },
  // Firebase Hosting cleanUrls serves /privacy from privacy.html; the SPA rewrite
  // would otherwise catch the path and serve the app shell instead.
  trailingSlash: false,
};

export default nextConfig;
