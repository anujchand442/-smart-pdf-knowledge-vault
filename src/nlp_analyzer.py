"""Free offline NLP analyzer for summaries, keywords, and topics."""

from collections import Counter
from dataclasses import dataclass
import math
import re

from src.pdf_processor import MIN_EXTRACTABLE_TEXT_CHARS

# Common English filler words ignored when scoring keywords and sentences
STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "about", "above", "after", "again", "against", "all", "also", "am", "an",
        "and", "any", "are", "as", "at", "be", "because", "been", "before", "being",
        "below", "between", "both", "but", "by", "can", "could", "did", "do", "does",
        "doing", "down", "during", "each", "either", "enough", "etc", "even", "every",
        "few", "figure", "for", "from", "further", "had", "has", "have", "having", "he",
        "her", "here", "hers", "herself", "him", "himself", "his", "how", "however",
        "i", "if", "in", "into", "is", "it", "its", "itself", "just", "keep", "kept",
        "large", "less", "like", "made", "make", "many", "may", "me", "might", "more",
        "most", "much", "must", "my", "myself", "need", "new", "no", "nor", "not",
        "now", "of", "off", "often", "on", "once", "one", "only", "or", "other", "our",
        "ours", "ourselves", "out", "over", "own", "page", "pages", "part", "per",
        "same", "section", "see", "she", "should", "since", "so", "some", "such",
        "table", "than", "that", "the", "their", "theirs", "them", "themselves", "then",
        "there", "these", "they", "this", "those", "through", "to", "too", "two",
        "under", "until", "up", "use", "used", "using", "various", "very", "was",
        "we", "well", "were", "what", "when", "where", "which", "while", "who", "whom",
        "why", "will", "with", "within", "without", "would", "you", "your", "yours",
    }
)

# Domain topic rules: topic label -> indicator terms
TOPIC_RULES: dict[str, tuple[str, ...]] = {
    "Databases & NoSQL": (
        "database", "mongodb", "nosql", "sql", "normalization", "schema", "query",
        "collection", "index", "relational", "transaction", "primary key", "foreign key",
        "bson", "crud",
    ),
    "Machine Learning & AI": (
        "machine learning", "neural", "deep learning", "model", "training", "dataset",
        "classification", "regression", "clustering", "nlp", "transformer", "prediction",
        "artificial intelligence",
    ),
    "Python & Programming": (
        "python", "function", "class", "object", "variable", "algorithm", "loop",
        "module", "library", "framework", "api", "debugging", "code", "programming",
    ),
    "Web & App Development": (
        "web", "frontend", "backend", "html", "css", "javascript", "streamlit",
        "server", "client", "http", "rest", "dashboard", "interface", "ui",
    ),
    "Data Science & Analytics": (
        "data", "analysis", "analytics", "statistics", "visualization", "chart",
        "metric", "correlation", "pandas", "numpy", "insight", "reporting",
    ),
    "Cybersecurity & Networking": (
        "security", "encryption", "authentication", "password", "network", "protocol",
        "tcp", "firewall", "vulnerability", "hash", "token", "access control",
    ),
    "Cloud & DevOps": (
        "cloud", "docker", "kubernetes", "deployment", "container", "aws", "azure",
        "atlas", "ci", "cd", "pipeline", "scalable", "scalability",
    ),
    "Software Architecture": (
        "architecture", "system", "design", "component", "microservice", "workflow",
        "requirement", "testing", "maintenance", "reliability",
    ),
    "Mathematics & Algorithms": (
        "equation", "matrix", "probability", "graph", "tree", "complexity",
        "optimization", "calculus", "linear", "theorem", "proof",
    ),
    "Business & Finance": (
        "revenue", "budget", "market", "finance", "profit", "cost", "strategy",
        "customer", "management", "investment", "invoice", "quarterly",
    ),
    "Research & Academic": (
        "abstract", "methodology", "experiment", "hypothesis", "conclusion",
        "literature", "study", "findings", "reference", "university", "assignment",
    ),
}


@dataclass(frozen=True)
class NLPAnalysisResult:
    """Output produced by analyzing extracted PDF text."""

    summary: str
    keywords: list[str]
    topics: list[str]
    status: str


def _tokenize_words(text: str) -> list[str]:
    """Extract lowercase alphabetic/alphanumeric tokens excluding stopwords."""
    raw_tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{1,}", text.lower())
    return [
        token
        for token in raw_tokens
        if token not in STOPWORDS and len(token) >= 3 and not token.isdigit()
    ]


def _split_sentences(text: str) -> list[str]:
    """Split document text into clean candidate sentences."""
    # Convert line breaks after headings or bullets into sentence breaks
    normalized = re.sub(r"\n+", ". ", text)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    raw_sentences = re.split(r"(?<=[.!?])\s+", normalized)

    sentences: list[str] = []
    for sentence in raw_sentences:
        cleaned = sentence.strip(" -•*\t")
        if len(cleaned) >= 20:
            sentences.append(cleaned)
    return sentences


