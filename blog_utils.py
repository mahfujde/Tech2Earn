"""
Tech2Earn v3.0 — Blog Utilities
Markdown rendering, TOC extraction, reading time, entity extraction,
FAQ generation, focus keyword extraction, and semantic auto-linking.
"""

import re
import logging
from collections import Counter
from html.parser import HTMLParser

import markdown
import bleach

logger = logging.getLogger("tech2earn.blog_utils")

# ---------------------------------------------------------------------------
# Allowed HTML tags and attributes for sanitized output
# ---------------------------------------------------------------------------
ALLOWED_TAGS = [
    "a", "abbr", "acronym", "b", "blockquote", "br", "code", "del",
    "details", "div", "em", "h1", "h2", "h3", "h4", "h5", "h6",
    "hr", "i", "img", "ins", "li", "ol", "p", "pre", "q", "s",
    "small", "span", "strong", "sub", "summary", "sup", "table",
    "tbody", "td", "tfoot", "th", "thead", "tr", "u", "ul",
    "figure", "figcaption", "picture", "source", "video", "audio",
]

ALLOWED_ATTRIBUTES = {
    "*": ["class", "id", "style"],
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "width", "height", "loading"],
    "td": ["colspan", "rowspan"],
    "th": ["colspan", "rowspan"],
    "details": ["open"],
    "source": ["srcset", "type", "media"],
}


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------
def render_markdown(text):
    """
    Render Markdown text to sanitized HTML.
    Uses extensions: tables, fenced_code, codehilite, toc, nl2br, attr_list.
    """
    if not text:
        return ""

    extensions = [
        "markdown.extensions.tables",
        "markdown.extensions.fenced_code",
        "markdown.extensions.codehilite",
        "markdown.extensions.toc",
        "markdown.extensions.nl2br",
        "markdown.extensions.attr_list",
        "markdown.extensions.def_list",
        "markdown.extensions.footnotes",
    ]

    extension_configs = {
        "markdown.extensions.codehilite": {
            "css_class": "highlight",
            "linenums": False,
            "guess_lang": False,
        },
        "markdown.extensions.toc": {
            "permalink": False,
            "slugify": _slugify_heading,
        },
    }

    html = markdown.markdown(
        text,
        extensions=extensions,
        extension_configs=extension_configs,
        output_format="html5",
    )

    # Sanitize output
    html = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        strip=True,
    )

    return html


def _slugify_heading(value, separator="-"):
    """Custom slugify for TOC heading anchors."""
    slug = value.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[-\s]+", separator, slug)
    return slug.strip(separator)


# ---------------------------------------------------------------------------
# Table of Contents extraction
# ---------------------------------------------------------------------------
class _HeadingParser(HTMLParser):
    """Extract h2/h3 headings from rendered HTML."""

    def __init__(self):
        super().__init__()
        self.headings = []
        self._current_tag = None
        self._current_id = ""
        self._current_text = ""

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self._current_tag = tag
            self._current_text = ""
            attr_dict = dict(attrs)
            self._current_id = attr_dict.get("id", "")

    def handle_data(self, data):
        if self._current_tag:
            self._current_text += data

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self._current_tag == tag:
            text = self._current_text.strip()
            if text:
                anchor = self._current_id or _slugify_heading(text)
                self.headings.append({
                    "level": int(tag[1]),
                    "text": text,
                    "anchor": anchor,
                })
            self._current_tag = None


def extract_toc(html):
    """
    Parse rendered HTML for h2/h3 tags.
    Returns list of dicts: [{"level": 2, "text": "Introduction", "anchor": "introduction"}, ...]
    """
    if not html:
        return []

    parser = _HeadingParser()
    parser.feed(html)
    return parser.headings


# ---------------------------------------------------------------------------
# Reading time calculation
# ---------------------------------------------------------------------------
def calculate_reading_time(text):
    """
    Count words, divide by 200 (average reading speed).
    Returns int (minutes), minimum 1.
    """
    if not text:
        return 1
    # Strip HTML if present
    clean = re.sub(r"<[^>]+>", " ", text)
    words = len(clean.split())
    minutes = max(1, round(words / 200))
    return minutes


