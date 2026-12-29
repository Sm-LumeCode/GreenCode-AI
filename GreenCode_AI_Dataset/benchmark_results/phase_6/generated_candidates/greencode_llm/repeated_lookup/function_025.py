def count_lowercase_vowels(text):
    # Initialize counts for each vowel in order
    counts = {"a": 0, "e": 0, "i": 0, "o": 0, "u": 0}
    for ch in text:
        if ch in counts:
            counts[ch] += 1
    return counts
