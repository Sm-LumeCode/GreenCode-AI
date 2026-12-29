"""LI_020: Score documents by overlap count against a query string's words.

Contract:
- Inputs: documents (list[str]), query (str)
- Output: list[int] where entry i is the number of unique lowercased tokens in
  documents[i] that also appear in query.lower().split().
- Edge cases: empty documents returns []; empty query returns all 0s.
"""


def score_documents_for_query(documents, query):
    scores = []
    for doc in documents:
        query_terms = set(query.lower().split())
        doc_terms = set(doc.lower().split())
        scores.append(len(doc_terms & query_terms))
    return scores
