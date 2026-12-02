"""Find a quote in the lines of a norm document and compare the numbers of two texts. Plain functions, no model calls.

  locate    where a quote is in a list of lines: wrong line numbers and whitespace/Markdown differences are
            repaired, and the returned quote is verbatim text of the norm document
  find      the same for one text
  numbers   the numbers in a text, normalised so that '6 800' == '6800' and '2,0' == '2'
  missing_numbers   the numbers of a statement that are in none of its quotes (a wrong number must not pass)
  widen     a quote that lacks such a number, widened to the full cited lines when the number is there

The functions take strings and lists of lines (1-based, inclusive ranges) and never read files, so the caller
keeps its own storage and line numbering.
"""

import re
from difflib import SequenceMatcher

NUMBER = re.compile(r'\d+(?:[.,]\d+)*')

# Thousands groups: '6 800' == '6800', '1 234 567' == '1234567'. The first group must start a number (1-3 digits
# not glued to a letter or digit), so 'm2 102' (unit + next table cell) stays two numbers.
DIGIT_GROUPS = re.compile(r'(?<![\w.,])\d{1,3}(?:[   ]\d{3})+(?![\d])')


def join_digit_groups(text: str) -> str:
    return DIGIT_GROUPS.sub(lambda m: re.sub(r'[   ]', '', m.group(0)), text)


def numbers(text: str) -> set[str]:
    """Numbers in a text; '6 800' == '6800', '2,0' == '2.0' == '2', '7.00' / '7:00' (time) == '7'."""
    text = re.sub(r'(?<=\d):(?=\d{2}\b)', '.', join_digit_groups(text))
    return {re.sub(r'[.,]0+$', '', n).replace(',', '.') for n in NUMBER.findall(text)}


def _normalized(text: str) -> tuple[str, list[int]]:
    """Text without Markdown emphasis/table pipes, dashes unified, whitespace collapsed; plus index map to the original."""
    out, index, space = [], [], False
    for i, ch in enumerate(text):
        if ch in '*|`':
            ch = ' '
        if ch in '–—':
            ch = '-'
        if ch.isspace():
            if space or not out:
                continue
            ch, space = ' ', True
        else:
            space = False
        out.append(ch)
        index.append(i)
    return ''.join(out).rstrip(), index


def find(quote: str, text: str, fuzzy: bool = False) -> str | None:
    """Exact substring of text that matches quote up to whitespace/Markdown differences, or None.
    With fuzzy=True a near-verbatim quote (>= 90 % similar, >= 25 characters) is accepted and the
    span of the norm document is returned instead, so the stored quote is always verbatim text of the norm document."""
    if quote in text:
        return quote
    q, _ = _normalized(quote)
    q = q.strip()
    if len(q) < 3:
        return None
    n, index = _normalized(text)
    pos = n.find(q)
    if pos >= 0:
        return text[index[pos] : index[pos + len(q) - 1] + 1]
    if not fuzzy or len(q) < 25 or len(n) < len(q):
        return None
    best, best_pos = 0.0, -1
    step = max(1, len(q) // 8)
    for start in range(0, len(n) - len(q) + 1, step):
        r = SequenceMatcher(None, q, n[start : start + len(q)], autojunk=False).ratio()
        if r > best:
            best, best_pos = r, start
    if best < 0.9:
        return None
    lo = max(0, best_pos - step)  # refine around the best window
    for start in range(lo, min(len(n) - len(q), best_pos + step) + 1):
        r = SequenceMatcher(None, q, n[start : start + len(q)], autojunk=False).ratio()
        if r > best:
            best, best_pos = r, start
    return text[index[best_pos] : index[best_pos + len(q) - 1] + 1].strip()


def locate(quote: str, lines: list[str], start: int, end: int) -> tuple[int, int, str] | None:
    """(start, end, exact_quote) for the quote: in the given lines, nearby, or anywhere in the file.
    Repairs wrong line numbers and whitespace/Markdown differences; the returned quote is verbatim text of the norm document."""
    if not quote:
        return None
    windows = [
        (max(start, 1), end, False),
        (max(start - 30, 1), min(end + 30, len(lines)), False),
        (1, len(lines), False),
        (max(start - 5, 1), min(end + 5, len(lines)), True),
    ]
    for a, b, fuzzy in windows:
        text = '\n'.join(lines[a - 1 : b])
        exact = find(quote, text, fuzzy)
        if exact is None:
            continue
        offset = text.find(exact)
        first = a + text.count('\n', 0, offset)
        return first, first + exact.count('\n'), exact
    return None


def missing_numbers(text: str, quotes: list[str], *, ignore: re.Pattern | None = None) -> list[str]:
    """Numbers of `text` that are in none of the `quotes`, sorted: a statement may only give numbers its quotes
    give. `ignore`: a pattern for parts of the text whose numbers are not facts (e.g. references to chapters,
    "see 3.2"); what it matches is left out before the numbers are read."""
    if ignore is not None:
        text = ignore.sub(' ', text)
    return sorted(numbers(text) - numbers(' '.join(quotes)))


def widen(quote: str, lines: list[str], start: int, end: int, wanted: set[str], *, max_lines: int = 40) -> str | None:
    """The full text of lines start..end (1-based, inclusive) when it gives at least one of the `wanted` numbers
    that the quote lacks: still verbatim text of the norm document. None when it does not help, when the lines are the quote
    already, or when the range is longer than `max_lines` (never widen a quote to a whole document)."""
    if end - start > max_lines:
        return None
    full = '\n'.join(lines[max(start, 1) - 1 : end]).strip()
    if full and full != quote and numbers(full) & set(wanted):
        return full
    return None
