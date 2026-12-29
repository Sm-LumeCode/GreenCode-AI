from collections import Counter


def frequent_chars_ordered(text, threshold):
    counts = Counter(text)
    seen = set()
    out = []
    for ch in text:
        if ch not in seen and counts[ch] > threshold:
            seen.add(ch)
            out.append(ch)
    return out
