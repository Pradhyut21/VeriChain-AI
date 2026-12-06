# AVeriTeC risk and coverage

The thresholds were frozen on the pinned AVeriTeC training split. Evaluation uses the same 310 development claims with supplied, eligible extractive evidence as the original report. No development labels were used to choose an operating point.

The predeclared primary model is **cross-encoder/nli-deberta-v3-xsmall**. The support threshold for each method targets at most 0.75% empirical incorrect support on an internal train calibration partition. The development reference target is 1%.

The calibrated primary gate supported 7 publisher-supported claims, compared with 9 for the original gate. Their incorrect-support counts were 2 and 2, respectively.

## Frozen development operating points

| Model and method | Auto-support coverage | Incorrect supports | Correct supports | Review | Mixed cases detected | Mixed precision | 4-way accuracy | Macro F1 | p95 CPU ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| deberta-v3-xsmall · BM25 top passage + NLI | 9/310 (2.9%) | 2/232 (0.9%, 95% Wilson 0.24%–3.09%) | 7/78 | 301/310 | 0/26 | 0/0 | 30.6% | 0.205 | 593.3 |
| deberta-v3-xsmall · Multi-passage strongest signal + NLI | 8/310 (2.6%) | 2/232 (0.9%, 95% Wilson 0.24%–3.09%) | 6/78 | 302/310 | 0/26 | 0/0 | 37.4% | 0.226 | 593.3 |
| deberta-v3-xsmall · Calibrated evidence gate | 9/310 (2.9%) | 2/232 (0.9%, 95% Wilson 0.24%–3.09%) | 7/78 | 301/310 | 0/26 | 0/0 | 34.8% | 0.225 | 593.3 |
| deberta-v3-xsmall · Original fixed-threshold gate | 11/310 (3.5%) | 2/232 (0.9%, 95% Wilson 0.24%–3.09%) | 9/78 | 299/310 | 0/26 | 0/0 | 35.5% | 0.236 | 593.3 |
| deberta-v3-base · BM25 top passage + NLI | 17/310 (5.5%) | 7/232 (3.0%, 95% Wilson 1.47%–6.10%) | 10/78 | 293/310 | 0/26 | 0/0 | 28.7% | 0.203 | 1502.2 |
| deberta-v3-base · Multi-passage strongest signal + NLI | 18/310 (5.8%) | 8/232 (3.4%, 95% Wilson 1.76%–6.66%) | 10/78 | 292/310 | 0/26 | 0/0 | 34.8% | 0.223 | 1502.2 |
| deberta-v3-base · Calibrated evidence gate | 16/310 (5.2%) | 7/232 (3.0%, 95% Wilson 1.47%–6.10%) | 9/78 | 294/310 | 0/26 | 0/4 | 33.2% | 0.217 | 1502.2 |
| deberta-v3-base · Original fixed-threshold gate | 32/310 (10.3%) | 17/232 (7.3%, 95% Wilson 4.63%–11.42%) | 15/78 | 278/310 | 1/26 | 1/5 | 34.8% | 0.251 | 1502.2 |

The latency column measures shared CPU passage ranking and inference for up to five excerpts per claim, including for the top-passage baseline. It excludes model loading and network retrieval. Identical values across methods indicate reuse of that score cache. The CPU scores came from local development runs with varying background load.

## Reading the curve

- The x-axis is automatic support among all scored cases. Refuted, insufficient and conflicting decisions route to review for the operational metric.
- The y-axis is incorrect support among all publisher non-supported cases. The plotted sweeps are descriptive. Markers show train-frozen operating points.
- At a 1% cap, even a perfect support ranking on this mixture could auto-support at most 80/310 (25.8%). The minimum possible review rate is 74.2%.

![Risk–coverage curve for the primary model](averitec-risk-coverage.svg)

Mixed-evidence detection requires entailment and contradiction scores above the frozen thresholds from different source documents. Mixed recall and precision measure this detector against the publisher label, which also includes cherry-picking.

This diagnostic uses supplied excerpts. The development split is public. The intervals describe these cases and do not guarantee operation below the risk target.

[Original evaluation](REAL_EVIDENCE.md) · [Frozen settings](averitec-frozen.json) · [Per-case verdicts](averitec-heldout-predictions.jsonl) · [Machine-readable results](averitec-heldout-summary.json) · [Dataset](https://fever.ai/dataset/averitec.html) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
