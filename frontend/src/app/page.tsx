/**
 * CONSULTAI Landing Page
 * Purpose: Marketing entry and navigation to auth flows.
 * Why it exists: Default route directs new users to register/login.
 * Dependencies: Next.js Link.
 * Future extension: Pricing; feature sections; demo video.
 */
import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="mx-auto flex max-w-3xl flex-col items-center gap-8 px-6 py-24 text-center">
      <p className="text-sm font-medium uppercase tracking-wider text-primary">CONSULTAI</p>
      <h1 className="text-4xl font-bold tracking-tight">
        Turn product ideas into implementation-ready plans
      </h1>
      <p className="text-muted-foreground">
        A multi-agent consulting team — Business Analyst, Architect, and CTO Review — orchestrated
        for your startup.
      </p>
      <div className="flex gap-4">
        <Link href="/register">
          <Button>Get started</Button>
        </Link>
        <Link href="/login">
          <Button variant="outline">Sign in</Button>
        </Link>
      </div>
    </main>
  );
}
