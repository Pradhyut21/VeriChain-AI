# Three-minute SpectoV demo

[Public demo video](https://github.com/Pradhyut21/VeriChain-AI/releases/tag/spectov-2026)

## Recording sequence

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:28 | Audit ledger → Verify ledger | “VeriChain AI records a receipt for each purchase verdict. Here the verifier checks sequence, hashes and receipt integrity. In the acceptance suite, altering an audit record made verification fail.” |
| 0:28–0:47 | TrustBench safety checks | “We recorded zero unsafe approvals across 164 author-generated cases that should have been reviewed or blocked. Those cases test our configured procurement rules.” |
| 0:47–1:25 | Lab → Quotation mismatch | “FastAPI extracts both amounts and keeps the source excerpts. Rust applies the policy and routes the conflicting purchase to review. Check the conflict state, then open the evidence graph to read the quotation and purchase order.” |
| 1:25–2:19 | Decision inspector → Record reviewed outcome → Error attribution | “I’ll record BLOCK for this synthetic REVIEW case. The inspector links the original decision to the rules and documents that drove it. The reason for the disagreement is undetermined. The outcome becomes a new ledger event and enters the calibration cohort for future cases.” |
| 2:19–3:00 | TrustBench → AVeriTeC | “In the Quotation mismatch demo, Rust routes a structured amount conflict to review, while the separate AVeriTeC text verification gate identified zero of 26 mixed-evidence claims. It reviewed 299 of 310 eligible claims and correctly supported 9 of 78. The incorrect-support difference was inconclusive. A majority-class baseline wins on four-way accuracy.” |

## Official presentation order

1. **Basic information.** K M Pradhyut (public GitHub profile name), AI track, challenge ID SNH-AI-05, project title VeriChain AI. Verify the portal's participant name and any separately assigned submission identifier before uploading.
2. **Problem and context.** Procurement analysts and finance approvers need to reconcile contradictory source evidence and see why a decision passed or was escalated.
3. **Solution overview.** Browser → FastAPI extraction and verification → Rust procurement policy → SQLite receipt and hash chain. Project code, benchmark and local deployment configuration were implemented for this challenge.
4. **AI approach.** Normalize evidence, rank claim-relevant sources, reconcile structured claims, optionally validate quoted contradictions with Gemini or Groq, score evidence sufficiency and update reliability from feedback.
5. **Impact and demo.** Reviewers see exceptions before approval and can inspect the receipt later. Show clean, conflicting and blocked cases, then ledger verification and feedback.
6. **AI track checklist.** The procurement regression used the keyless rule pipeline. Clean, budget and conflicting cases used zero model tokens. The independent real-claims diagnostic used an externally trained DeBERTa NLI model on 310 eligible AVeriTeC rows. We performed no custom training or fine-tuning. Its CPU batch-path time is reported separately from procurement upload-to-receipt time. Local evaluation used an 11th Gen Intel Core i5-1135G7 with 7.7 GiB usable RAM. No GPU was used.

[Official SpectoV format](https://snh.hiringspectov.com/submission/format/) · [Independent real-evidence results](benchmark/results/REAL_EVIDENCE.md) · [Eight acceptance scenarios](benchmark/results/smoke.json)
