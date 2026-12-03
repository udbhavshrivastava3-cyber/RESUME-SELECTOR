"""NLP preprocessing: tokenization, cleaning, stopwords, section detection."""
import re
from functools import lru_cache

from app.config.settings import settings

# --- Regex library -----------------------------------------------------------
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3}[\s.-]?\d{3,4}(?:[\s.-]?\d{2,4})?"
)
URL_RE = re.compile(r"(https?://[^\s)>]+|www\.[^\s)>]+|linkedin\.com/[^\s)>]+|github\.com/[^\s)>]+)")
NON_ALNUM = re.compile(r"[^a-z0-9\s]")
MULTISPACE = re.compile(r"\s+")

MONTHS = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*"
DATE_RANGE_RE = re.compile(
    rf"({MONTHS}\s+\d{{4}}|20\d{{2}})\s*(?:-|–|—|to|until|present|current|now)\s*({MONTHS}\s+\d{{4}}|20\d{{2}}|Present|Current|Now)?",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"(19|20)\d{2}")

SECTION_HEADERS = {
    "summary": ["summary", "objective", "profile", "about me", "professional summary", "career objective"],
    "experience": ["experience", "work experience", "professional experience", "employment history", "work history", "career history"],
    "education": ["education", "academic background", "education and training", "academics"],
    "skills": ["skills", "technical skills", "core skills", "skills and tools", "competencies", "technologies", "tech stack"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "project experience"],
    "certifications": ["certifications", "certificates", "licenses", "certifications & training"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "awards & achievements"],
    "extras": ["languages", "interests", "hobbies", "references", "publications", "volunteer"],
}


@lru_cache(maxsize=1)
def get_stopwords():
    """Load NLTK stopwords once; fall back to a built-in list offline."""
    try:
        import nltk

        for pkg in ("stopwords", "punkt", "punkt_tab"):
            try:
                nltk.data.find(f"corpora/{pkg}" if pkg == "stopwords" else f"tokenizers/{pkg}")
            except LookupError:
                try:
                    nltk.download(pkg, quiet=True, raise_on_error=True)
                except Exception:
                    pass
        from nltk.corpus import stopwords

        return set(stopwords.words("english"))
    except Exception:
        return {
            "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "at", "by",
            "for", "with", "about", "against", "between", "into", "through", "during", "before",
            "after", "above", "below", "to", "from", "up", "down", "in", "out", "on", "off",
            "over", "under", "again", "further", "once", "here", "there", "all", "any", "both",
            "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only",
            "own", "same", "so", "than", "too", "very", "can", "will", "just", "is", "are",
            "was", "were", "be", "been", "being", "have", "has", "had", "having", "do", "does",
            "did", "doing", "i", "me", "my", "we", "our", "you", "your", "he", "him", "his",
            "she", "her", "it", "its", "they", "them", "their", "this", "that", "these", "those",
            "of", "as", "s", "t", "don", "should", "now",
        }


def normalize_text(text: str) -> str:
    """Light-touch normalization that preserves structure (used before parsing)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_for_match(text: str) -> str:
    """Aggressive cleaning for keyword matching (lowercase, alphanumeric only)."""
    return MULTISPACE.sub(" ", NON_ALNUM.sub(" ", text.lower())).strip()


def tokenize(text: str) -> list:
    """NLTK word tokenization with regex fallback."""
    try:
        from nltk import word_tokenize

        if not nltk_ready():
            raise LookupError
        return word_tokenize(text)
    except Exception:
        return re.findall(r"[A-Za-z0-9]+(?:[-.'][A-Za-z0-9]+)*", text)


def nltk_ready() -> bool:
    try:
        import nltk

        nltk.data.find("tokenizers/punkt")
        return True
    except Exception:
        return False


def keywords(text: str, min_len: int = 2) -> list:
    """Lowercase word tokens minus stopwords (for keyword-overlap scoring)."""
    toks = tokenize(text.lower())
    stops = get_stopwords()
    return [t for t in toks if t.isalnum() and len(t) >= min_len and t not in stops]


def split_sections(text: str) -> dict:
    """Split resume text into known sections using header heuristics.

    Returns dict with keys summary/experience/education/skills/projects/
    certifications/achievements plus 'header' (top block) and 'other'.
    Missing sections map to ''.
    """
    sections = {"header": "", "other": ""}
    for key in SECTION_HEADERS:
        sections[key] = ""

    lines = text.split("\n")
    current = "header"
    buf = []

    def flush():
        if buf:
            sections[current] = "\n".join(buf).strip()

    for line in lines:
        stripped = line.strip().rstrip(":").strip()
        if not stripped:
            buf.append(line)
            continue
        low = stripped.lower()
        if len(stripped) <= 48 and not low.isdigit():
            matched = None
            for key, headers in SECTION_HEADERS.items():
                if any(low == h or low.startswith(h + " ") or low == h + "s" for h in headers):
                    matched = key
                    break
            if matched:
                flush()
                buf = []
                current = matched
                continue
        buf.append(line)

    flush()
    return sections
