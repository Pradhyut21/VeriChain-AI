import { CircleAlert, LoaderCircle, type LucideIcon } from "lucide-react";
import type { Verdict } from "@/lib/api";

export function Heading({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children}
    </div>
  );
}
export function Badge({ verdict }: { verdict: Verdict }) {
  return (
    <span className={`verdict verdict-${verdict.toLowerCase()}`}>
      <span className="pip" />
      {verdict === "APPROVE"
        ? "Approved"
        : verdict === "BLOCK"
          ? "Blocked"
          : "Review"}
    </span>
  );
}
export function Loading() {
  return (
    <div className="callout" role="status">
      <LoaderCircle size={17} className="spin" /> Loading records…
    </div>
  );
}
export function Failure({ error }: { error: Error }) {
  return (
    <div className="callout error" role="alert">
      <CircleAlert size={17} />
      {error.message}
    </div>
  );
}
export function Empty({
  icon: Icon,
  title,
  description,
  children,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={23} />
      </div>
      <h2>{title}</h2>
      <p>{description}</p>
      {children}
    </div>
  );
}
