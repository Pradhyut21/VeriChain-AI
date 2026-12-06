"""Cache passage probabilities for one pinned AVeriTeC split."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from real_claim_eval import (
    DATASET_REV,
    DATASET_SHA256,
    MODEL,
    MODEL_REV,
    MODEL_SHA256,
    LocalNLI,
    evidence_excerpts,
    fetch,
    rank_bm25,
)

SPLIT_SHA256 = {
    "train": "ae5eda7c42ddf1695ef185a7ba1bc716928f5adf57103e4f78aae5f9afe00f9c",
    "dev": DATASET_SHA256,
}
DEFAULT_MODEL = {"name": MODEL, "revision": MODEL_REV, "assets": MODEL_SHA256}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verified_file(url: str, path: Path, expected: str) -> bytes:
    data = fetch(url, path)
    if digest(data) != expected:
        raise ValueError(f"Checksum mismatch for {path}")
    return data


def score_split(args) -> None:
    if args.eligible_limit is not None and (
        args.split != "train" or args.eligible_limit <= 0
    ):
        raise ValueError("A positive score budget is available only for training")
    split_hash = SPLIT_SHA256[args.split]
    data = json.loads(
        verified_file(
            f"https://raw.githubusercontent.com/MichSchli/AVeriTeC/{DATASET_REV}/data/{args.split}.json",
            args.cache / f"averitec-{args.split}.json",
            split_hash,
        )
    )
    model = (
        json.loads(args.model_manifest.read_text(encoding="utf-8"))
        if args.model_manifest
        else DEFAULT_MODEL
    )
    model_dir = args.model_path or args.cache / "model"
    for asset, expected in model["assets"].items():
        filename = asset.rsplit("/", 1)[-1]
        if asset.endswith(".onnx"):
            filename = "model_quint8_avx2.onnx"
        verified_file(
            f"https://huggingface.co/{model['name']}/resolve/{model['revision']}/{asset}",
            model_dir / filename,
            expected,
        )
    verifier = LocalNLI(model_dir)
    eligible = [
        (index, row, excerpts)
        for index, row in enumerate(data)
        if (excerpts := evidence_excerpts(row))
    ]
    if args.eligible_limit is not None:
        eligible = sorted(
            sorted(eligible, key=lambda entry: digest(f"2605:{entry[0]}".encode()))[
                : args.eligible_limit
            ]
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    partial = args.output.with_suffix(args.output.suffix + ".partial")
    count = 0
    with partial.open("w", encoding="utf-8", newline="\n") as output:
        metadata = {
            "split": args.split,
            "split_sha256": split_hash,
            "dataset_rows": len(data),
            "dataset_revision": DATASET_REV,
            "model": model,
            "eligible_limit": args.eligible_limit,
        }
        output.write(json.dumps(metadata) + "\n")
        for index, row, candidates in eligible:
            start = time.perf_counter()
            scores = verifier.score(
                row["claim"], rank_bm25(row["claim"], candidates)[:5]
            )
            elapsed = round((time.perf_counter() - start) * 1000, 3)
            sources = list(dict.fromkeys(score.source for score in scores))
            output.write(
                json.dumps(
                    {
                        "case_index": index,
                        "gold": row["label"],
                        "elapsed_ms": elapsed,
                        "scores": [
                            [
                                sources.index(score.source),
                                score.entails,
                                score.contradicts,
                                score.neutral,
                            ]
                            for score in scores
                        ],
                    }
                )
                + "\n"
            )
            count += 1
            if count % 100 == 0:
                output.flush()
                print(f"{args.split}: scored {count} eligible cases", flush=True)
    partial.replace(args.output)
    print(
        f"{args.split}: scored {count}/{len(data)} cases into {args.output}", flush=True
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLIT_SHA256, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--model-manifest", type=Path)
    parser.add_argument(
        "--eligible-limit", type=int, help="Predeclared train-only CPU budget"
    )
    parser.add_argument("--output", type=Path, required=True)
    score_split(parser.parse_args())


if __name__ == "__main__":
    main()