def generate_summary(text: str, max_sentences: int = 3, max_chars: int = 750) -> str:
    """Build an extractive summary by picking the highest-scoring sentences in order."""
    sentences = _split_sentences(text)
    if not sentences:
        snippet = re.sub(r"\s+", " ", text).strip()
        return snippet[:max_chars]

    if len(sentences) <= max_sentences:
        joined = " ".join(sentences)
        return joined[:max_chars].strip()

    all_tokens = _tokenize_words(text)
    if not all_tokens:
        return " ".join(sentences[:max_sentences])[:max_chars].strip()

    word_counts = Counter(all_tokens)
    max_freq = max(word_counts.values())
    word_weights = {word: count / max_freq for word, count in word_counts.items()}

    scored_sentences: list[tuple[int, float, str]] = []
    total_sentences = len(sentences)

    for idx, sentence in enumerate(sentences):
        tokens = _tokenize_words(sentence)
        if not tokens:
            continue

        # Average top token weights so long run-on sentences do not unfairly dominate
        token_score = sum(word_weights.get(tok, 0.0) for tok in tokens) / math.sqrt(len(tokens))
        # Slight boost for opening sentences (often abstract / overview)
        position_bonus = 0.15 * (1.0 - (idx / max(total_sentences, 1)))
        scored_sentences.append((idx, token_score + position_bonus, sentence))

    if not scored_sentences:
        return " ".join(sentences[:max_sentences])[:max_chars].strip()

    top_selected = sorted(scored_sentences, key=lambda item: item[1], reverse=True)[:max_sentences]
    # Restore original reading order
    ordered = sorted(top_selected, key=lambda item: item[0])

    chosen: list[str] = []
    current_len = 0
    for _, _, sentence in ordered:
        extra_len = len(sentence) + (1 if chosen else 0)
        if chosen and current_len + extra_len > max_chars:
            break
        chosen.append(sentence)
        current_len += extra_len

    return " ".join(chosen).strip()


def extract_keywords(text: str, file_name: str = "", top_k: int = 8) -> list[str]:
    """Extract top single keywords and 2-word phrases using frequency scoring."""
    combined_text = f"{file_name.replace('_', ' ').replace('-', ' ')} {text}".strip()
    tokens = _tokenize_words(combined_text)
    if not tokens:
        return []

    unigram_counts = Counter(tokens)

    # Count meaningful 2-word adjacent phrases (bigrams)
    bigram_counts: Counter[str] = Counter()
    for first, second in zip(tokens, tokens[1:]):
        if first != second:
            bigram_counts[f"{first} {second}"] += 1

    candidates: list[tuple[str, float]] = []
    for phrase, count in bigram_counts.items():
        if count >= 2:
            # Slightly reward multi-word phrases because they carry richer meaning
            candidates.append((phrase, count * 1.6))

    for word, count in unigram_counts.items():
        candidates.append((word, float(count)))

    candidates.sort(key=lambda item: (-item[1], item[0]))

    keywords: list[str] = []
    seen_words: set[str] = set()
    for term, _score in candidates:
        if term in seen_words:
            continue
        # Skip single words already covered prominently by a selected bigram
        if " " not in term and any(term in kw.split() for kw in keywords):
            continue
        keywords.append(term)
        seen_words.add(term)
        if len(keywords) >= top_k:
            break

    return keywords


def identify_topics(
    text: str,
    keywords: list[str],
    file_name: str = "",
    max_topics: int = 4,
) -> list[str]:
    """Identify high-level topics matching the document's content and keywords."""
    haystack = f"{file_name.replace('_', ' ')} {' '.join(keywords)} {text}".lower()

    topic_scores: list[tuple[str, int]] = []
    for topic, indicators in TOPIC_RULES.items():
        hits = 0
        for term in indicators:
            pattern = rf"\b{re.escape(term)}\b"
            matches = len(re.findall(pattern, haystack))
            if matches > 0:
                hits += min(matches, 3)
        if hits >= 2:
            topic_scores.append((topic, hits))

    topic_scores.sort(key=lambda item: (-item[1], item[0]))
    topics = [topic for topic, _score in topic_scores[:max_topics]]

    # Fallback: turn top keywords into readable topic tags when niche subjects appear
    if not topics and keywords:
        for kw in keywords[:max_topics]:
            topics.append(kw.title())

    return topics or ["General Document"]


def analyze_text(text: str, file_name: str = "") -> NLPAnalysisResult:
    """Run full summary, keyword, and topic extraction on extracted PDF text."""
    cleaned = (text or "").strip()
    if len(cleaned) < MIN_EXTRACTABLE_TEXT_CHARS:
        return NLPAnalysisResult(
            summary=(
                "Not enough extractable text was found in this PDF "
                "(it may be scanned images or mostly blank)."
            ),
            keywords=[],
            topics=["Low Text / Scanned PDF"],
            status="low_text",
        )

    summary = generate_summary(cleaned)
    keywords = extract_keywords(cleaned, file_name=file_name, top_k=8)
    topics = identify_topics(cleaned, keywords=keywords, file_name=file_name, max_topics=4)

    return NLPAnalysisResult(
        summary=summary,
        keywords=keywords,
        topics=topics,
        status="processed",
    )
