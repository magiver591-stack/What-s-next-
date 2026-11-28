"""Tiny, dependency-free text matching used by the rule engine."""

from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "at", "for", "with",
    "is", "are", "was", "were", "be", "been", "it", "its", "he", "she", "they", "them",
    "his", "her", "their", "i", "me", "my", "you", "your", "we", "our", "this", "that",
    "when", "then", "than", "so", "as", "by", "from", "about", "into", "out", "up",
    "down", "has", "have", "had", "do", "does", "did", "not", "no", "very", "just",
    "will", "would", "can", "could", "should", "after", "before", "over", "who",
}


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z']+", text.lower())
    return {stem(w.strip("'")) for w in words if w not in STOPWORDS and len(w) > 2}


def tokens_of(items: list[str]) -> set[str]:
    out: set[str] = set()
    for item in items:
        out |= tokens(item)
    return out


def matching_items(items: list[str], vocabulary: set[str]) -> list[str]:
    """Return the items (phrases) that share at least one token with vocabulary."""
    return [item for item in items if tokens(item) & vocabulary]
