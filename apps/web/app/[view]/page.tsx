import { notFound } from "next/navigation";
import { Suspense } from "react";
import { Views } from "@/components/views";

const views = ["overview", "lab", "review", "ledger", "benchmarks"] as const;
type View = (typeof views)[number];

export function generateStaticParams() {
  return views.map((view) => ({ view }));
}

export default async function Page({
  params,
}: {
  params: Promise<{ view: string }>;
}) {
  const { view } = await params;
  if (!views.includes(view as View)) notFound();
  return (
    <Suspense fallback={<p role="status">Loading workspace…</p>}>
      <Views view={view as View} />
    </Suspense>
  );
}
