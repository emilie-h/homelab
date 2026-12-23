"""Deterministic parser for game-deal feed items (no model), covered by tests/test_deals.py.

Input is the flattened item text, for example:
  "Historical low: 7,79 € 8,99 € -61% on StoreA with voucher CODE 9,00 € -61% on StoreB"
"""
import re

PRICE = r"(?:\d[\d.,]*\s?[€$£]|[€$£]\s?\d[\d.,]*)"
LOW_RE = re.compile(rf"historical\s+low:?\s*({PRICE})", re.I)
DEAL_RE = re.compile(
    rf"({PRICE})\s+-(\d{{1,3}})%\s+on\s+(.+?)(?:\s+with\s+voucher\s+(\S+))?(?=\s+{PRICE}\s+-\d{{1,3}}%|$)",
    re.I,
)
MAX_DEALS = 6


def parse_deals(title, text):
    """Return {"low", "deals": [{"price", "discount", "store", "voucher"}]} or None if no deal is found."""
    body = re.sub(r"\s+", " ", text or "").strip()
    if title and body.lower().startswith(title.lower()):
        body = body[len(title):].strip()
    low = LOW_RE.search(body)
    if low:
        body = body[:low.start()] + " " + body[low.end():]
    deals = [
        {"price": m.group(1).strip(), "discount": int(m.group(2)), "store": m.group(3).strip(),
         "voucher": m.group(4) or ""}
        for m in DEAL_RE.finditer(body.strip())
    ]
    if not deals:
        return None
    return {"low": low.group(1).strip() if low else "", "deals": deals[:MAX_DEALS]}


def _line(deal):
    voucher = f" (voucher `{deal['voucher']}`)" if deal["voucher"] else ""
    return f"**{deal['price']}** (-{deal['discount']}%) at {deal['store']}{voucher}"


def format_summary(parsed):
    """Markdown for the embed description: best deal first, then the others, then the historical low."""
    best, *others = parsed["deals"]
    lines = [f"Best: {_line(best)}"]
    lines += [f"• {_line(d)}" for d in others]
    if parsed["low"]:
        lines.append(f"Historical low: {parsed['low']}")
    return "\n".join(lines)
