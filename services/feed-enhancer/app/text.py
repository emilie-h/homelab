"""Pure text helpers (no I/O), covered by tests/test_text.py."""
import html
import re

TAG_RE = re.compile(r"^\s*(\[[^\]]{1,40}\])\s*(.*)$", re.S)
IMG_RE = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.I)
# Blogger thumbnail size segments such as /s72-c/ or /s72-w640-h497-c/
THUMB_SIZE_RE = re.compile(r"/s72(?:-[\w-]*?)?-c/")

TITLE_MAX = 200
SUMMARY_MAX = 300


def clean_html(raw):
    """HTML to plain text: drop scripts and styles, strip tags, unescape, collapse spaces."""
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw or "", flags=re.S | re.I)
    raw = re.sub(r"<br\s*/?>|</(p|div|li|h\d)>", ". ", raw, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"(\.\s*){2,}", ". ", text).strip(" .")


def split_tag(title):
    """'[News] SOME TITLE' -> ('[News]', 'SOME TITLE'); no tag -> ('', title)."""
    match = TAG_RE.match(title or "")
    if not match:
        return "", (title or "").strip()
    return match.group(1), match.group(2).strip()


def is_shouting(text):
    """True when most letters are upper case (ignores short strings)."""
    letters = [c for c in text or "" if c.isalpha()]
    if len(letters) < 8:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.7


def pick_image(description_html, thumbnail_url=""):
    """First full-size <img> in the description, else the thumbnail upsized, else ''."""
    for src in IMG_RE.findall(description_html or ""):
        if src.startswith("http") and not THUMB_SIZE_RE.search(src):
            return html.unescape(src)
    if thumbnail_url:
        return THUMB_SIZE_RE.sub("/s1600/", thumbnail_url)
    return ""


def truncate(text, limit):
    """Cut at a word boundary and add an ellipsis when longer than limit."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + "…"


def sentence_case(text):
    """Code-only caps fix used as fallback: lower case, then capitalise each sentence start."""
    text = (text or "").strip().lower()
    return re.sub(r"(^|[.!?…]\s+|^[\"'“‘]+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)


def first_sentences(text, limit=SUMMARY_MAX):
    """Up to two sentences from text, within limit."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return truncate(" ".join(parts[:2]), limit)


def fallback(title_rest, text):
    """Rewrite without the model: fix caps in the title, take the first sentences as summary."""
    title = sentence_case(title_rest) if is_shouting(title_rest) else title_rest
    return {"title": truncate(title, TITLE_MAX), "summary": first_sentences(text)}


def validate(result, tag=""):
    """Check and normalise model output {"title", "summary"}; raise ValueError if unusable."""
    if not isinstance(result, dict):
        raise ValueError("not an object")
    title = str(result.get("title") or "").strip().strip("\"'“”").strip()
    summary = str(result.get("summary") or "").strip()
    if tag and title.lower().startswith(tag.lower()):
        title = title[len(tag):].strip()
    if len(title) < 3:
        raise ValueError("title too short")
    if is_shouting(title):
        raise ValueError("title still in capitals")
    if len(summary) < 20:
        raise ValueError("summary too short")
    return {"title": truncate(title, TITLE_MAX), "summary": truncate(summary, SUMMARY_MAX)}


def full_title(tag, title, keep_tag=True):
    return f"{tag} {title}".strip() if keep_tag and tag else title
