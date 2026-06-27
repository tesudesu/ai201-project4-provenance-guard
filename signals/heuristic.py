import re
import statistics


def _split_sentences(text):
    parts = re.split(r"[.!?]+", text)
    return [s for s in (p.strip() for p in parts) if s]


def _tokenize(text):
    return re.findall(r"[a-zA-Z']+", text.lower())


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def burstiness_score(text):
    """Sentence-length variation. Low variation -> more AI-like (near 1)."""
    sentences = _split_sentences(text)
    if len(sentences) < 2:
        return 0.5  # not enough sentences to judge
    lengths = [len(_tokenize(s)) for s in sentences]
    mean = statistics.mean(lengths)
    if mean == 0:
        return 0.5
    cv = statistics.pstdev(lengths) / mean
    return 1 - _clamp(cv / 0.8)


def lexical_diversity_score(text):
    """Type-token ratio. Low diversity -> more AI-like (near 1)."""
    tokens = _tokenize(text)
    if not tokens:
        return 0.5
    ttr = len(set(tokens)) / len(tokens)
    return 1 - _clamp((ttr - 0.4) / 0.3)


def get_heuristic_score(text):
    """Average of burstiness and lexical-diversity sub-scores, in [0, 1]."""
    return (burstiness_score(text) + lexical_diversity_score(text)) / 2
