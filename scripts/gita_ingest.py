"""Parse Easwaran's Gita PDF into verse / commentary / note / glossary records.

Usage:  python gita_ingest.py your_file.pdf      -> prints a report, writes records.json
"""
import json
from pathlib import Path
import re
import sys
import unicodedata

EXPECTED = [47, 72, 43, 42, 29, 47, 30, 28, 34, 42, 55, 20, 34, 27, 20, 24, 28, 78]
WORDS = ["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
         "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen"]
SPEAKERS = {"ARJUNA", "KRISHNA", "SANJAYA", "DHRITARASHTRA"}   # add more if a warning names one
HEAD_RE = re.compile(r"^(\d{1,2}):\s+(\S.*)$")                 # "2: Self-Realization"
NOTE_CH_RE = re.compile(r"^CHAPTER ([A-Z]+)$")                 # "CHAPTER ONE"
NOTE_START_RE = re.compile(r"^(\d{1,3})(?:\s*[–-]\s*(\d{1,3}))?\s+(?=\S)")   # "42 ..." or "40–44 ..."
TERM_RE = re.compile(r"^([A-Za-z][A-Za-z'’\-]*)\s+(?=[\[“\"A-Z])")
STOP = {"the", "a", "an", "of", "in", "and", "or", "to", "for", "from", "with", "is", "as", "by", "on", "at", "it"}
JUNK_RE = None        # e.g. re.compile(r"^\d{1,3}$") to drop page-number lines


# ---------- loading ----------
def load_lines(pdf_path):
    from pypdf import PdfReader
    pages = (p.extract_text() or "" for p in PdfReader(pdf_path).pages)
    return clean("\n".join(pages)).splitlines()


def clean(text):
    text = unicodedata.normalize("NFKC", text)              # selﬂess -> selfless
    text = text.replace("\u00ad", "")
    text = re.sub(r"([a-z]),([A-Z])", r"\1, \2", text)      # "teacher,Sri" -> "teacher, Sri"
    lines = [l.strip() for l in text.splitlines()]
    return "\n".join("" if JUNK_RE and JUNK_RE.match(l) else l for l in lines)


def join(lines):
    out = ""
    for l in lines:
        out += l if out.endswith("-") else (" " + l if out else l)
    return out


# ---------- section boundaries ----------
def last_index(lines, label, before):
    for i in range(before - 1, -1, -1):
        if lines[i] == label:
            return i
    return None


def find_sections(lines):
    index_i = last_index(lines, "Index", len(lines)) or len(lines)
    gloss_i = last_index(lines, "Glossary", index_i)
    notes_i = last_index(lines, "Notes", gloss_i)
    heads, expect = {}, 1                                    # chapter -> (line, title)
    for i, l in enumerate(lines[:notes_i]):
        m = HEAD_RE.match(l)
        nxt = next((x for x in lines[i + 1:] if x), "")
        if m and int(m.group(1)) == expect and (nxt in SPEAKERS or re.match(r"1\s", nxt)):
            heads[expect] = (i, m.group(2))
            expect += 1
    comm = {k: last_index(lines, f"Chapter {WORDS[k - 1]}", heads[k][0]) for k in heads}
    return heads, comm, notes_i, gloss_i, index_i


# ---------- verses ----------
def parse_verses(ch, title, lines):
    text, speakers = "", []
    for line in lines:
        if not line:
            continue
        if line in SPEAKERS:
            speakers.append((len(text), line.title()))
        else:
            if line.isupper() and len(line) < 30 and not line[0].isdigit():
                print(f"WARNING ch {ch}: unrecognised all-caps line {line!r} (speaker?)")
            text += line + " "

    def marker(n):
        # the verse number, then (usually) a space, then any letter/quote/bracket: verses can start lowercase
        return re.compile(rf'(?:^|(?<=[\s.!?;:”"’)\]]))(?<!\d\.){n}(?![\d.])\s*(?=[A-Za-z“"‘\'(\[—])')

    starts, pos, expected = [], 0, 1
    while True:
        found = []
        for n in (expected, expected + 1, expected + 2):
            m = marker(n).search(text, pos)
            if m:
                found.append((m.start(), m.end(), n))
        if not found:
            break
        s, e, n = min(found)
        if n != expected:
            span = text[pos:s]
            hit = re.search(rf"(?<![\w.]){expected}(?![\w.])", span)
            ctx = repr(span[max(0, hit.start() - 35): hit.end() + 35]) if hit else "no standalone number in that span"
            print(f"WARNING ch {ch}: verse {expected} marker not found, jumped to {n} | context: {ctx}")
        starts.append((s, e, n))
        pos, expected = e, n + 1

    recs = []
    for idx, (s, e, n) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(text)
        speaker = "Unknown"
        for off, name in speakers:
            if off <= s:
                speaker = name
        body = text[e:end].strip()
        recs.append({
            "id": f"{ch}.{n}",
            "document": f"{speaker}: {body}",
            "metadata": {"type": "verse", "chapter": ch, "verse": n, "speaker": speaker, "title": title},
        })
    return recs


