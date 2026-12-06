# Three-minute SpectoV demo

[Public demo video](https://github.com/Pradhyut21/VeriChain-AI/releases/download/spectov-2026/VeriChain-AI-Final-Demo.mp4)

## Recording sequence

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:44 | Procurement problem and decision workflow | Compare the quote to the purchase order. Show how VeriChain links evidence, findings, receipts and a reviewed outcome. |
| 0:44–0:59 | AVeriTeC review floor | On these eligible claims, even perfect support ranking would send at least 74.2% to review at a 1% incorrect-support cap. |
| 0:59–1:32 | Procurement stress test and retest | Handwrite 36 cases, find two unsafe approvals, patch the extractor, and repeat the same cases. Both now reach review. Seven extra reviews remain. |
| 1:32–2:06 | Compose demo and ledger | Start with an empty workspace. Run a valid purchase, verify the receipt, and show that changing one audit event fails verification. |
| 2:06–2:43 | Case evidence and outcome feedback | Show an example of the conflicting totals. Open the quotation mismatch, inspect its source excerpt, and record an outcome to update the next reliability estimate. |
| 2:43–3:00 | Reproduce | Point to the original annotations, per-case results and targeted retest. |

## Official presentation order

1. **Basic information.** K M Pradhyut (public GitHub profile name), AI track, challenge ID SNH-AI-05, project title VeriChain AI. Verify the portal's participant name and any separately assigned submission identifier before uploading.
2. **Problem and context.** Procurement analysts and finance approvers need to reconcile contradictory source evidence and see why a decision passed or was escalated.
3. **Solution overview.** Browser → FastAPI extraction and verification → Rust procurement policy → SQLite receipt and hash chain. Project code, benchmark and local deployment configuration were implemented for this challenge.
4. **AI approach.** Normalize evidence, rank claim-relevant sources, reconcile structured claims, optionally validate quoted contradictions with Gemini or Groq, score evidence sufficiency and update reliability from feedback.
5. **Impact and demo.** Reviewers see exceptions before approval and can inspect the receipt later. Show clean, conflicting and blocked cases, then ledger verification and feedback.
6. **AI track checklist.** The procurement regression used the keyless rule pipeline. Clean, budget and conflicting cases used zero model tokens. The independent real-claims diagnostic used an externally trained DeBERTa NLI model on 310 eligible AVeriTeC rows. We performed no custom training or fine-tuning. Its CPU batch-path time is reported separately from procurement upload-to-receipt time. Local evaluation used an 11th Gen Intel Core i5-1135G7 with 7.7 GiB usable RAM. No GPU was used.

[Official SpectoV format](https://snh.hiringspectov.com/submission/format/) · [Independent real-evidence results](benchmark/results/REAL_EVIDENCE.md) · [Eight acceptance scenarios](benchmark/results/smoke.json)
