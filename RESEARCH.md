# Research and implementation choices

## Challenge and competition rules

SpectoV expects a decision engine, evidence graph, confidence mechanism, audit trail, post-decision feedback and error attribution. It permits external libraries, models and AI assistance with disclosure. Its strongest scored criterion is technical implementation at 25%, followed by originality and impact at 20% each. VeriChain uses a narrow procurement policy so judges can see all six AI-05 outputs and rerun the core checks. [AI track](https://snh.hiringspectov.com/tracks/ai/) · [Official rules](https://snh.hiringspectov.com/rules/)

## Existing public repositories

| Repository and observed source | Reusable technique | Implementation limit |
| --- | --- | --- |
| [Pradhyut21/rag-implementation](https://github.com/Pradhyut21/rag-implementation/tree/1f89b3f264ffc0d551a88722abf8c20edc99e568) · `agentic_rag_fastapi/rag/ingestion.py`, `rag/embeddings.py`, `rag/retrieval.py`, `rag/vector_store.py` | Separate document extraction, vector scoring and retrieval. FastAPI, pypdf, SentenceTransformers, FAISS, Groq and SQLite fit the same service boundary | General RAG retrieves context for answering. Procurement needs exact whole-record fields and mandatory checks across every submitted commercial record |
| Same repo · `agentic_rag_fastapi/observability/tracing/instrumentation.py`, `observability/storage/db.py`, `frontend/src/components/RetrievalInspector.jsx`, `agentic_rag_fastapi/evaluate_agentic_rag.py` | Capture observable timing and retrieved context, put document inspection beside the answer, persist traces, and score repeatable fixtures | The interaction is for agentic Q&A. VeriChain needs one bounded verification pass, deterministic policy and outcome-based calibration. Prior reasoning-viewer concepts are outside the new trace contract |
| [Pradhyut21/socmint](https://github.com/Pradhyut21/socmint/tree/b3b81a67462fecad15fa54c110bcbc7b5495de5b) · `app/AppShellClient.tsx`, `components/NetworkGraph.tsx`, `lib/normalization/evidenceNormalizer.ts`, `lib/scoring/confidenceScorer.ts`, `lib/evidence/evidenceCaptureService.ts`, `app/api/evidence/route.ts` | Reusable concepts include a Next.js workspace shell, structured provenance, factor-based confidence and exact evidence inspection. It uses Next.js, Supabase, TanStack Query, Radix and Tailwind | The evidence capture helper hashes snapshots in browser storage. An audit ledger needs server transactions and full ordered integrity verification. The tracked tree had no license file, so no code was taken |

The RAG repository has an [MIT license](https://github.com/Pradhyut21/rag-implementation/blob/1f89b3f264ffc0d551a88722abf8c20edc99e568/LICENSE), which requires preserving its copyright and license notices if incorporated. VeriChain reimplements the selected ideas. Existing repositories were inspected from temporary local clones and excluded from the deliverable.

## Published hackathon awards

The award names come from the Devpost badges under “Submitted to” and GitLab’s organizer announcement. The project writeups describe the implementations and report their own evaluation figures.

| Project and award | Architecture, evaluation and demo | Design adopted in VeriChain |
| --- | --- | --- |
| **TRACE X**, First Place at TLN Hackathon 2026 | FastAPI, Next.js, SQLite, explainable scoring, corroborating sources and hash-linked custody. The demo follows a synthetic case from fragmented records through linkage, a competing explanation, and verification. The authors report controlled synthetic evaluations and openly identify gaps in independent anchoring and live provider benchmarking | Put exact supporting evidence beside verdicts. Expose ledger verification and limits in the demo. [Project and award badge](https://devpost.com/software/trace-x-evidence-grounded-ai-for-cybercrime-investigation) · [Event gallery](https://tln-cybersecurity-challenge.devpost.com/project-gallery) |
| **Mangekyo**, one of five recipients of the Hyphenate finance award at Cal Hacks 13.0 | Financial agents with independent visual auditing. A Git-like execution history captures page, document and database observations. An escalated discrepancy opens the specific source snapshot for human correction. The writeup demonstrates reconciliation and escalation with screenshots and video | Take a reviewer from one concrete contradiction to its two source records and preserve the original decision when an outcome is added. [Project and award badge](https://devpost.com/software/mangekyo) · [Event prize list](https://cal-hacks-13-0.devpost.com/#prizes) |
| **APilot**, recipient of the Track 2 AI Grants India Credits award at Syndicate by Maximor | Three-way invoice matching followed by deterministic disposition, FastAPI and a Next.js control desk. It reports 80 of 120 controlled invoices auto-posted, with per-type evaluation from a read-only audit log. Its demo ties a failed rule and exact values to a review action | Use named policy findings, an actual review queue and reproducible held-out labels. [Project and award badge](https://devpost.com/software/apilot-omxl0v) · [Event prize list](https://syndicate-by-maximor.devpost.com/#prizes) |
| **LORE**, Grand Prize at the GitLab AI Hackathon | The organizer describes eight specialized agents, a router, checks against graph cycles and a visual dashboard | Use a bounded workflow and show its evidence graph. [Organizer announcement](https://gitlab.devpost.com/updates/41783-meet-the-winners) · [Project and demo](https://devpost.com/software/lore-living-organizational-record-engine) |
| **A Priori**, one of three recipients of the Intuit prize at AI Hackathon 2026 by LA Hacks | Fact extraction with confidence and unknown states, independent Z3 rule evaluation, a manager review dashboard, and a mock card authorization tied to a proof hash. The authors report provider spend for their test period without publishing a matched held-out evaluation in the entry | Send typed facts to an independently enforced policy boundary and leave genuinely missing inputs visible. [Project and award badge](https://devpost.com/software/a-priori) · [Event prize list](https://la-ai-hackathon-2026.devpost.com/#prizes) |

The comparison draws on public project descriptions, screenshots and demo videos.

## Implementation references

| Reference | What the implementation does | What VeriChain uses |
| --- | --- | --- |
| [PolicyBound](https://github.com/ikilic-tech/policybound/tree/9dcded90a102779edd78fe0b84328161e1abb9e2) | `src/policybound/policy.py`, `gate.py`, `ledger.py`, `crypto.py` and `receipt.py` implement a mediated policy gate, signed decisions and a pluggable hash-chain store. MIT | Service-owned receipt generation and explicit tamper verification. VeriChain uses an operator-anchored checkpoint with a separate Rust implementation |
| [PolicyAIEngine](https://github.com/taomar/policyAIengine/tree/db882ef31b9cb6e6327f13e7e1750ebcfe2563d5) | `apps/consume-demo/src/components/DecisionReceipt.tsx`, `VerifyReceipt.tsx`, and the policy attestation and test migrations show receipt inspection, cited policy and policy test surfaces. No tracked license file was observed in this revision | A user can jump from a machine-readable policy result to evidence. No copied source or migration code |
| [Open Policy Agent](https://github.com/open-policy-agent/opa) | Apache-2.0 policy engine separating policy decision from enforcement, with Rego, structured inputs and explicit policy management | Isolation of policy and evidence, version identifiers and findings. The project uses a deliberately small Rust declarative schema, without the OPA runtime |
| [Axum](https://github.com/tokio-rs/axum) | MIT. Typed extractors, shared state, Tower-compatible routing and testable HTTP routes | Library dependency for core endpoints, typed JSON validation and HTTP route tests |
| [xyflow](https://github.com/xyflow/xyflow) | MIT React Flow. Typed graph nodes, handles, controllable viewport and selection | Library dependency for the evidence graph, with a keyboard-accessible separate node index |

## Evaluation implications

Winner writeups suggest showing one end-to-end failure and reviewer decision rather than listing every system feature. The TrustBench results measure this original synthetic fixture distribution. The prototype does not support a claim about the winners' systems or production procurement accuracy.
