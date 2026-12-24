"""Make a query easier to match: common Hindi words to English, and obvious typos fixed."""
import re
from difflib import get_close_matches
from functools import lru_cache

from spellchecker import SpellChecker

# Grammar words that say nothing about the product ("ke liye" = "for")
HINGLISH_FILLER = set("ke ka ki ko liye wala wali wale hai chahiye mein aur koi accha acchi sasta sasti saste".split())
# A small starter list. An unknown Hindi word is left as it is.
HINGLISH = {
    "ladkiyon": "girls", "ladkon": "boys", "bachon": "kids", "bacchon": "kids", "ghar": "home",
    "parda": "curtain", "parde": "curtains", "gaadi": "car", "gadi": "car", "joote": "shoes", "kapde": "clothes",
}  # fmt: skip


@lru_cache(maxsize=1)
def _english() -> SpellChecker:
    return SpellChecker()  # we only use its word list, to know which words are real


def simplify(text: str, known_words: set[str]) -> str:
    """'gaadi ke liye hedphones' -> 'car headphones'"""
    result = []
    for word in text.split():
        plain = re.sub(r"\W", "", word.lower())
        if plain in HINGLISH_FILLER:
            continue
        if plain in HINGLISH:
            word = HINGLISH[plain]
        # Short words are too risky to correct: "chai" would become "chain".
        elif known_words and len(plain) >= 5 and plain.isalpha() and plain not in known_words and plain not in _english():
            word = next(iter(get_close_matches(plain, known_words, n=1, cutoff=0.8)), word)
        result.append(word)
    return " ".join(result) or text
