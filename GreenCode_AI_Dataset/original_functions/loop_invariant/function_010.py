# Cosine similarity of one query vector against many documents.
import math


def cosine_similarities(query, documents):
    """Return the cosine similarity between query and each document vector."""
    similarities = []
    for document in documents:
        query_norm = math.sqrt(sum(q * q for q in query))
        doc_norm = math.sqrt(sum(d * d for d in document))
        dot = sum(q * d for q, d in zip(query, document))
        if query_norm == 0 or doc_norm == 0:
            similarities.append(0.0)
        else:
            similarities.append(dot / (query_norm * doc_norm))
    return similarities
