def strip_listed_chars(text, vowels):
    vowels_set = set(vowels)
    return "".join(ch for ch in text if ch not in vowels_set)
