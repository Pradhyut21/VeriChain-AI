"""Optional local claim verification against source-identified excerpts."""

from dataclasses import dataclass
from itertools import product
from pathlib import Path

SUPPORTED = "Supported"
REFUTED = "Refuted"
INSUFFICIENT = "Not Enough Evidence"
CONFLICTING = "Conflicting Evidence/Cherrypicking"
LABELS = (SUPPORTED, REFUTED, INSUFFICIENT, CONFLICTING)


@dataclass(frozen=True)
class EvidenceScore:
    source: str
    entails: float
    contradicts: float
    neutral: float


def classify_top_excerpt(score: EvidenceScore) -> str:
    return max(
        ((SUPPORTED, score.entails), (REFUTED, score.contradicts), (INSUFFICIENT, score.neutral)),
        key=lambda result: result[1],
    )[0]


def classify_strongest_excerpt(scores: list[EvidenceScore]) -> str:
    """Take the most confident resolved passage, without an evidence agreement gate."""
    decisive = [score for score in scores if classify_top_excerpt(score) != INSUFFICIENT]
    strongest = max(decisive, key=lambda score: max(score.entails, score.contradicts), default=None)
    return classify_top_excerpt(strongest) if strongest is not None else INSUFFICIENT


def classify_with_gate(scores: list[EvidenceScore]) -> str:
    """Require strong evidence, abstaining when support and opposition cannot be resolved."""
    supporting = [score for score in scores if score.entails >= 0.80]
    refuting = [score for score in scores if score.contradicts >= 0.70]
    if supporting and refuting:
        if any(left.source != right.source for left, right in product(supporting, refuting)):
            return CONFLICTING
        return INSUFFICIENT
    if supporting and all(score.contradicts < 0.55 for score in scores):
        return SUPPORTED
    if refuting and all(score.entails < 0.55 for score in scores):
        return REFUTED
    return INSUFFICIENT


class LocalNLI:
    def __init__(self, model_path: Path):
        import json

        import numpy
        import onnxruntime
        from tokenizers import Tokenizer

        self.numpy = numpy
        self.tokenizer = Tokenizer.from_file(str(model_path / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(model_path / "model_quint8_avx2.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.input_names = {entry.name for entry in self.session.get_inputs()}
        config = json.loads((model_path / "config.json").read_text(encoding="utf-8"))
        self.labels = {name.lower(): int(index) for index, name in config["id2label"].items()}
        if set(self.labels) != {"entailment", "contradiction", "neutral"}:
            raise ValueError("The local verifier requires a three-class NLI model")

    def score(self, claim: str, excerpts: list[tuple[str, str]]) -> list[EvidenceScore]:
        if not excerpts:
            return []
        batch = self.tokenizer.encode_batch([(text, claim) for _, text in excerpts])
        matrices = {
            "input_ids": [entry.ids for entry in batch],
            "attention_mask": [entry.attention_mask for entry in batch],
            "token_type_ids": [entry.type_ids for entry in batch],
        }
        inputs = {
            field: self.numpy.asarray(matrices[field], dtype=self.numpy.int64)
            for field in self.input_names
        }
        logits = self.session.run(None, inputs)[0]
        probabilities = self.numpy.exp(logits - logits.max(axis=1, keepdims=True))
        probabilities /= probabilities.sum(axis=1, keepdims=True)
        return [
            EvidenceScore(
                source=source,
                entails=float(row[self.labels["entailment"]]),
                contradicts=float(row[self.labels["contradiction"]]),
                neutral=float(row[self.labels["neutral"]]),
            )
            for (source, _), row in zip(excerpts, probabilities, strict=True)
        ]
