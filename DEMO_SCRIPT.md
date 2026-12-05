# Three-minute SpectoV demo

## Recording sequence

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:24 | VeriChain overview | “I'm K M Pradhyut. VeriChain AI addresses SNH-AI-05. When a quote and purchase order disagree, procurement teams need to see the conflict before approving spend. The system records the evidence, the rule applied, and the final decision.” |
| 0:24–0:48 | Decision Lab | “FastAPI extracts and checks source evidence. Rust applies the configured policy and seals the receipt. The lab has a keyless verifier so the same scenarios can run offline.” |
| 0:48–1:12 | Lab → Standard purchase | “A matching order, invoice, quotation and finance sign-off produce an approval. Here’s the policy version, the exact source excerpt and the receipt hash.” |
| 1:12–1:45 | Lab → Quotation mismatch | “The quoted amount conflicts with the purchase order. Open the quotation and order nodes to compare them. Rust issues REVIEW, the case enters the queue, and the trace shows where verification found the error.” |
| 1:45–2:03 | Lab → Budget breach, then Audit ledger | “A purchase above the configured cap is BLOCKED. Every decision is sealed. Verify the ledger from this screen. The acceptance test also altered one record in a disposable database and detected the mismatch.” |
| 2:03–2:24 | Decision inspector → Record reviewed outcome → Error attribution | “I’ll record BLOCK for this synthetic REVIEW case. The inspector shows the disagreement and the evidence and rules behind the original verdict. An attested outcome adds a ledger event and informs future reliability scores. The reason for the disagreement still needs investigation.” |
| 2:24–2:49 | TrustBench safety checks | “The local procurement suite made zero unsafe approvals across 164 author-generated cases. A separate tamper test detected an altered ledger record. These are regression checks scoped to the tested cases.” |
| 2:49–3:00 | TrustBench real evidence | “On real AVeriTeC evidence, the gate made two incorrect support calls versus four for the same-model baseline. It also abstained more often and missed most supported claims.” |

## Official presentation order

1. **Basic information.** K M Pradhyut (public GitHub profile name), AI track, challenge ID SNH-AI-05, project title VeriChain AI. Verify the portal's participant name and any separately assigned submission identifier before uploading.
2. **Problem and context.** Procurement analysts and finance approvers need to reconcile contradictory source evidence and see why a decision passed or was escalated.
3. **Solution overview.** Browser → FastAPI extraction and verification → Rust procurement policy → SQLite receipt and hash chain. Project code, benchmark and local deployment configuration were implemented for this challenge.
4. **AI approach.** Normalize evidence, rank claim-relevant sources, reconcile structured claims, optionally validate quoted contradictions with Gemini or Groq, score evidence sufficiency and update reliability from feedback.
5. **Impact and demo.** Reviewers see exceptions before approval and can inspect the receipt later. Show clean, conflicting and blocked cases, then ledger verification and feedback.
6. **AI track checklist.** The procurement regression used the keyless rule pipeline. Clean, budget and conflicting cases used zero model tokens. The independent real-claims diagnostic used an externally trained DeBERTa NLI model on 310 eligible AVeriTeC rows. We performed no custom training or fine-tuning. Its CPU batch-path time is reported separately from procurement upload-to-receipt time. Local evaluation used an 11th Gen Intel Core i5-1135G7 with 7.7 GiB usable RAM. No GPU was used.

[Official SpectoV format](https://snh.hiringspectov.com/submission/format/) · [Independent real-evidence results](benchmark/results/REAL_EVIDENCE.md) · [Eight acceptance scenarios](benchmark/results/smoke.json)
