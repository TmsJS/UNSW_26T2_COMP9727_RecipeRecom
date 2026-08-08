"""Ingredient normalisation shared by training and serving."""
import functools

import nltk
from nltk.stem import WordNetLemmatizer

# Remove preparation terms so variants such as "chopped tomato" match "tomato".
_FILLER = {
    "fresh", "chopped", "diced", "minced", "ground", "sliced",
    "large", "small", "boneless", "skinless", "to", "taste",
}

_lem = WordNetLemmatizer()


def ensure_nltk() -> None:
    """Ensure the WordNet resources needed by the lemmatiser are available."""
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
    """Lowercase, remove filler words, and singularise an ingredient."""
    toks = [t for t in s.lower().strip().split() if t not in _FILLER]
    toks = [_lem.lemmatize(t) for t in toks]
    return " ".join(toks).strip()


def norm_ing_set(items) -> set:
    """Normalise a collection of ingredient strings, dropping empties."""
    return {n for n in (norm_ing(i) for i in items) if n}
