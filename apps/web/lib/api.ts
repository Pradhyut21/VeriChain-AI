export type Verdict = "APPROVE" | "REVIEW" | "BLOCK";
export type Source = {
  document_id: string;
  filename: string;
  locator: string;
  excerpt: string;
  document_sha256: string;
  ingested_at: string;
};
export type GraphNode = {
  id: string;
  kind: string;
  label: string;
  status?: string;
  source?: Source;
  evidence?: {
    issued_on: string | null;
    amount_minor: number | null;
    vendor: string | null;
    kind: string;
  };
};
export type Graph = {
  nodes: GraphNode[];
  edges: { source: string; target: string; label: string }[];
};
export type Finding = {
  code: string;
  message: string;
  disposition: Verdict;
  evidence_ids: string[];
};
export type Outcome = {
  observed_decision: Verdict;
  reviewer: string;
  verification_reference: string;
  ledger_sequence: number;
};
export type OutcomeAttribution = {
  recorded_decision: Verdict;
  reviewed_decision: Verdict;
  determining_findings: Finding[];
  disagreement_cause: "undetermined";
};
export type DecisionSummary = {
  id: string;
  reference: string;
  vendor: string;
  created_at: string;
  synthetic: boolean;
  amount_minor: number;
  currency: string;
  receipt: {
    id: string;
    decision: Verdict;
    policy_version: string;
    policy_hash: string;
    ledger_sequence: number;
    ledger_hash: string;
    findings: Finding[];
  };
  reliability: {
    score: number;
    raw: number;
    feedback_samples: number;
    meaning: string;
    penalties: { reason: string; weight: number }[];
  };
  outcome: Outcome | null;
};
export type Decision = DecisionSummary & {
  mode: string;
  as_of: string;
  graph: Graph;
  trace: { stage: string; duration_ms: number; summary: string }[];
  attribution: string[];
  outcome_attribution?: OutcomeAttribution | null;
  evidence_conflict?: {
    state: "CONFLICTING" | "NO_CONFLICT_RECORDED";
    finding_codes: string[];
    evidence_ids: string[];
  };
  tokens: { input: number | null; output: number | null };
  contradictions: {
    attribute: string;
    left: string;
    right: string;
    left_value: unknown;
    right_value: unknown;
  }[];
};
export type Metrics = {
  decisions: number;
  counts: Record<Verdict, number>;
  feedback: Record<
    "synthetic" | "reported",
    { outcomes: number; correct: number }
  >;
};
export type Scenario = {
  id: string;
  title: string;
  description: string;
  synthetic: boolean;
};
export type Event = {
  sequence: number;
  kind: string;
  reference: string;
  timestamp: string;
  hash: string;
  previous_hash: string;
  payload: object;
};
export type Ledger = {
  valid: boolean;
  head: { sequence: number; hash: string };
  checkpoint: { sequence: number; hash: string } | null;
  error: string | null;
};
export type BenchSystem = {
  id: string;
  label: string;
  status: string;
  cases?: number;
  decision_accuracy?: number;
  macro_f1?: number;
  unsafe_approval_rate?: number;
  review_rate?: number;
  contradiction_precision?: number;
  contradiction_recall?: number;
  policy_violation_recall?: number;
  citation_correctness?: number | null;
  ece?: number;
  brier?: number;
  p95_ms?: number;
  total_tokens?: number | null;
  estimated_cost_usd?: number | null;
};
export type Benchmark = {
  status: string;
  split?: string;
  systems: BenchSystem[];
  limitations?: string[];
  safety_regression?: {
    unsafe_approvals: number;
    non_approval_cases: number;
    tamper_detected: boolean;
  } | null;
  real_evidence?: {
    dataset: string;
    dataset_url: string;
    scored_rows: number;
    dataset_rows: number;
    same_model: string;
    systems: {
      id: string;
      label: string;
      cases: number;
      correct: number;
      macro_f1: number;
      false_supports: number;
      non_supported_cases: number;
      resolved_cases: number;
      support_recall: number;
      true_supports?: number;
      supported_cases?: number;
      review_cases?: number;
      false_support_wilson_95?: [number, number] | null;
    }[];
    false_support_comparisons?: {
      baseline_id: string;
      exact_mcnemar_p: number;
    }[];
    challenge_panel: {
      scored: number;
      gate_mismatches: number;
      rows: {
        case_index: number;
        challenge: string;
        gold?: string;
        evidence_gate?: string;
      }[];
    };
    limitations: string[];
  } | null;
};

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const { headers, ...rest } = options;
  const response = await fetch("/api/v1" + path, {
    ...rest,
    headers: {
      ...(options.body && !(options.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...headers,
    },
    signal: options.signal ?? AbortSignal.timeout(25000),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`Service response unavailable (HTTP ${response.status}).`);
  }
  if (!response.ok)
    throw new Error(
      data.error?.message ?? `Request failed (HTTP ${response.status}).`,
    );
  return data as T;
}

export function post<T>(path: string, payload?: unknown, key?: string) {
  return api<T>(path, {
    method: "POST",
    body: payload === undefined ? undefined : JSON.stringify(payload),
    headers: key ? { "Idempotency-Key": key } : undefined,
  });
}

export function filterGraph(graph: Graph, filter: string) {
  if (filter === "all") return graph;
  const nodes = graph.nodes.filter(
    (node) => !node.status || node.status === filter,
  );
  const ids = new Set(nodes.map((node) => node.id));
  return {
    nodes,
    edges: graph.edges.filter(
      (edge) => ids.has(edge.source) && ids.has(edge.target),
    ),
  };
}
