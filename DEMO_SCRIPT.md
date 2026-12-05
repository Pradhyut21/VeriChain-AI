# Three-minute SpectoV demo

## Recording sequence

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:24 | VeriChain overview | “I'm K M Pradhyut. VeriChain AI addresses SNH-AI-05. When a quote and purchase order disagree, procurement teams need to see the conflict before approving spend. The system records the evidence, the rule applied, and the final decision.” |
| 0:24–0:48 | Decision Lab | “FastAPI extracts and checks source evidence. Rust applies the configured policy and seals the receipt. The lab has a keyless verifier so the same scenarios can run offline.” |
| 0:48–1:12 | Lab → Standard purchase | “A matching order, invoice, quotation and finance sign-off produce an approval. Here’s the policy version, the exact source excerpt and the receipt hash.” |
| 1:12–1:45 | Lab → Quotation mismatch | “The quoted amount conflicts with the purchase order. Open the quotation and order nodes to compare them. Rust issues REVIEW, the case enters the queue, and the trace shows where verification found the error.” |
| 1:45–2:03 | Lab → Budget breach, then Audit ledger | “A purchase above the configured cap is BLOCKED. Every decision is sealed. Verify the ledger from this screen. The acceptance test also altered one record in a disposable database and detected the mismatch.” |
| 2:03–2:24 | Decision inspector → Record reviewed outcome | “I can attest to the outcome and enter its verification reference. That adds a separate ledger event. Subsequent cases can use feedback from their own cohort when estimating confidence.” |
| 2:24–2:49 | TrustBench results | “On 252 held-out synthetic cases, VeriChain matched all expected dispositions, with zero approvals among 164 cases that should be reviewed or blocked. The comparator was an offline retrieval heuristic. The live provider systems are unmeasured.” |
| 2:49–3:00 | TrustBench measurement scope | “The measured run used keyword retrieval and zero provider tokens. Optional FAISS and hosted verification are available configurations. Results are specific to the synthetic cases and policy shown here.” |

## Official presentation order

1. **Basic information.** K M Pradhyut (public GitHub profile name), AI track, challenge ID SNH-AI-05, project title VeriChain AI. Verify the portal's participant name and any separately assigned submission identifier before uploading.
2. **Problem and context.** Procurement analysts and finance approvers need to reconcile contradictory source evidence and see why a decision passed or was escalated.
3. **Solution overview.** Browser → FastAPI extraction and verification → Rust procurement policy → SQLite receipt and hash chain. Project code, benchmark and local deployment configuration were implemented for this challenge.
4. **AI approach.** Normalize evidence, rank claim-relevant sources, reconcile structured claims, optionally validate quoted contradictions with Gemini or Groq, score evidence sufficiency and update reliability from feedback.
5. **Impact and demo.** Reviewers see exceptions before approval and can inspect the receipt later. Show clean, conflicting and blocked cases, then ledger verification and feedback.
6. **AI track checklist.** TrustBench has 1,000 generated cases and 252 measured test inputs. Model-free mode was measured. Provider adapters and optional local FAISS/SentenceTransformers reranking were outside the measured run. Training and fine-tuning were not performed. Clean, budget and conflicting smoke cases used zero model tokens. Machine-readable results record end-to-end latency, the environment and scope. Local evaluation used an 11th Gen Intel Core i5-1135G7 with 7.7 GiB usable RAM. No GPU was used.

[Official SpectoV format](https://snh.hiringspectov.com/submission/format/) · [Machine-readable results](benchmark/results/summary.json) · [Eight acceptance scenarios](benchmark/results/smoke.json)