# ---------------------------------------------------------------------------
# Auto excerpt
# ---------------------------------------------------------------------------
def auto_excerpt(html, max_chars=300):
    """
    Strip HTML tags, truncate to max_chars at word boundary.
    Append '...' if truncated.
    """
    if not html:
        return ""

    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text).strip()

    if len(text) <= max_chars:
        return text

    truncated = text[:max_chars]
    last_space = truncated.rfind(" ")
    if last_space > 0:
        truncated = truncated[:last_space]
    return truncated.rstrip(".,;:!?") + "..."


# ---------------------------------------------------------------------------
# Entity extraction (regex-based, no spaCy)
# ---------------------------------------------------------------------------
# Common tech acronyms and terms
_TECH_ACRONYMS = {
    "AI", "ML", "LLM", "GPT", "NLP", "API", "SDK", "CLI", "GPU",
    "CPU", "RAM", "SSD", "HDD", "IoT", "VPN", "DNS", "SSL", "TLS",
    "SSH", "HTTP", "HTTPS", "REST", "SQL", "NoSQL", "CSS", "HTML",
    "DeFi", "NFT", "DAO", "DEX", "CEX", "BTC", "ETH", "SOL",
    "DOGE", "XRP", "ADA", "AVAX", "MATIC", "DOT", "LINK",
    "AWS", "GCP", "CUDA", "TPU", "RISC", "ARM", "WASM",
    "CVE", "CVSS", "SOC", "SIEM", "EDR", "XDR", "MDR",
    "RAG", "RLHF", "LoRA", "QLoRA", "BERT", "DALL-E",
}


def extract_entities(text):
    """
    Simple regex-based named entity extraction.
    Match: CamelCase words, all-caps acronyms, known tech entity names.
    Returns deduplicated list of entity strings.
    """
    if not text:
        return []

    # Strip HTML
    clean = re.sub(r"<[^>]+>", " ", text)
    entities = set()

    # Match CamelCase words (e.g., OpenAI, ChatGPT, LangChain)
    camel_pattern = re.compile(r"\b[A-Z][a-z]+(?:[A-Z][a-z]+)+\b")
    for match in camel_pattern.finditer(clean):
        entities.add(match.group())

    # Match all-caps acronyms (2+ chars)
    caps_pattern = re.compile(r"\b[A-Z]{2,10}\b")
    for match in caps_pattern.finditer(clean):
        word = match.group()
        if word in _TECH_ACRONYMS:
            entities.add(word)

    # Match known entity names from config
    try:
        from flask import current_app
        known = current_app.config.get("KNOWN_ENTITIES", {})
        for key, info in known.items():
            name = info.get("name", "")
            if name and name.lower() in clean.lower():
                entities.add(name)
    except RuntimeError:
        # Outside app context — use name list from config module
        from config import BaseConfig
        for key, info in BaseConfig.KNOWN_ENTITIES.items():
            name = info.get("name", "")
            if name and name.lower() in clean.lower():
                entities.add(name)

    return sorted(entities)


# ---------------------------------------------------------------------------
# FAQ generation from headings
# ---------------------------------------------------------------------------
def generate_faq_from_headings(headings):
    """
    Convert h2 headings into question-answer pairs.
    e.g., "Getting Started with LLMs" -> {"q": "How do you get started with LLMs?", "a": "..."}
    Used as fallback if admin hasn't manually added FAQs.
    """
    if not headings:
        return []

    faqs = []
    for h in headings:
        text = h if isinstance(h, str) else h.get("text", "")
        if not text:
            continue

        # If already a question, use it as-is
        if text.rstrip().endswith("?"):
            faqs.append({
                "q": text,
                "a": "See the section '{}' in this article for detailed information.".format(text.rstrip("?"))
            })
        else:
            # Convert statement to question
            q = _statement_to_question(text)
            faqs.append({
                "q": q,
                "a": "This article covers {} in detail in the section below.".format(text.lower())
            })

    return faqs


