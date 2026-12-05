# Real evidence evaluation

AVeriTeC development split. **310/500** rows had eligible extractive evidence. The dataset authors supplied the labels. This evaluates claim verification using supplied excerpts. Open-web retrieval and real procurement approval remain unmeasured.

## Operational decision gate

A Supported prediction maps to automatic support. Every other prediction routes to review, including Refuted and mixed evidence. This is an evaluation mapping for claims.

| System | Incorrect supports among non-supported claims | 95% Wilson interval | Correct supports among supported claims (recall) | Auto-support | Review |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 top passage + NLI | 3/232 (1.29%) | 0.44%–3.73% | 9/78 (11.5%) | 12/310 | 298/310 (96.1%) |
| Multi-passage strongest signal + NLI | 4/232 (1.72%) | 0.67%–4.35% | 9/78 (11.5%) | 13/310 | 297/310 (95.8%) |
| Multi-passage evidence gate | 2/232 (0.86%) | 0.24%–3.09% | 9/78 (11.5%) | 11/310 | 299/310 (96.5%) |
| Majority class (always Refuted) | 0/232 (0.00%) | 0.00%–1.63% | 0/78 (0.0%) | 0/310 | 310/310 (100.0%) |

Neither comparison established a difference in incorrect support on these rows. The two-sided paired exact McNemar test gives p = 0.50 against the strongest-signal baseline and p = 1.00 against the top-passage baseline. These exploratory tests use the paired non-supported cases. A low incorrect-support count accompanies low true-support recall and high reviewer workload.

## Four-way verdict diagnostics

Always predicting the scored subset's most frequent label, **Refuted**, matched **185/310 (59.7%)** and beat all model-based systems on four-way accuracy. The strongest-signal baseline also matched more verdicts than the gate (119 versus 110). The majority baseline uses this sample's label distribution as a descriptive comparator. Here, a resolved verdict is any prediction other than Not Enough Evidence. It is broader than auto-support.

The gate recovered **0/26** mixed-evidence labels and emitted **0** conflict verdicts. This run provides no evidence of reliable mixed-evidence recognition.

| System | Correct | Macro F1 | Resolved verdicts |
| --- | ---: | ---: | ---: |
| BM25 top passage + NLI | 97/310 | 0.215 | 105/310 |
| Multi-passage strongest signal + NLI | 119/310 | 0.242 | 138/310 |
| Multi-passage evidence gate | 110/310 | 0.236 | 115/310 |
| Majority class (always Refuted) | 185/310 | 0.187 | 310/310 |

## Curated real-case challenge panel

The hand-selected panel illustrates failure modes rather than estimating accuracy. 23 of 24 selected cases were eligible for scoring. The gate differed from the publisher on 14 of those scored cases. For the 8 mixed-evidence cases, the gate returned Not Enough Evidence 4 times and Refuted 4 times. It returned Not Enough Evidence on 3 publisher-labelled Refuted cases. The notes are author commentary. The publisher's verdict remains the scoring label even when abstaining seems defensible with the supplied excerpts.

| AVeriTeC row | Author commentary | Publisher verdict | Gate verdict |
| ---: | --- | --- | --- |
| 18 | A rule for one jurisdiction cannot settle a broad claim about ballot deadlines. | Conflicting Evidence/Cherrypicking | Not Enough Evidence |
| 47 | Statements from different dates and debate contexts must be reconciled before assigning one position. | Conflicting Evidence/Cherrypicking | Refuted |
| 60 | The evidence describes overlapping benefit programs and different percentages. A single rate cannot establish the combined payout. | Conflicting Evidence/Cherrypicking | Not Enough Evidence |
| 73 | The same news report presents competing accounts. The system must distinguish allegations from established facts. | Conflicting Evidence/Cherrypicking | Refuted |
| 148 | An entry rule applies to a defined group. The broader travel claim requires accounting for exceptions. | Conflicting Evidence/Cherrypicking | Not Enough Evidence |
| 353 | Separate legal provisions describe an exemption and an exception. The conditions matter more than the shared wording. | Conflicting Evidence/Cherrypicking | Not Enough Evidence |
| 370 | An official rate schedule distinguishes product categories. Similar product descriptions do not imply identical tax treatment. | Conflicting Evidence/Cherrypicking | Refuted |
| 404 | Ownership, operational partnerships and employment effects are distinct, even when discussed in the same sources. | Conflicting Evidence/Cherrypicking | Refuted |
| 15 | National and regional statistics do not isolate the effect of barriers in the specifically affected areas. | Not Enough Evidence | Not Enough Evidence |
| 142 | An excess-death estimate does not identify the alleged cause or establish the exact figure attributed to it. | Not Enough Evidence | Not Enough Evidence |
| 192 | Sources use different grades of fuel, local currencies and reporting periods. The figures are not directly comparable. | Not Enough Evidence | Not Enough Evidence |
| 225 | Company operating revenue is a different measure from a commodity price change. | Not Enough Evidence | Not Enough Evidence |
| 282 | Evidence for a broad international agreement does not establish a transfer of a specific resource right. | Not Enough Evidence | Not Enough Evidence |
| 328 | A survey of a particular subgroup does not provide a rate for all pupils. | Not Enough Evidence | Not Enough Evidence |
| 354 | The cited statistic establishes an endpoint. Measuring a change requires a comparable baseline. | Not Enough Evidence | Not Enough Evidence |
| 483 | An official table mixes appropriations, actuals and a request. None alone establishes the asserted purpose and total. | Not Enough Evidence | Not Enough Evidence |
| 146 | Separate labor reports must be aligned to the relevant start and end points for both quantities. | Supported | Not Enough Evidence |
| 224 | One source identifies the historical milestone and another reports a population count. They need a common year. | Supported | Ineligible |
| 406 | Ceremony reporting can support that a handover occurred without stating how many vehicles were procured. | Supported | Not Enough Evidence |
| 449 | Dated reports from different municipalities can establish that the event occurred in some places without proving a nationwide pattern. | Supported | Not Enough Evidence |
| 112 | Computing the ratio requires separating median household figures from averages in the same source. | Refuted | Refuted |
| 292 | Prior-election turnout and later totals do not answer a forecast tied to the original cutoff date. | Refuted | Not Enough Evidence |
| 304 | The word suspected must not be treated as a confirmed event when comparing dates. | Refuted | Not Enough Evidence |
| 484 | A program-wide estimate does not establish an individual government's monthly allocation. | Refuted | Not Enough Evidence |

## Boundaries

- Real published claims and independent labels. Only supplied extractive snippets are scored; this is not the official AVeriTeC end-to-end leaderboard task.
- Rows without an eligible excerpt are excluded. Abstractive summaries, boolean labels, questions, justifications and same-publisher fact-check sources are excluded from model input.
- The three NLI systems use the same CPU weights. The strongest-signal baseline scores the same top five excerpts as the gate. Neither NLI baseline can emit a mixed-evidence verdict.
- A single-passage contradiction can be irrelevant or narrowly scoped. A support prediction on a refuted, insufficient or mixed case is counted as incorrect support.
- This audit measures an optional evidence-gate implementation. Rust procurement decisions are evaluated separately with local regression fixtures.
- The scored rows are a filtered subset of a public development split. Their Wilson intervals are descriptive. Thresholds were unchanged in this reporting update.
