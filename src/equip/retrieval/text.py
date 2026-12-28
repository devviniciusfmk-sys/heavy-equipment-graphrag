from collections import Counter
from collections.abc import Callable
from math import log1p

from equip.retrieval.normalize import words
from equip.schemas import SectionHit


def keyword(question: str, sections: dict[str, SectionHit]) -> list[str]:
    terms = set(words(question))
    documents = {k: Counter(words(v.heading) * 3 + words(v.body)) for k, v in sections.items()}
    scores: dict[str, float] = {}
    for term in terms:
        freq = sum(term in doc for doc in documents.values())
        if freq:
            weight = log1p((len(documents) - freq + 0.5) / (freq + 0.5))
            for key, doc in documents.items():
                if term in doc:
                    scores[key] = scores.get(key, 0) + weight * doc[term] / (1 + doc[term])
    return sorted(scores, key=lambda k: (-scores[k], k))


def local_encoder(model_name: str, model_dir: str) -> Callable[[str], list[float]]:
    """Open an existing FastEmbed model for queries against matching section embeddings."""
    from fastembed import TextEmbedding

    encoder = TextEmbedding(
        model_name=model_name, specific_model_path=model_dir, local_files_only=True
    )

    def encode(question: str) -> list[float]:
        return [float(v) for v in next(iter(encoder.query_embed(question)))]

    return encode
