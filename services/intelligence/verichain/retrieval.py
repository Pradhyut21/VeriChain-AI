import os
import re
from collections import Counter
from functools import lru_cache

from .documents import norm


def words(text):
    return Counter(re.findall(r"[\w-]+", text.lower()))


@lru_cache(maxsize=1)
def embedding_model():
    from sentence_transformers import SentenceTransformer

    model = os.getenv("VC_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    return SentenceTransformer(model, local_files_only=True)


def retrieve(request, records):
    query = f"{request.request_reference} {request.vendor} quotation invoice approval policy"
    terms = words(query)
    scores = [
        sum((terms & words(record["source"]["excerpt"])).values())
        + 5 * (norm(record["evidence"]["reference"]) == norm(request.request_reference))
        for record in records
    ]
    semantic = os.getenv("VC_SEMANTIC", "0") == "1"
    mode = "keyword"
    if semantic and records:
        try:
            import faiss

            model = embedding_model()
            vectors = model.encode(
                [r["source"]["excerpt"] for r in records], normalize_embeddings=True
            )
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            similarities, indexes = index.search(
                model.encode([query], normalize_embeddings=True), len(records)
            )
            for similarity, index_value in zip(similarities[0], indexes[0], strict=True):
                scores[index_value] += float(similarity)
            mode = "keyword + FAISS"
        except (ImportError, OSError, RuntimeError, ValueError):
            mode = "keyword (semantic unavailable)"
    ranked = sorted(
        zip(scores, records, strict=True), key=lambda row: (-row[0], row[1]["evidence"]["id"])
    )
    return [record for _, record in ranked], mode
