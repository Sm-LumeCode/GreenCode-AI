if k <= 0:
    raise ValueError("k must be positive")
if not text:
    return None
if k == 1:
    return text[0]
from collections import Counter
counts = Counter(text)
for ch in text:
    if counts[ch] >= k:
        return ch
return None
