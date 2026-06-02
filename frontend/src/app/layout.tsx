/**
 * CONSULTAI Root Layout
 * Purpose: Application shell with fonts and global styles.
 * Why it exists: Next.js App Router requires root layout for all pages.
 * Dependencies: globals.css, metadata API.
 * Future extension: Theme provider; toast notifications; analytics.
 */
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CONSULTAI",
  description: "Multi-Agent AI Software Consulting Platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="min-h-screen">{children}</div>
      </body>
    </html>
  );
}
