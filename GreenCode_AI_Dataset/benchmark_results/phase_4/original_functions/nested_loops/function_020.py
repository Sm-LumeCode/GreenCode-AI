"""NL_020: Longest common prefix across words matching each query prefix.

Contract (explicit clarification):
- Inputs: words (list[str]), queries (list[str])
- Query matching: a word w matches query q iff w.startswith(q).
  Empty query '' matches all words in words.
- Output: dict[str, str] mapping each unique query q (in first-seen order) to
  the longest common prefix (LCP) of all words matching q. If no word matches q
  (or words is empty), map q to ''.
- Case-sensitive. Duplicate queries share a single dict key at first-seen position.
- Note: Small query batches may see sorting/indexing overhead exceed benefit.
"""


def batch_longest_common_prefix(words, queries):
    result = {}
    for q in queries:
        if q in result:
            continue
        matched = []
        for w in words:
            if w.startswith(q):
                matched.append(w)
        if not matched:
            result[q] = ""
            continue
        prefix = matched[0]
        for w in matched[1:]:
            limit = min(len(prefix), len(w))
            idx = 0
            while idx < limit and prefix[idx] == w[idx]:
                idx += 1
            prefix = prefix[:idx]
            if not prefix:
                break
        result[q] = prefix
    return result
