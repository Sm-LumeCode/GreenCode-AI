def strip_listed_chars(text, vowels):
    vowel_set = set(vowels)
    return "".join(ch for ch in text if ch not in vowel_set)
