"""RL_025: Count frequencies of the 5 lowercase ASCII vowels in a string.

Contract:
- Inputs: text (str)
- Output: dict[str, int] with keys 'a','e','i','o','u'.
- Note: 5 C-level str.count calls are typically faster than Python-level Counter.
"""


def count_lowercase_vowels(text):
    return {
        "a": text.count("a"),
        "e": text.count("e"),
        "i": text.count("i"),
        "o": text.count("o"),
        "u": text.count("u"),
    }
