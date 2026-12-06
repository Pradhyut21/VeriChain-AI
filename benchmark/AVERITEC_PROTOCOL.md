# AVeriTeC calibration protocol

This evaluation uses the published training and development files from a pinned AVeriTeC revision. The original evidence filter and ranking select at most five extractive excerpts per eligible claim. The evaluator verifies that its development row indices match the original 310 scored cases. [Dataset and authors](https://fever.ai/dataset/averitec.html)

## Training

The primary xsmall model uses all eligible training rows. The DeBERTa-v3-base comparison uses the 360 eligible training indices with the smallest SHA-256 values of the seed and index. This budget selects inputs before inspecting labels or probabilities and makes the larger model's calibration estimates noisier.

For each model, a label-stratified split of the training data holds out roughly one third for calibration. The fit partition trains a regularized logistic model over nine passage-level NLI summaries. The calibration partition selects cross-source conflict thresholds by mixed-evidence F1. At least one source must cross the entailment threshold and a different source must cross the contradiction threshold.

Among confidence thresholds with at most 0.75% empirical incorrect support on the calibration partition, the operating point maximizes correct supports. Ties favor fewer incorrect supports and then a higher threshold. The gate compares logistic and raw entailment scores under this rule. The 0.75% calibration target leaves a margin relative to the 1% development reference. It provides no guarantee on unseen data. Both baselines use the same rule to select their own support thresholds.

The frozen manifest includes the fitted parameters, thresholds, model revisions and input checksums. The held-out reports print the incorrect-support denominator, uncertainty, correct supports, automation, mixed-evidence precision and recall, and CPU latency. The chart sweeps confidence scores on development for visualization. Only the frozen markers represent train-selected operating points.

## Reproduce

Install the requirements in the intelligence service's requirements-real-benchmark.txt. Run the following commands from the repository root. Use a stable Python hash seed, such as PYTHONHASHSEED=0, for BM25 accumulation order.

~~~sh
python benchmark/averitec_score.py --split train --cache var/real --output var/real/train-xsmall.jsonl
python benchmark/averitec_score.py --split train --eligible-limit 360 --cache var/real --model-manifest benchmark/averitec_base_model.json --model-path var/real/base --output var/real/train-base.jsonl
python benchmark/averitec_tune.py --train-scores var/real/train-xsmall.jsonl --train-scores var/real/train-base.jsonl --output var/real/frozen.json
python benchmark/averitec_score.py --split dev --cache var/real --output var/real/dev-xsmall.jsonl
python benchmark/averitec_score.py --split dev --cache var/real --model-manifest benchmark/averitec_base_model.json --model-path var/real/base --output var/real/dev-base.jsonl
python benchmark/averitec_holdout.py --frozen var/real/frozen.json --dev-scores var/real/dev-xsmall.jsonl --dev-scores var/real/dev-base.jsonl --output var/real/report
~~~

The xsmall and base models are pretrained. Coefficients for the support calibrator and the thresholds use AVeriTeC training data. Text verification and procurement policy run on different tasks. AVeriTeC uses supplied excerpts. The procurement engine still evaluates its configured mandatory Rust policy.
