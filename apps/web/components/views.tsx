"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  Check,
  CircleAlert,
  FlaskConical,
  Hash,
  ListChecks,
  ShieldAlert,
  ShieldCheck,
  Timer,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  api,
  type Benchmark,
  type DecisionSummary,
  type Event,
  type Ledger,
  type Metrics,
} from "@/lib/api";
import { money, percent } from "@/lib/utils";
import { Lab } from "@/components/decision-lab";
import { Shell, type View } from "@/components/shell";
import { Badge, Empty, Failure, Heading, Loading } from "@/components/shared";
import { Button } from "@/components/ui/button";

function Cases({ review = false }: { review?: boolean }) {
  const [offset, setOffset] = useState(0);
  const size = review ? 20 : 10;
  const rows = useQuery({
    queryKey: ["decisions", review, offset],
    placeholderData: keepPreviousData,
    queryFn: () =>
      api<DecisionSummary[]>(
        `/decisions?limit=${size}&offset=${offset}${review ? "&verdict=REVIEW" : ""}`,
      ),
  });
  return (
    <section className="panel">
      <div className="panel-head">
        <span>
          <ListChecks size={18} />
          {review ? "Cases requiring review" : "Recent decisions"}
        </span>
      </div>
      {rows.isPending && <Loading />}
      {rows.error && <Failure error={rows.error} />}
      {rows.data?.length === 0 && (
        <Empty
          icon={review ? ShieldCheck : FlaskConical}
          title={review ? "Review queue is clear" : "No decisions yet"}
          description={
            review
              ? "Decisions requiring evidence or policy review will appear here."
              : "Run a synthetic scenario to create your first auditable decision."
          }
        >
          <Button variant="outline" asChild size="sm">
            <Link href="/lab">
              Open Decision Lab <ArrowRight size={15} />
            </Link>
          </Button>
        </Empty>
      )}
      {!!rows.data?.length && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Purchase</th>
                <th>Supplier</th>
                <th>Amount</th>
                <th>Verdict</th>
                <th>{review ? "Review status" : "Reliability"}</th>
              </tr>
            </thead>
            <tbody>
              {rows.data.map((row) => (
                <tr key={row.id}>
                  <td>
                    <Link className="table-link" href={`/lab?id=${row.id}`}>
                      {row.reference}
                    </Link>
                    {row.synthetic && <span className="pill">Synthetic</span>}
                  </td>
                  <td>{row.vendor}</td>
                  <td>{money(row.amount_minor, row.currency)}</td>
                  <td>
                    <Badge verdict={row.receipt.decision} />
                  </td>
                  <td>
                    {review
                      ? row.outcome
                        ? "Outcome recorded"
                        : "Awaiting review"
                      : percent(row.reliability.score)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(offset > 0 || rows.data?.length === size) && (
        <div className="pager">
          <Button
            variant="outline"
            size="sm"
            disabled={!offset || rows.isFetching}
            onClick={() => setOffset(Math.max(0, offset - size))}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={rows.data?.length !== size || rows.isFetching}
            onClick={() => setOffset(offset + size)}
          >
            Next
          </Button>
        </div>
      )}
    </section>
  );
}

function Overview() {
  const metric = useQuery({
    queryKey: ["metrics"],
    queryFn: () => api<Metrics>("/metrics"),
  });
  const figures = metric.data
    ? [
        { label: "Total decisions", value: metric.data.decisions, icon: Hash },
        {
          label: "Approved",
          value: metric.data.counts.APPROVE,
          icon: ShieldCheck,
        },
        {
          label: "Require review",
          value: metric.data.counts.REVIEW,
          icon: Timer,
        },
        {
          label: "Blocked",
          value: metric.data.counts.BLOCK,
          icon: ShieldAlert,
        },
      ]
    : [];
  return (
    <>
      <Heading
        title="Decision overview"
        description="Procurement verdicts and reviewed outcomes from this workspace."
      >
        <Button asChild>
          <Link href="/lab">
            Open Decision Lab <ArrowRight size={16} />
          </Link>
        </Button>
      </Heading>
      {metric.isPending && <Loading />}
      {metric.error && <Failure error={metric.error} />}
      {!!figures.length && (
        <div className="stat-grid">
          {figures.map(({ label, value, icon: Icon }) => (
            <article className="panel metric" key={label}>
              <div>
                <span>{label}</span>
                <Icon size={18} />
              </div>
              <strong>{value}</strong>
            </article>
          ))}
        </div>
      )}
      <Cases />
      {metric.data && (
        <section className="panel feedback-summary">
          <div className="panel-head">
            <span>
              <Activity size={18} /> Outcome feedback
            </span>
          </div>
          <div className="feedback-grid">
            {Object.entries(metric.data.feedback).map(([name, cohort]) => (
              <div key={name}>
                <strong>
                  {name === "synthetic" ? "Synthetic" : "Reviewer-reported"}
                </strong>
                <span>
                  {cohort.outcomes} recorded · {cohort.correct} matched verdict
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

function AuditLedger() {
  const [before, setBefore] = useState<number[]>([]);
  const cursor = before[before.length - 1];
  const events = useQuery({
    queryKey: ["ledger", "events", cursor],
    queryFn: () =>
      api<Event[]>(
        `/ledger/events?limit=20${cursor ? `&before=${cursor}` : ""}`,
      ),
  });
  const check = useQuery({
    queryKey: ["ledger", "verification"],
    queryFn: () => api<Ledger>("/ledger/verify"),
    enabled: false,
  });
  return (
    <>
      <Heading
        title="Audit ledger"
        description="Inspect sealed decision and outcome events, then verify their SHA-256 chain."
      >
        <Button
          onClick={() => void check.refetch()}
          disabled={check.isFetching}
        >
          <ShieldCheck size={17} />
          {check.isFetching ? "Verifying…" : "Verify ledger"}
        </Button>
      </Heading>
      {check.error && <Failure error={check.error} />}
      {check.data && (
        <div
          role="status"
          className={`callout ${check.data.valid ? "success" : "error"}`}
        >
          {check.data.valid ? <Check size={17} /> : <CircleAlert size={17} />}
          <div>
            <strong>
              {check.data.valid
                ? "Chain verification passed"
                : "Chain verification failed"}
            </strong>
            <p>
              {check.data.error ??
                `Verified through event #${check.data.head.sequence}. ${check.data.checkpoint ? `Trusted checkpoint #${check.data.checkpoint.sequence} matched.` : "External checkpoint unavailable."}`}
            </p>
          </div>
        </div>
      )}
      <section className="panel">
        <div className="panel-head">
          <span>
            <Hash size={18} /> Ledger events
          </span>
        </div>
        {events.isPending && <Loading />}
        {events.error && <Failure error={events.error} />}
        {events.data?.length === 0 && (
          <Empty
            icon={Hash}
            title="No events on this page"
            description="Each completed decision generates a sealed audit event."
          />
        )}
        {!!events.data?.length && (
          <div className="ledger-list">
            {events.data.map((event) => (
              <details key={event.sequence}>
                <summary>
                  <code>#{event.sequence}</code>
                  <span>{event.kind}</span>
                  <time dateTime={event.timestamp}>
                    {new Date(event.timestamp).toLocaleString()}
                  </time>
                  <code>{event.hash.slice(0, 16)}…</code>
                </summary>
                <div className="event-detail">
                  <p>
                    <strong>Hash</strong>
                    <code>{event.hash}</code>
                  </p>
                  <p>
                    <strong>Previous hash</strong>
                    <code>{event.previous_hash}</code>
                  </p>
                  <p>
                    <strong>Decision</strong>
                    <Link href={`/lab?id=${event.reference}`}>
                      {event.reference}
                    </Link>
                  </p>
                  <pre>{JSON.stringify(event.payload, null, 2)}</pre>
                </div>
              </details>
            ))}
          </div>
        )}
        {(before.length > 0 || events.data?.length === 20) && (
          <div className="pager">
            <Button
              variant="outline"
              size="sm"
              disabled={!before.length}
              onClick={() => setBefore(before.slice(0, -1))}
            >
              Newer
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={events.data?.length !== 20}
              onClick={() => {
                const last = events.data?.at(-1);
                if (last) setBefore([...before, last.sequence]);
              }}
            >
              Older
            </Button>
          </div>
        )}
      </section>
    </>
  );
}

function TrustBench() {
  const report = useQuery({
    queryKey: ["benchmarks"],
    queryFn: () => api<Benchmark>("/benchmarks"),
  });
  const performed =
    report.data?.systems.filter((system) => system.status === "measured") ?? [];
  const columns = [
    ["decision_accuracy", "Accuracy"],
    ["macro_f1", "Macro F1"],
    ["unsafe_approval_rate", "Unsafe approvals"],
    ["contradiction_recall", "Conflict recall"],
    ["policy_violation_recall", "Policy recall"],
    ["review_rate", "Review rate"],
    ["citation_correctness", "Citation correctness"],
    ["ece", "Calibration error"],
  ] as const;
  return (
    <>
      <Heading
        title="VeriChain TrustBench"
        description="Held-out synthetic procurement cases and measured decision quality."
      />
      {report.isPending && <Loading />}
      {report.error && <Failure error={report.error} />}
      {report.data?.status === "not_run" && (
        <div className="panel">
          <Empty
            icon={Activity}
            title="No benchmark results available"
            description="Run the TrustBench evaluator to populate this workspace."
          />
        </div>
      )}
      {report.data?.status === "complete" && (
        <>
          {performed.length > 0 && (
            <section className="panel">
              <div className="panel-head">
                <span>
                  <Activity size={18} /> Held-out decision quality
                </span>
                <span className="muted small">Split · {report.data.split}</span>
              </div>
              <div className="chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={performed}>
                    <CartesianGrid stroke="#2b3240" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: "#bac0d0", fontSize: 11 }}
                    />
                    <YAxis
                      domain={[0, 1]}
                      tickFormatter={(value) => percent(Number(value))}
                      tick={{ fill: "#bac0d0" }}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "#1a2130",
                        borderColor: "#3a4252",
                      }}
                      labelStyle={{ color: "#eef1fb" }}
                      formatter={(value) => percent(Number(value))}
                    />
                    <Bar
                      dataKey="decision_accuracy"
                      name="Accuracy"
                      fill="#a69bfc"
                      maxBarSize={36}
                      radius={[4, 4, 0, 0]}
                    />
                    <Bar
                      dataKey="unsafe_approval_rate"
                      name="Unsafe approvals"
                      fill="#e7958a"
                      maxBarSize={36}
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}
          <section className="panel">
            <div className="panel-head">
              <span>System comparison</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>System</th>
                    <th>Cases</th>
                    {columns.map(([key, label]) => (
                      <th key={key}>{label}</th>
                    ))}
                    <th>p95</th>
                  </tr>
                </thead>
                <tbody>
                  {report.data.systems.map((system) => (
                    <tr key={system.id}>
                      <td>
                        {system.label}
                        {system.status !== "measured" && (
                          <span className="pill">Not run</span>
                        )}
                      </td>
                      <td>{system.cases ?? "—"}</td>
                      {columns.map(([key]) => (
                        <td key={key}>
                          {system[key] == null ? "—" : percent(system[key])}
                        </td>
                      ))}
                      <td>
                        {system.p95_ms == null
                          ? "—"
                          : `${system.p95_ms.toFixed(1)} ms`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="panel">
            <div className="panel-head">
              <span>Measurement scope</span>
            </div>
            <ul className="limits">
              {report.data.limitations?.map((limit) => (
                <li key={limit}>{limit}</li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  );
}

export function Views({ view }: { view: View }) {
  return (
    <Shell view={view}>
      {view === "overview" ? (
        <Overview />
      ) : view === "lab" ? (
        <Lab />
      ) : view === "review" ? (
        <>
          <Heading
            title="Review queue"
            description="Open an escalated case, inspect the evidence, and record its reviewed outcome."
          />
          <Cases review />
        </>
      ) : view === "ledger" ? (
        <AuditLedger />
      ) : (
        <TrustBench />
      )}
    </Shell>
  );
}
