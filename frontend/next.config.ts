/**
 * CONSULTAI Next.js Configuration
 * Purpose: Configure Next.js build and runtime for the web application.
 * Why it exists: Required entry config for Next.js 15 App Router deployment.
 * Dependencies: next package.
 * Future extension: Remote image domains; security headers; i18n.
 */
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
};

export default nextConfig;
