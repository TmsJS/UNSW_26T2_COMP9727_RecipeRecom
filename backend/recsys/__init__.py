"""Ingredient-based recipe recommender (COMP9727).

Public surface:
    from recsys.engine import Recommender
    rec = Recommender.load()
    rec.recommend(["egg", "flour", "milk"], diet="vegetarian", user_id=None)
"""
from . import config  # noqa: F401

__all__ = ["config"]
__version__ = "1.0.0"
