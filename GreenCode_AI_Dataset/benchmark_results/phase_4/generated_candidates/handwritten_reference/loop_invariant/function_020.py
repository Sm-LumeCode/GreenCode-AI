def score_documents_for_query(documents, query):
    if not documents:
        return []
    query_terms = set(query.lower().split())
    return [len(set(doc.lower().split()) & query_terms) for doc in documents]
