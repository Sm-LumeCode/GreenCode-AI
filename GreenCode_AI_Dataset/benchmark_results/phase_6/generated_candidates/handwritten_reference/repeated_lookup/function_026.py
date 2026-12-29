from collections import Counter


def covers_char_counts(needle, haystack):
    need = Counter(needle)
    have = Counter(haystack)
    for ch, cnt in need.items():
        if cnt > have[ch]:
            return False
    return True