# ---------- commentary ----------
def split_paragraphs(lines, headings=False):
    """Return [("p", paragraph) | ("h", heading), ...]. Paragraph ends = short line ending a sentence."""
    lines = [l for l in lines if l]
    if not lines:
        return []
    width = sorted(len(l) for l in lines)[int(len(lines) * 0.9)]      # typical full-line width
    items, cur = [], []
    for l in lines:
        after_sentence = not cur or re.search(r'[.?!”"’)]$', cur[-1])
        is_head = (headings and after_sentence and len(l) < 0.5 * width and len(l.split()) <= 8
                   and not re.search(r'[.?!,;:”"’)]$', l))              # short, unpunctuated, follows a sentence end
        if is_head:
            if cur:
                items.append(("p", join(cur)))
                cur = []
            items.append(("h", l))
            continue
        cur.append(l)
        if re.search(r'[.?!”"’)]$', l) and len(l) < 0.75 * width:     # short line ending a sentence
            items.append(("p", join(cur)))
            cur = []
    if cur:
        items.append(("p", join(cur)))
    return items


def pack(paras, target=1200, hard=2500):
    pieces = []
    for p in paras:
        if len(p) <= hard:
            pieces.append(p)
        else:                                                         # very long paragraph: cut at sentences
            cur = ""
            for s in re.split(r"(?<=[.?!”])\s+", p):
                if cur and len(cur) + len(s) > target:
                    pieces.append(cur)
                    cur = s
                else:
                    cur = (cur + " " + s).strip()
            pieces.append(cur)
    chunks, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) > target:
            chunks.append(cur)
            cur = p
        else:
            cur = cur + "\n\n" + p if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def parse_commentary(ch, title, lines):
    body = [l for l in lines if l][2:]                                # drop "Chapter Two" + title line
    chunks = pack([t for _, t in split_paragraphs(body)])
    return [{"id": f"c{ch}-{i}", "document": c,
             "metadata": {"type": "commentary", "chapter": ch, "part": i, "title": title}}
            for i, c in enumerate(chunks, start=1)]


# ---------- introduction ----------
def parse_intro(lines):
    sections, title, cur = [], "", []
    for kind, text in split_paragraphs(lines, headings=True):
        if kind == "h":
            if cur:
                sections.append((title, cur))
            title, cur = text, []
        else:
            cur.append(text)
    if cur:
        sections.append((title, cur))
    recs, n = [], 0
    for title, paras in sections:
        for chunk in pack(paras):
            n += 1
            recs.append({"id": f"i-{n}", "document": chunk,
                         "metadata": {"type": "introduction", "part": n, "section": title}})
    return recs


# ---------- notes ----------
def parse_notes(lines):
    recs, ch, last, cur = [], 0, 0, None

    def flush():
        if cur:
            a, b = cur["a"], cur["b"]
            rid = f"n{ch}.{a}" + (f"-{b}" if b != a else "")
            recs.append({"id": rid, "document": join(cur["lines"]),
                         "metadata": {"type": "note", "chapter": ch, "verse_start": a, "verse_end": b}})

    for l in lines:
        m = NOTE_CH_RE.match(l)
        if m and m.group(1).title() in WORDS:
            flush()
            cur, ch, last = None, WORDS.index(m.group(1).title()) + 1, 0
            continue
        if not ch or not l:
            continue
        m = NOTE_START_RE.match(l)
        if m and int(m.group(1)) >= last:                              # verse numbers only go up within a chapter
            flush()
            a = int(m.group(1))
            b = int(m.group(2)) if m.group(2) else a
            cur, last = {"a": a, "b": b, "lines": [l[m.end():]]}, a
        elif cur:
            cur["lines"].append(l)
    flush()
    return recs


