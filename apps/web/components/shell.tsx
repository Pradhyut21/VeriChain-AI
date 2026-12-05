"use client";

import Link from "next/link";
import {
  Activity,
  FlaskConical,
  LayoutDashboard,
  ListFilter,
  ScrollText,
  ShieldCheck,
} from "lucide-react";
import { Brand } from "@/components/brand";

export const tabs = {
  overview: { label: "Overview", icon: LayoutDashboard },
  lab: { label: "Decision Lab", icon: FlaskConical },
  review: { label: "Review queue", icon: ListFilter },
  ledger: { label: "Audit ledger", icon: ScrollText },
  benchmarks: { label: "TrustBench", icon: Activity },
};

export type View = keyof typeof tabs;

export function Shell({
  view,
  children,
}: {
  view: View;
  children: React.ReactNode;
}) {
  return (
    <div className="workspace">
      <aside className="sidebar">
        <Brand />
        <nav aria-label="Workspace navigation">
          {Object.entries(tabs).map(([key, item]) => (
            <Link
              key={key}
              className={view === key ? "active" : undefined}
              aria-current={view === key ? "page" : undefined}
              href={`/${key}`}
            >
              <item.icon size={18} />
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-foot">
          <ShieldCheck size={16} />
          <span>Procurement workspace</span>
        </div>
      </aside>
      <div className="workspace-body">
        <header className="topbar">
          <span>
            Workspace <span className="breadcrumb">/</span> {tabs[view].label}
          </span>
          <Link href="/lab" className="compact-link">
            Run a decision
          </Link>
        </header>
        <main className={`page page-${view}`}>{children}</main>
      </div>
    </div>
  );
}
