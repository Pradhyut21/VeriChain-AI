# Real evidence evaluation

AVeriTeC development split. **310/500** rows had eligible extractive evidence. Dataset authors supplied the verdict labels. This run estimates verification performance given candidate extracts. It does not measure open-web retrieval or real procurement approval accuracy.

| System | Correct | Macro F1 | Incorrect support | Resolved | Support recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 top passage + NLI | 97/310 | 0.215 | 3/232 | 105/310 | 11.5% |
| Multi-passage strongest signal + NLI | 119/310 | 0.242 | 4/232 | 138/310 | 11.5% |
| Multi-passage evidence gate | 110/310 | 0.236 | 2/232 | 115/310 | 11.5% |

## Curated real-case challenge panel

23/24 eligible cases were scored. The gate differed from the publisher on 14 of those cases.

| AVeriTeC row | Review focus | Publisher verdict | Gate verdict |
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
| 224 | One source identifies the historical milestone and another reports a population count. They need a common year. | — | Ineligible |
| 406 | Ceremony reporting can support that a handover occurred without stating how many vehicles were procured. | Supported | Not Enough Evidence |
| 449 | Dated reports from different municipalities can establish that the event occurred in some places without proving a nationwide pattern. | Supported | Not Enough Evidence |
| 112 | Computing the ratio requires separating median household figures from averages in the same source. | Refuted | Refuted |
| 292 | Prior-election turnout and later totals do not answer a forecast tied to the original cutoff date. | Refuted | Not Enough Evidence |
| 304 | The word suspected must not be treated as a confirmed event when comparing dates. | Refuted | Not Enough Evidence |
| 484 | A program-wide estimate does not establish an individual government's monthly allocation. | Refuted | Not Enough Evidence |

## Boundaries

- Real published claims and independent labels. Only supplied extractive snippets are scored; this is not the official AVeriTeC end-to-end leaderboard task.
- Rows without an eligible excerpt are excluded. Abstractive summaries, boolean labels, questions, justifications and same-publisher fact-check sources are excluded from model input.
- All systems use the same CPU NLI weights. The strongest-signal baseline scores the same top five excerpts as the gate. Both baselines have three outputs and cannot explicitly call mixed evidence.
- A single-passage contradiction can be irrelevant or narrowly scoped. A support prediction on a refuted, insufficient or mixed case is counted as incorrect support.
- This audit measures an optional evidence-gate implementation. Rust procurement decisions are evaluated separately with local regression fixtures.
