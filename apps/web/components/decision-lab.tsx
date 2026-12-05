"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import {
  ArrowUpRight,
  CircleAlert,
  FileText,
  GitBranch,
  LoaderCircle,
  Play,
  ScanSearch,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";
import { motion } from "motion/react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import {
  api,
  filterGraph,
  post,
  type Decision,
  type Finding,
  type Graph,
  type GraphNode,
  type Outcome,
  type Scenario,
  type Verdict,
} from "@/lib/api";
import { money, parseCents, percent } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, Empty, Failure, Heading, Loading } from "@/components/shared";

const filters = [
  "all",
  "supporting",
  "contradicting",
  "missing",
  "outdated",
  "flagged",
];
const symbols: Record<string, string> = {
  claim: "CLAIM",
  source: "SOURCE",
  policy: "POLICY",
  decision: "VERDICT",
  contradiction: "CONFLICT",
  gap: "EVIDENCE GAP",
};

function GraphView({
  decision,
  selected,
  select,
}: {
  decision: Decision;
  selected: string | null;
  select: (id: string) => void;
}) {
  const [filter, setFilter] = useState("all");
  const [showIndex, setShowIndex] = useState(false);
  const graph = filterGraph(decision.graph, filter);
  const counters: Record<string, number> = {};
  const positions: Record<string, number> = {
    source: 0,
    claim: 285,
    policy: 285,
    contradiction: 285,
    decision: 570,
    gap: 285,
  };
  const nodes: Node[] = graph.nodes.map((n) => {
    const column = String(positions[n.kind] ?? 0);
    const index = counters[column] ?? 0;
    counters[column] = index + 1;
    return {
      id: n.id,
      position: { x: Number(column), y: index * 82 },
      draggable: false,
      data: {
        label: (
          <span className="graph-node-label">
            <small>{symbols[n.kind] ?? n.kind}</small>
            <strong>{n.label}</strong>
          </span>
        ),
      },
      className: `evidence-node tone-${n.status ?? n.kind} ${n.id === selected ? "inspected" : ""}`,
      ariaLabel: `${symbols[n.kind] ?? n.kind}: ${n.label}`,
    };
  });
  const edges: Edge[] = graph.edges.map((edge, index) => ({
    ...edge,
    label: undefined,
    id: `edge-${index}`,
    markerEnd: { type: MarkerType.ArrowClosed, color: "#656c82" },
    style: {
      stroke: edge.label === "contradicting" ? "#e28c86" : "#656c82",
      strokeWidth: 1.5,
    },
  }));
  return (
    <section
      id="decision-evidence-graph"
      className="panel graph-panel"
      aria-label="Evidence graph"
    >
      <div className="panel-head">
        <span>
          <GitBranch size={18} /> Evidence graph
        </span>
        <span className="muted small">{graph.nodes.length} nodes</span>
      </div>
      <div className="filters" aria-label="Evidence filters">
        {filters.map((value) => (
          <button
            key={value}
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
          >
            {value === "all" ? "All evidence" : value}
          </button>
        ))}
      </div>
      <div className="graph-canvas">
        <ReactFlow
          key={`${decision.id}-${filter}`}
          nodes={nodes}
          edges={edges}
          fitView
          fitViewOptions={{ padding: 0.16, maxZoom: 1 }}
          minZoom={0.12}
          maxZoom={2}
          nodesConnectable={false}
          elementsSelectable
          panOnScroll
          zoomOnDoubleClick={false}
          onNodeClick={(_, node) => select(node.id)}
          onSelectionChange={({ nodes }) => {
            if (nodes[0]) select(nodes[0].id);
          }}
        >
          <Background gap={20} size={1.25} color="#303747" />
          <Controls showInteractive={false} position="bottom-left" />
        </ReactFlow>
      </div>
      <div className="graph-foot">
        <button
          className="compact-link"
          aria-expanded={showIndex}
          onClick={() => setShowIndex(!showIndex)}
        >
          {showIndex ? "Hide node index" : "Browse nodes"}
        </button>
        <span className="small muted">Select a node to inspect it</span>
      </div>
      {showIndex && (
        <ul className="node-index">
          {graph.nodes.map((n) => (
            <li key={n.id}>
              <button
                className="compact-link"
                aria-pressed={selected === n.id}
                onClick={() => select(n.id)}
              >
                {n.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function OutcomeForm({ decision }: { decision: Decision }) {
  const client = useQueryClient();
  const feedback = useMutation({
    mutationFn: (data: object) =>
      post<Outcome>(`/decisions/${decision.id}/outcome`, data),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["decision", decision.id] });
      void client.invalidateQueries({ queryKey: ["metrics"] });
      void client.invalidateQueries({ queryKey: ["ledger"] });
      void client.invalidateQueries({ queryKey: ["decisions"] });
    },
  });
  const saved = decision.outcome ?? feedback.data;
  if (saved)
    return (
      <div className="callout">
        <ShieldCheck size={17} />
        <div>
          <strong>Outcome recorded</strong>
          <p>
            {saved.observed_decision} · {saved.reviewer} · ledger #
            {saved.ledger_sequence}
          </p>
        </div>
      </div>
    );
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    feedback.mutate({
      observed_decision: fields.get("observed_decision"),
      reviewer: fields.get("reviewer"),
      verification_reference: fields.get("verification_reference"),
      verified: fields.get("verified") === "on",
    });
  }
  return (
    <details className="outcome">
      <summary>Record reviewed outcome</summary>
      <form className="stack" onSubmit={submit}>
        <label>
          Observed disposition
          <select
            name="observed_decision"
            defaultValue={decision.receipt.decision}
          >
            {(["APPROVE", "REVIEW", "BLOCK"] as Verdict[]).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Reviewer
          <input name="reviewer" required maxLength={150} />
        </label>
        <label>
          Verification reference
          <input
            name="verification_reference"
            required
            maxLength={300}
            placeholder="Review or reconciliation record"
          />
        </label>
        <label className="checkbox">
          <input type="checkbox" name="verified" required /> I verified this{" "}
          {decision.synthetic ? "synthetic " : ""}outcome.
        </label>
        {feedback.error && <Failure error={feedback.error} />}
        <Button size="sm" type="submit" disabled={feedback.isPending}>
          {feedback.isPending ? "Recording…" : "Record outcome"}
        </Button>
      </form>
    </details>
  );
}

function FindingList({
  findings,
  graph,
  select,
}: {
  findings: Finding[];
  graph: Graph;
  select: (id: string) => void;
}) {
  const sources = new Map(graph.nodes.map((node) => [node.id, node.source]));
  return (
    <ul className="findings">
      {findings.map((finding, index) => (
        <li key={index}>
          <b>{finding.code.replaceAll("_", " ").toLowerCase()}</b>
          <p>{finding.message}</p>
          <div className="wrap">
            {[...new Set(finding.evidence_ids)].map((id) => {
              const source = sources.get(id);
              if (!source) return null;
              return (
                <button
                  key={id}
                  className="compact-link min-w-0 max-w-full"
                  aria-label={`Inspect ${source.filename} evidence`}
                  onClick={() => {
                    select(id);
                    document
                      .getElementById("decision-source-evidence")
                      ?.focus();
                  }}
                >
                  <span className="truncate">{source.filename}</span>
                  <ArrowUpRight className="shrink-0" size={12} />
                </button>
              );
            })}
          </div>
        </li>
      ))}
    </ul>
  );
}

function Attribution({
  decision,
  select,
}: {
  decision: Decision;
  select: (id: string) => void;
}) {
  const attribution = decision.outcome_attribution;
  const reviewed = decision.outcome?.observed_decision;
  return (
    <section
      className="inspector-section"
      aria-labelledby="decision-attribution"
      aria-live="polite"
    >
      <h3 id="decision-attribution">Error attribution</h3>
      {attribution ? (
        <>
          <p>
            The sealed receipt says{" "}
            <strong>{attribution.recorded_decision}</strong>. The reviewer
            reported <strong>{attribution.reviewed_decision}</strong>.
          </p>
          {attribution.determining_findings.length ? (
            <>
              <p>Findings that determined the sealed verdict</p>
              <FindingList
                findings={attribution.determining_findings}
                graph={decision.graph}
                select={select}
              />
            </>
          ) : (
            <p>All mandatory checks passed at decision time.</p>
          )}
          <p>
            The cause of the disagreement remains undetermined. Review reference{" "}
            {decision.outcome?.verification_reference}.
          </p>
        </>
      ) : (
        <p>
          {reviewed === decision.receipt.decision
            ? "The reviewed outcome matches the sealed receipt."
            : reviewed
              ? "The receipt and reviewed outcome disagree. Attribution details are unavailable."
              : "Record a reviewed outcome to compare it with the sealed receipt."}
        </p>
      )}
    </section>
  );
}

function Inspector({
  decision,
  node,
  select,
}: {
  decision: Decision;
  node?: GraphNode;
  select: (id: string) => void;
}) {
  return (
    <aside className="panel inspector" aria-label="Decision inspector">
      <div className="panel-head">
        <span>
          <ScanSearch size={18} /> Audit inspector
        </span>
      </div>
      <div className="inspector-body">
        <div className="verdict-line">
          <Badge verdict={decision.receipt.decision} />
          {decision.synthetic && <span className="pill">Synthetic</span>}
        </div>
        {decision.evidence_conflict?.state === "CONFLICTING" && (
          <div className="callout">
            <GitBranch size={16} />
            <div>
              <strong>Conflicting evidence</strong>
              <p>
                {decision.receipt.decision === "REVIEW"
                  ? "Routed to review."
                  : "The receipt records the policy disposition."}
              </p>
              <a className="compact-link" href="#decision-evidence-graph">
                Inspect conflicting sources
              </a>
            </div>
          </div>
        )}
        <Attribution decision={decision} select={select} />
        <div className="confidence">
          <div>
            <span>Evidence reliability</span>
            <strong>{percent(decision.reliability.score)}</strong>
          </div>
          <progress
            aria-label="Evidence reliability"
            value={decision.reliability.score}
            max={1}
          />
          <p>
            {decision.reliability.meaning}.{" "}
            {decision.reliability.feedback_samples} prior observations in this
            cohort.
          </p>
        </div>
        {decision.reliability.penalties.length > 0 && (
          <ul className="penalties">
            {decision.reliability.penalties.map(({ reason, weight }) => (
              <li key={reason}>
                {reason}
                <span>−{percent(weight)}</span>
              </li>
            ))}
          </ul>
        )}
        <section className="inspector-section">
          <h3>Policy findings</h3>
          {decision.receipt.findings.length ? (
            <FindingList
              findings={decision.receipt.findings}
              graph={decision.graph}
              select={select}
            />
          ) : (
            <p className="muted">All mandatory policy checks passed.</p>
          )}
        </section>
        <section
          id="decision-source-evidence"
          className="inspector-section source-panel"
          aria-labelledby="decision-source-heading"
          aria-live="polite"
          tabIndex={-1}
        >
          <h3 id="decision-source-heading">Source evidence</h3>
          {node?.source ? (
            <>
              <div className="source-title">
                <FileText size={16} />
                <strong>{node.source.filename}</strong>
              </div>
              <p className="muted small">
                {node.source.locator} · {node.evidence?.issued_on ?? "Undated"}
              </p>
              <pre tabIndex={0}>{node.source.excerpt}</pre>
              <code title={node.source.document_sha256}>
                {node.source.document_sha256.slice(0, 20)}…
              </code>
            </>
          ) : (
            <p className="muted">
              {node
                ? node.label
                : "Select a source node to see its exact excerpt."}
            </p>
          )}
          <a className="compact-link" href="#decision-evidence-graph">
            Open evidence graph <GitBranch size={12} />
          </a>
        </section>
        {decision.attribution.length > 0 && (
          <section className="inspector-section">
            <h3>Finding categories</h3>
            <div className="wrap">
              {decision.attribution.map((cause) => (
                <span className="pill" key={cause}>
                  {cause}
                </span>
              ))}
            </div>
          </section>
        )}
        <section className="inspector-section receipt">
          <h3>Decision receipt</h3>
          <p>
            <span>Policy</span>
            <code>{decision.receipt.policy_version}</code>
          </p>
          <p>
            <span>Ledger event</span>
            <code>#{decision.receipt.ledger_sequence}</code>
          </p>
          <p>
            <span>SHA-256</span>
            <code title={decision.receipt.ledger_hash}>
              {decision.receipt.ledger_hash.slice(0, 14)}…
            </code>
          </p>
          <Button variant="outline" size="sm" asChild>
            <a
              download={`receipt-${decision.reference}.json`}
              href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(decision.receipt, null, 2))}`}
            >
              Download receipt
            </a>
          </Button>
        </section>
        <OutcomeForm decision={decision} />
      </div>
    </aside>
  );
}

export function Lab() {
  const router = useRouter();
  const params = useSearchParams();
  const id = params.get("id");
  const client = useQueryClient();
  const [scenario, setScenario] = useState("clean");
  const [tab, setTab] = useState<"demo" | "upload">("demo");
  const [sourceId, select] = useState<string | null>(null);
  const [action, setAction] = useState<string | null>(null);
  const scenarios = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => api<Scenario[]>("/scenarios"),
  });
  const current = useQuery({
    queryKey: ["decision", id],
    queryFn: () => api<Decision>(`/decisions/${id}`),
    enabled: !!id,
  });
  const run = useMutation({
    mutationFn: async (form: FormData | null) => {
      if (!form) {
        setAction("Running synthetic evidence checks…");
        return post<Decision>(
          `/scenarios/${scenario}/run`,
          undefined,
          crypto.randomUUID(),
        );
      }
      const amount = parseCents(String(form.get("amount")));
      const files = form
        .getAll("files")
        .filter(
          (field): field is File => field instanceof File && field.size > 0,
        );
      if (
        files.length > 16 ||
        files.some((file) => file.size > 2 * 1024 * 1024)
      )
        throw new Error("Upload up to 16 files, 2 MiB each.");
      const ids: string[] = [];
      for (const file of files) {
        setAction(`Extracting ${file.name}…`);
        const body = new FormData();
        body.append("file", file);
        const result = await api<{ id: string }>("/documents", {
          method: "POST",
          body,
        });
        ids.push(result.id);
      }
      setAction("Verifying evidence and evaluating policy…");
      return post<Decision>(
        "/decisions",
        {
          request_reference: form.get("reference"),
          vendor: form.get("vendor"),
          amount_minor: amount,
          document_ids: ids,
        },
        crypto.randomUUID(),
      );
    },
    onSettled: () => setAction(null),
    onSuccess: (decision) => {
      select(null);
      client.setQueryData(["decision", decision.id], decision);
      void client.invalidateQueries({ queryKey: ["decisions"] });
      void client.invalidateQueries({ queryKey: ["metrics"] });
      void client.invalidateQueries({ queryKey: ["ledger"] });
      router.replace(`/lab?id=${decision.id}`);
    },
  });
  const decision = current.data ?? run.data;
  return (
    <>
      <Heading
        title="Decision Lab"
        description="Evaluate a purchase and inspect the evidence behind its verdict."
      />
      <div className="lab-grid">
        <div className="lab-left">
          <section className="panel">
            <div className="panel-head">
              <span>Case details</span>
            </div>
            <div className="case-body stack">
              <div className="segmented">
                <button
                  aria-pressed={tab === "demo"}
                  onClick={() => setTab("demo")}
                >
                  Synthetic
                </button>
                <button
                  aria-pressed={tab === "upload"}
                  onClick={() => setTab("upload")}
                >
                  Upload
                </button>
              </div>
              {tab === "demo" ? (
                <>
                  {scenarios.isPending && <Loading />}
                  {scenarios.error && <Failure error={scenarios.error} />}
                  <label>
                    Scenario
                    <select
                      value={scenario}
                      onChange={(event) => setScenario(event.target.value)}
                    >
                      {scenarios.data?.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.title}
                        </option>
                      ))}
                    </select>
                  </label>
                  <p className="muted small">
                    {
                      scenarios.data?.find((item) => item.id === scenario)
                        ?.description
                    }
                  </p>
                  <Button
                    onClick={() => run.mutate(null)}
                    disabled={run.isPending || !scenarios.data}
                  >
                    <Play size={15} /> Run scenario
                  </Button>
                </>
              ) : (
                <form
                  className="stack"
                  onSubmit={(event) => {
                    event.preventDefault();
                    run.mutate(new FormData(event.currentTarget));
                  }}
                >
                  <label>
                    Purchase reference
                    <input
                      name="reference"
                      required
                      maxLength={100}
                      placeholder="PO-1048"
                    />
                  </label>
                  <label>
                    Supplier
                    <input
                      name="vendor"
                      required
                      maxLength={150}
                      placeholder="Atlas Supply"
                    />
                  </label>
                  <label>
                    Amount (USD)
                    <input
                      name="amount"
                      required
                      inputMode="decimal"
                      placeholder="12450.00"
                    />
                  </label>
                  <label className="file-field">
                    <UploadCloud size={17} /> Supporting documents
                    <input
                      name="files"
                      type="file"
                      multiple
                      accept=".pdf,.json,.csv,.txt,.text"
                    />
                  </label>
                  <span className="small muted">
                    PDF, JSON, CSV, or TXT · up to 2 MiB each
                  </span>
                  <Button type="submit" disabled={run.isPending}>
                    <Play size={15} /> Evaluate purchase
                  </Button>
                </form>
              )}
              {action && (
                <p className="callout" role="status">
                  <LoaderCircle className="spin" size={16} />
                  {action}
                </p>
              )}
              {run.error && <Failure error={run.error} />}
            </div>
          </section>
          {decision && (
            <section className="panel">
              <div className="panel-head">
                <span>{decision.reference}</span>
              </div>
              <div className="case-body mini-details">
                <p>
                  <span>Supplier</span>
                  <strong>{decision.vendor}</strong>
                </p>
                <p>
                  <span>Amount</span>
                  <strong>
                    {money(decision.amount_minor, decision.currency)}
                  </strong>
                </p>
                <p>
                  <span>Evaluated as of</span>
                  <strong>{decision.as_of}</strong>
                </p>
                <p>
                  <span>Verifier</span>
                  <strong>{decision.mode}</strong>
                </p>
              </div>
            </section>
          )}
        </div>
        <div className="lab-center">
          {current.error && <Failure error={current.error} />}
          {decision ? (
            <>
              <GraphView
                key={decision.id}
                decision={decision}
                selected={sourceId}
                select={select}
              />
              <section className="panel">
                <div className="panel-head">
                  <span>Execution timeline</span>
                  <span className="muted small">
                    {decision.trace
                      .reduce((total, entry) => total + entry.duration_ms, 0)
                      .toFixed(1)}{" "}
                    ms recorded
                  </span>
                </div>
                <ol className="trace">
                  {decision.trace.map((step, i) => (
                    <motion.li
                      key={decision.id + step.stage}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.08 }}
                    >
                      <span className="trace-dot" />
                      <div>
                        <strong>{step.stage}</strong>
                        <p>{step.summary}</p>
                      </div>
                      <code>{step.duration_ms.toFixed(1)} ms</code>
                    </motion.li>
                  ))}
                </ol>
              </section>
            </>
          ) : (
            <div className="panel lab-empty">
              <Empty
                icon={GitBranch}
                title={
                  current.isFetching
                    ? "Loading decision"
                    : "Evidence graph is ready"
                }
                description="Select a synthetic scenario or submit your own purchase documents."
              />
            </div>
          )}
        </div>
        {decision ? (
          <Inspector
            key={decision.id}
            decision={decision}
            node={decision.graph.nodes.find((node) => node.id === sourceId)}
            select={select}
          />
        ) : (
          <div className="panel inspector-empty">
            <Empty
              icon={CircleAlert}
              title="Audit inspector"
              description="The verdict, policy findings, and selected document excerpt appear here."
            />
          </div>
        )}
      </div>
    </>
  );
}
