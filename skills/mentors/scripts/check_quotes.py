#!/usr/bin/python3
"""Check that every quotation in a skill folder is word for word in a folder of fetched text.

A quotation is a span between double quotes on one line with at least N words (default 5).
Standard library only; reads files, writes nothing, makes no network call.
"""
import os
import re
import sys

USAGE = "usage: check_quotes.py <skill folder> --text <folder of fetched text> [--min-words N] [--where]"
APART = "the text folder and the skill folder must be apart: neither may contain the other"
ODD = "odd number of quote marks on this line, so its quotations cannot be paired"

_NORM_TABLE = {
    0x2018: "'", 0x2019: "'", 0x201B: "'",
    0x201C: '"', 0x201D: '"', 0x201F: '"',
    0x2010: "-", 0x2011: "-", 0x2012: "-", 0x2013: "-", 0x2014: "-", 0x2015: "-",
    ord("*"): None, ord("_"): None,
}
WORD_RE = re.compile(r"(?:[^\W_]|')+")
RUN_RE = re.compile(r"`+")
QUOTE_MARKS = '"\u201c\u201d'
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def normalise(s):
    """Fold case, straighten quotes, one dash kind, drop * and _, one space between words."""
    s = s.casefold().translate(_NORM_TABLE)
    return re.sub(r"\s+", " ", s).strip()


def alnum_tokens(s):
    return [t for t in s.split() if re.search(r"[^\W_]", t)]


def strip_code_spans(line):
    """Remove code spans: a run of n backticks up to the next run of exactly n. An unclosed run stays."""
    runs = [m.span() for m in RUN_RE.finditer(line)]
    out, pos, k = [], 0, 0
    while k < len(runs):
        n = runs[k][1] - runs[k][0]
        j = next((j for j in range(k + 1, len(runs)) if runs[j][1] - runs[j][0] == n), None)
        if j is None:
            k += 1
            continue
        out.append(line[pos:runs[k][0]])
        pos, k = runs[j][1], j + 1
    out.append(line[pos:])
    return "".join(out)


def quotation_spans(s, min_words):
    """Quotations of a line already stripped of code spans: (start, end, content)."""
    marks = [i for i, c in enumerate(s) if c in QUOTE_MARKS]
    out = []
    for k in range(0, len(marks) - 1, 2):
        a, b = marks[k], marks[k + 1]
        content = s[a + 1:b]
        if len(alnum_tokens(content)) >= min_words:
            out.append((a, b, content))
    return out


def _whole_word_in(needle, text):
    """True when `needle` occurs in `text` and the match does not begin or end partway through a word."""
    if not needle:
        return True
    start = text.find(needle)
    while start != -1:
        end = start + len(needle)
        cut_front = _joins_word(text, start - 1, -1) and WORD_RE.fullmatch(needle[0])
        cut_back = _joins_word(text, end, 1) and WORD_RE.fullmatch(needle[-1])
        if not cut_front and not cut_back:
            return True
        start = text.find(needle, start + 1)
    return False


def _joins_word(text, i, step):
    """True when text[i] is a letter or digit, or an apostrophe inside a word.

    An apostrophe at the edge of a quotation (a source that wraps the words in single quotes,
    or a plural possessive such as workers') belongs to no word."""
    if i < 0 or i >= len(text):
        return False
    c = text[i]
    if c == "'":
        j = i + step
        return 0 <= j < len(text) and WORD_RE.fullmatch(text[j]) is not None and text[j] != "'"
    return WORD_RE.fullmatch(c) is not None


def read(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8", errors="replace")


def walk_files(folder, suffix=""):
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(root, name)
            if name.endswith(suffix) and os.path.isfile(path):
                yield path


def quotation_lines(text, min_words):
    """Yield (line number, content) of every quotation outside fenced code blocks.

    A line holding an odd number of quote marks yields (line number, None) first."""
    fence = None
    for n, line in enumerate(re.split(r"\r\n|\r|\n", text), 1):
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            continue
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            continue
        bare = strip_code_spans(line)
        if sum(c in QUOTE_MARKS for c in bare) % 2:
            yield n, None
        for _a, _b, content in quotation_spans(bare, min_words):
            yield n, content


def parse(argv):
    """Return (skill folder, text folder, min words, where) or None for a usage error."""
    skill, text, min_words, i = None, None, 5, 0
    seen_text = seen_min = where = False
    while i < len(argv):
        a = argv[i]
        if a == "--where":
            if where:
                return None
            where, i = True, i + 1
        elif a in ("--text", "--min-words"):
            if i + 1 >= len(argv):
                return None
            value, i = argv[i + 1], i + 2
            if a == "--text":
                if seen_text:
                    return None
                text, seen_text = value, True
            else:
                if seen_min or not re.fullmatch(r"[0-9]+", value) or int(value) < 1:
                    return None
                min_words, seen_min = int(value), True
        elif a.startswith("--") or skill is not None:
            return None
        else:
            skill, i = a, i + 1
    if skill is None or text is None or not os.path.isdir(skill) or not os.path.isdir(text):
        return None
    return skill, text, min_words, where


def main(argv):
    args = parse(argv)
    if args is None:
        print(USAGE, file=sys.stderr)
        return 2
    skill, text_dir, min_words, where = args
    a, b = os.path.realpath(skill), os.path.realpath(text_dir)
    if os.path.commonpath([a, b]) in (a, b):
        print(USAGE + "\n" + APART, file=sys.stderr)
        return 2
    sources = []
    for path in walk_files(text_dir):
        try:
            sources.append((os.path.relpath(path, text_dir), normalise(read(path))))
        except OSError:
            pass  # an unreadable source can only make a quotation "not found"
    total = missing = odd = 0
    for path in walk_files(skill, ".md"):
        rel = os.path.relpath(path, skill)
        try:
            body = read(path)
        except OSError as err:
            print("%s: cannot read the skill file (%s)" % (rel, err.strerror), file=sys.stderr)
            return 2
        for n, content in quotation_lines(body, min_words):
            if content is None:
                odd += 1
                print("%s:%d: %s" % (rel, n, ODD))
                continue
            total += 1
            needle = normalise(content)
            hits = [name for name, s in sources if _whole_word_in(needle, s)]
            if not hits:
                missing += 1
                print('%s:%d: not found word for word in the fetched text: "%s"' % (rel, n, content[:60]))
            elif where:
                more = " (+%d more)" % (len(hits) - 1) if len(hits) > 1 else ""
                print("%s:%d: found in %s%s" % (rel, n, hits[0], more))
    if missing or odd:
        tail = ", %d lines with an unpaired quote mark" % odd if odd else ""
        print("FAIL: %d of %d quotations not found%s" % (missing, total, tail))
        return 1
    print("OK: %d quotations checked, 0 not found" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
