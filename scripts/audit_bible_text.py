#!/usr/bin/env python3
"""Compare numbered BibleCards verses against the original cmn-cu89s USFM archive.

Usage:
  python3 scripts/audit_bible_text.py --usfm cmn-cu89s_usfm.zip \
      --bible public/data/bible-cards.json --report audit.json
  # Optional: --repair-out candidate.json (only suffix omissions, no in-place edits)
The parser deliberately excludes footnotes, cross-references and unnumbered
headers/speaker labels; it keeps inline added words, proper names, Selah, and
all verse continuation text, including across blank/paragraph markers.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

LINE = re.compile(r"^\\([a-z0-9]+)\b\s*(.*)$")
VERSE = re.compile(r"^(\d+(?:-\d+)?)\s+(.*)$")
CONTINUATION = {"q1", "p", "m"}
NONVERSE = {"b", "r", "d", "sp", "s2", "ms1", "h", "toc1", "toc2", "toc3", "mt1"}


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_blob_id(path):
    raw = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def visible(text):
    text = re.sub(r"\\f\s.*?\\f\*", "", text, flags=re.S)
    text = re.sub(r"\\\+?(?:pn|add|qs)\*", "", text)
    text = re.sub(r"\\\+?(?:pn|add|qs)\s+", "", text)
    if "\\" in text:
        raise ValueError("Unhandled inline USFM marker: " + repr(text))
    return re.sub(r"\s+", " ", text).strip()


def comparable(text):
    # Ignore whitespace alone, not punctuation, variant characters, spelling, or order.
    return re.sub(r"\s+", "", text)


def load_source(path):
    rows = {}
    coordinates = {}
    books = []
    chapters = set()
    heading_counts = collections.Counter()
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if n.endswith(".usfm"))
        if len(names) != 66:
            raise ValueError(f"Expected 66 USFM books; found {len(names)}")
        for name in names:
            data = z.read(name).decode("utf-8-sig")
            book = chapter = key = None
            # First parse: line events. Do not flush a verse when a paragraph or blank
            # marker is encountered; only another verse/chapter/book ends the verse.
            raw = {}
            for line_no, line in enumerate(data.splitlines(), 1):
                if not line.strip():
                    continue
                m = LINE.fullmatch(line)
                if not m:
                    raise ValueError((name, line_no, "unrecognized line"))
                tag, payload = m.groups()
                if tag == "id":
                    book = payload.split()[0]
                    books.append(book)
                    key = None
                elif tag == "c":
                    chapter = int(payload.strip())
                    chapters.add((book, chapter))
                    key = None
                elif tag == "v":
                    match = VERSE.fullmatch(payload)
                    if not match:
                        raise ValueError((name, line_no, "bad verse label"))
                    label, content = match.groups()
                    key = (book, chapter, label)
                    if key in rows or key in raw:
                        raise ValueError(("duplicate source verse", key))
                    raw[key] = [content]
                    coordinates[key] = {"file": name, "line": line_no}
                elif tag in CONTINUATION:
                    if payload.strip():
                        if key is None:
                            raise ValueError((name, line_no, "orphan continuation"))
                        raw[key].append(payload)
                elif tag in NONVERSE:
                    heading_counts[tag] += 1
                else:
                    raise ValueError((name, line_no, "unrecognized marker", tag))
            line_rows = {k: visible(" ".join(v)) for k, v in raw.items()}
            # Second parse: entire chapter/verse spans, independently locating the
            # next verse marker rather than relying on the event-state machine.
            span_rows = {}
            for c in re.finditer(r"(?ms)^\\c\s+(\d+)[^\n]*\n(.*?)(?=^\\c\s+|\Z)", data):
                ch, body = int(c[1]), c[2]
                for v in re.finditer(r"(?ms)^\\v\s+(\d+(?:-\d+)?)\s+([^\n]*)(.*?)(?=^\\v\s+|\Z)", body):
                    label, head, tail = v.groups()
                    continuation = re.findall(r"(?m)^\\(?:q1|p|m)(?:[ \t]+([^\n]*))?$", tail)
                    span_rows[(book, ch, label)] = visible(" ".join([head] + continuation))
            # Both routes must agree exactly after the same marker-cleaning policy.
            if list(line_rows.items()) != list(span_rows.items()):
                bad = [k for k in set(line_rows) | set(span_rows) if line_rows.get(k) != span_rows.get(k)]
                raise ValueError((name, "independent extraction disagreement", bad[:10]))
            rows.update(line_rows)
    if len(set(books)) != 66:
        raise ValueError("Duplicate source book codes")
    return rows, coordinates, books, chapters, dict(heading_counts)


def inspect_database(bible):
    codes = [b[0] for b in bible["books"]]
    result = {}
    sequence = []
    duplicates = []
    for card_id, card in enumerate(bible["cards"]):
        book = codes[card[0]]
        for row_index, (label, txt) in enumerate(card[7]):
            key = (book, card[1], label)
            if key in result:
                duplicates.append(key)
            result[key] = (card_id, row_index, txt)
            sequence.append(key)
    return result, sequence, duplicates


def analyze(bible, source, positions, source_books, chapters):
    db, sequence, duplicates = inspect_database(bible)
    missing = sorted(set(source) - set(db))
    extra = sorted(set(db) - set(source))
    exact = whitespace = 0
    differences = []
    for key, expected in source.items():
        if key not in db:
            continue
        card, row, actual = db[key]
        a, e = comparable(actual), comparable(expected)
        if actual == expected:
            exact += 1
        elif a == e:
            whitespace += 1
        else:
            kind = "missing_suffix" if a and e.startswith(a) else "other_text_difference"
            differences.append({
                "book": key[0], "chapter": key[1], "verseLabel": key[2],
                "cardId": card, "rowIndex": row, "kind": kind,
                "oldText": actual, "sourceText": expected,
                "missingNonWhitespaceCharacters": len(e) - len(a) if kind == "missing_suffix" else None,
                "sourceLocation": positions[key],
            })
    summary = {
        "sourceBooks": len(source_books), "databaseBooks": len(bible["books"]),
        "sourceChapters": len(chapters), "databaseChapters": len({(k[0], k[1]) for k in db}),
        "sourceRows": len(source), "databaseRows": len(sequence),
        "sourceNumberedVersePositions": sum(int(k[2].split("-")[-1]) - int(k[2].split("-")[0]) + 1 for k in source),
        "cards": len(bible["cards"]), "exactTextRows": exact,
        "whitespaceOnlyRows": whitespace, "nonWhitespaceDifferenceRows": len(differences),
        "missingRows": missing, "extraRows": extra, "duplicateRows": duplicates,
        "bookOrderMatches": [b[0] for b in bible["books"]] == source_books,
        "verseOrderMatches": list(source) == sequence,
        "affectedBooks": len({x["book"] for x in differences}),
        "affectedCards": len({x["cardId"] for x in differences}),
        "kindCounts": dict(collections.Counter(x["kind"] for x in differences)),
        "missingCharactersExcludingWhitespace": sum(x["missingNonWhitespaceCharacters"] or 0 for x in differences),
        "byBook": dict(collections.Counter(x["book"] for x in differences)),
    }
    return summary, differences


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--usfm", type=pathlib.Path, required=True)
    ap.add_argument("--bible", type=pathlib.Path, required=True)
    ap.add_argument("--report", type=pathlib.Path, required=True)
    ap.add_argument("--repair-out", type=pathlib.Path)
    args = ap.parse_args()
    source, positions, books, chapters, headings = load_source(args.usfm)
    original = json.loads(args.bible.read_text(encoding="utf-8"))
    summary, differences = analyze(original, source, positions, books, chapters)
    report = {
        "schemaVersion": 1,
        "sourceArchive": args.usfm.name,
        "sourceArchiveSha256": sha256(args.usfm),
        "originalBibleGitBlobSha": git_blob_id(args.bible),
        "scope": "Numbered source verse text, including combined verse labels. Excludes unnumbered headings, speaker labels, cross-references, footnotes and presentation whitespace.",
        "independentParserAgreement": True,
        "nonverseMarkerCounts": headings,
        "before": summary,
        "differences": differences,
    }
    if args.repair_out:
        if args.repair_out.resolve() == args.bible.resolve():
            raise ValueError("Never repair in place")
        if any(summary[k] for k in ("missingRows", "extraRows", "duplicateRows")) or not summary["verseOrderMatches"] or not summary["bookOrderMatches"]:
            raise ValueError("Unsafe repair: verse identity/order mismatch")
        if any(d["kind"] != "missing_suffix" for d in differences):
            raise ValueError("Unsafe automatic repair: non-suffix text differences")
        # Re-read and alter only the affected text field, preserving all other data.
        fixed = json.loads(args.bible.read_text(encoding="utf-8"))
        for d in differences:
            row = fixed["cards"][d["cardId"]][7][d["rowIndex"]]
            assert row == [d["verseLabel"], d["oldText"]]
            row[1] = d["sourceText"]
        restored = json.loads(json.dumps(fixed, ensure_ascii=False))
        for d in differences:
            restored["cards"][d["cardId"]][7][d["rowIndex"]][1] = d["oldText"]
        if restored != original:
            raise ValueError("Unexpected structural change")
        after, unresolved = analyze(fixed, source, positions, books, chapters)
        if unresolved or not after["verseOrderMatches"] or not after["bookOrderMatches"]:
            raise ValueError("Repair did not reach exact non-whitespace agreement")
        args.repair_out.parent.mkdir(parents=True, exist_ok=True)
        args.repair_out.write_text(json.dumps(fixed, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        report.update({
            "repair": {"changedRows": len(differences), "cardIdsAndRowIndicesPreserved": True,
                       "unchangedOtherFields": True, "candidateGitBlobSha": git_blob_id(args.repair_out)},
            "after": after,
        })
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "differences"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
