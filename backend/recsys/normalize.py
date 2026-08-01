"""Ingredient string normalisation.

CRITICAL: this must be byte-identical between training and serving. If the
offline pipeline lemmatises "eggs" -> "egg" but the API does not, user input
silently stops matching anything. That is why it lives in one module that both
train.py and recsys.engine import.
"""
import functools

import nltk
from nltk.stem import WordNetLemmatizer

# Preparation words that describe how an ingredient is cut/handled rather than
# what it is. Dropping them collapses "chopped fresh tomato" -> "tomato".
_FILLER = {
    "fresh", "chopped", "diced", "minced", "ground", "sliced",
    "large", "small", "boneless", "skinless", "to", "taste",
}

_lem = WordNetLemmatizer()


def ensure_nltk() -> None:
    """Download the WordNet data the lemmatiser needs. Safe to call repeatedly.

    Call this once at process start (train.py and app.main's startup both do).
    In a container, run it at BUILD time so the first request isn't blocked on a
    network download.
    """
    resources = {
        "wordnet": ("corpora/wordnet", "corpora/wordnet.zip"),
        "omw-1.4": ("corpora/omw-1.4", "corpora/omw-1.4.zip"),
    }
    for package, paths in resources.items():
        if any(_nltk_resource_exists(path) for path in paths):
            continue
        if not nltk.download(package, quiet=True):
            raise RuntimeError(f"Could not download required NLTK data: {package}")


def _nltk_resource_exists(path: str) -> bool:
    try:
        nltk.data.find(path)
        return True
    except LookupError:
        return False


@functools.lru_cache(maxsize=200_000)
def norm_ing(s: str) -> str:
    """Lowercase, drop filler words, singularise. 'Diced Tomatoes' -> 'tomato'.

    Cached because serving calls this on every request and the vocabulary is
    small and repetitive.
    """
    toks = [t for t in s.lower().strip().split() if t not in _FILLER]
    toks = [_lem.lemmatize(t) for t in toks]
    return " ".join(toks).strip()


def norm_ing_set(items) -> set:
    """Normalise a collection of ingredient strings, dropping empties."""
    return {n for n in (norm_ing(i) for i in items) if n}