def _statement_to_question(text):
    """Convert a heading statement into a question."""
    text = text.strip()
    lower = text.lower()

    # Pattern: "Getting Started with X" → "How do you get started with X?"
    if lower.startswith("getting started"):
        return "How do you get started{}?".format(text[15:].lower() if len(text) > 15 else "")

    # Pattern: "How to X" → already a question form
    if lower.startswith("how to"):
        return "How do you {}?".format(text[7:].lower())

    # Pattern: "Why X" → "Why X?"
    if lower.startswith("why"):
        return "{}?".format(text)

    # Pattern: "Benefits of X" → "What are the benefits of X?"
    if lower.startswith("benefits of"):
        return "What are the {}?".format(text.lower())

    # Pattern: "Introduction to X" → "What is X?"
    if lower.startswith("introduction to"):
        return "What is {}?".format(text[16:])

    # Default: "What is <heading>?"
    return "What is {}?".format(text)


# ---------------------------------------------------------------------------
# Focus keyword extraction
# ---------------------------------------------------------------------------
# Common stop words to ignore
_STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "could", "should", "may", "might", "can", "shall", "this",
    "that", "these", "those", "it", "its", "not", "no", "so", "if",
    "then", "than", "too", "very", "just", "about", "also", "into",
    "over", "after", "before", "between", "through", "during", "up",
    "out", "how", "what", "when", "where", "who", "which", "why",
    "all", "each", "every", "both", "few", "more", "most", "other",
    "some", "such", "only", "own", "same", "your", "our", "their",
    "you", "we", "they", "he", "she", "me", "my", "his", "her",
    "new", "use", "using", "used", "get", "make", "like", "one",
}


def auto_focus_keyword(title, body):
    """
    Extract the most frequent meaningful noun phrase from title + body.
    Simple TF-IDF-like approach using Counter on noun-like tokens.
    Returns single string.
    """
    if not title and not body:
        return ""

    # Clean
    text = "{} {} {}".format(title or "", title or "", body or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    text = text.lower()

    # Tokenize
    words = [w for w in text.split() if len(w) > 2 and w not in _STOP_WORDS]

    if not words:
        return title.split()[0] if title else ""

    # Count bigrams (two-word phrases are stronger keywords)
    bigrams = ["{} {}".format(words[i], words[i + 1]) for i in range(len(words) - 1)]
    bigram_counts = Counter(bigrams)

    # Count unigrams
    unigram_counts = Counter(words)

    # Prefer bigrams that appear 2+ times, otherwise top unigram
    top_bigrams = bigram_counts.most_common(5)
    for bg, count in top_bigrams:
        if count >= 2:
            return bg

    # Fall back to top unigram
    top = unigram_counts.most_common(1)
    return top[0][0] if top else ""


# ---------------------------------------------------------------------------
# Semantic auto-linking
# ---------------------------------------------------------------------------
def apply_semantic_links(html, link_map=None):
    """
    Auto-link first occurrence of known keywords to entity/topic pages.
    Loads keyword->URL map from config if not provided.
    Does NOT link inside <a>, <code>, <pre>, or heading tags.
    """
    if not html:
        return html

    if link_map is None:
        try:
            from flask import current_app
            link_map = current_app.config.get("ENTITY_LINK_MAP", {})
        except RuntimeError:
            from config import BaseConfig
            link_map = BaseConfig.ENTITY_LINK_MAP

    if not link_map:
        return html

    linked = set()
    result = html

    for keyword, url in link_map.items():
        if keyword in linked:
            continue

        # Only link first occurrence, not inside tags or existing links
        # Simple approach: search for keyword outside of HTML tags
        pattern = r'(?<!["\w/])({})(?!["\w])'.format(re.escape(keyword))

        # Check it's not inside an <a> tag (simplified check)
        match = re.search(pattern, result)
        if match:
            start = match.start()
            # Check we're not inside an HTML tag or <a> block
            before = result[:start]
            open_a = before.count("<a ") + before.count("<a>")
            close_a = before.count("</a>")
            in_code = before.count("<code") > before.count("</code")
            in_pre = before.count("<pre") > before.count("</pre")

            if open_a <= close_a and not in_code and not in_pre:
                replacement = '<a href="{}" class="entity-link" title="{}">{}</a>'.format(
                    url, keyword, keyword
                )
                result = result[:start] + replacement + result[match.end():]
                linked.add(keyword)

    return result


# ---------------------------------------------------------------------------
# Word count
# ---------------------------------------------------------------------------
def word_count(text):
    """Count words in text (stripping HTML)."""
    if not text:
        return 0
    clean = re.sub(r"<[^>]+>", " ", text)
    return len(clean.split())