# ---------- glossary ----------
def longest_sorted(cands):
    keys = [t.casefold() for _, t in cands]
    best, prev = [1] * len(keys), [-1] * len(keys)
    for i in range(len(keys)):
        for j in range(i):
            if keys[j] <= keys[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    i = max(range(len(keys)), key=best.__getitem__)
    out = []
    while i != -1:
        out.append(cands[i])
        i = prev[i]
    return out[::-1]


def parse_glossary(lines):
    lines = [l for l in lines]
    cands = []
    for i, l in enumerate(lines):
        m = TERM_RE.match(l)
        if m and m.group(1).casefold() not in STOP:
            cands.append((i, m.group(1)))
    chosen = longest_sorted(cands) if cands else []                    # real terms are alphabetical
    recs, seen = [], set()
    for k, (i, term) in enumerate(chosen):
        end = chosen[k + 1][0] if k + 1 < len(chosen) else len(lines)
        definition = join([l for l in lines[i:end] if l])
        rid = f"g-{term.casefold()}"
        if rid in seen:
            rid += f"-{k}"
        seen.add(rid)
        recs.append({"id": rid, "document": definition,
                     "metadata": {"type": "glossary", "term": term}})
    return recs


# ---------- everything ----------
def build_records(lines):
    heads, comm, notes_i, gloss_i, index_i = find_sections(lines)
    recs = []
    if comm.get(1) is None:
        print("WARNING: no 'Chapter One' line found, so the introduction was skipped")
    else:
        start = last_index(lines, "Introduction", comm[1])
        if start is None:
            print("WARNING: no 'Introduction' heading found before Chapter One, so it was skipped")
        else:
            recs += parse_intro(lines[start + 1:comm[1]])
    for k in sorted(heads):
        h, title = heads[k]
        if comm[k] is None:
            print(f"WARNING ch {k}: no 'Chapter {WORDS[k-1]}' line found before its verses; commentary skipped")
        else:
            recs += parse_commentary(k, title, lines[comm[k]:h])
        nxt = comm.get(k + 1) if k + 1 in heads else notes_i
        end = nxt if nxt is not None else heads[k + 1][0]
        recs += parse_verses(k, title, lines[h + 1:end])
    recs += parse_notes(lines[notes_i + 1:gloss_i])
    recs += parse_glossary(lines[gloss_i + 1:index_i])
    return recs


def report(recs):
    from collections import Counter
    types = Counter(r["metadata"]["type"] for r in recs)
    print("records by type:", dict(types))
    ids = [r["id"] for r in recs]
    dupes = [i for i, n in Counter(ids).items() if n > 1]
    print("duplicate ids:", dupes or "none")
    per = Counter(r["metadata"]["chapter"] for r in recs if r["metadata"]["type"] == "verse")
    for ch in sorted(per):
        if ch <= 18 and per[ch] != EXPECTED[ch - 1]:
            print(f"Chapter {ch}: expected {EXPECTED[ch-1]} verses, got {per[ch]}")
    secs = [r["metadata"]["section"] for r in recs if r["metadata"]["type"] == "introduction"]
    print("introduction chunks:", len(secs), "| section headings found:", sorted(set(secs)))
    unk = [r["id"] for r in recs if r["metadata"].get("speaker") == "Unknown"]
    print("verses with no speaker:", unk[:10] or "none")
    for r in recs:
        if r["metadata"]["type"] == "commentary" and len(r["document"]) > 3000:
            print("WARNING long commentary chunk:", r["id"], len(r["document"]))


if __name__ == "__main__":
    records = build_records(load_lines(sys.argv[1]))
    report(records)
    output_path = Path(__file__).resolve().parent.parent / "data" / "processed" / "records.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    print(f"wrote {output_path}")
