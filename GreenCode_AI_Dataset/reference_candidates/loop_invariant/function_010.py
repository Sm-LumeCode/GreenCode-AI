# Cosine similarity of one query vector against many documents.
import math


def cosine_similarities(query, documents):
    """Return the cosine similarity between query and each document vector."""
    if not isinstance(documents, (list, tuple)):
        documents = list(documents)
    if not documents:
        return []
    query_norm = math.sqrt(sum(q * q for q in query))
    if query_norm == 0:
        # Still validate document norms / zip in case documents contain invalid entries
        similarities = []
        for document in documents:
            _ = math.sqrt(sum(d * d for d in document))
            for _ in zip(query, document):
                pass
            similarities.append(0.0)
        return similarities
    similarities = []
    for document in documents:
        doc_norm = math.sqrt(sum(d * d for d in document))
        dot = sum(q * d for q, d in zip(query, document))
        if doc_norm == 0:
            similarities.append(0.0)
        else:
            similarities.append(dot / (query_norm * doc_norm))
    return similarities
