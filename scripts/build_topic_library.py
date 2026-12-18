#!/usr/bin/env python3
"""Generate the reviewed, reference-based topic library and its research provenance.

The existing topics.json is a legacy reader format, not an input or an output.
No Bible text, full-card fallback, unapproved topic or deferred decision is emitted.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REVIEW = 'research/topics/final-review/'
INTEGRATION = 'research/topics/integration/'
AUDIT = REVIEW + 'life-circumstances-zh-completion-audit.json'
SUPPLEMENT = REVIEW + 'life-circumstances-zh-supplement-generosity-01.json'
RECHECK = 'research/text-integrity/cmn-cu89s-topic-recheck-01.json'
DIRECTORY = 'research/topics/unified-directory-v0.1.json'
BIBLE = 'public/data/bible-cards.json'
LIBRARY = 'public/data/topic-library.json'
PROVENANCE = 'research/topics/generated/topic-library-v1-provenance.json'
VERIFIED_BIBLE_BLOB = 'e141ecda73b9df7663d454e676223d609f24d6d7'
CATEGORY_LABELS = {
    'life-circumstances': '人生处境', 'relationships': '人际关系',
    'virtues': '品格与成长', 'faith': '信仰',
    'spiritual-life': '祷告与属灵生活', 'life-hope': '平安与盼望',
}
EXPECTED = {'topics': 37, 'passages': 620, 'relations': 732}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git_blob_sha(raw):
    return hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def runtime_encoded(obj):
    # Small offline download; keep the research/provenance export readable instead.
    return (json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def read_input(root, path, manifest):
    raw = (root / path).read_bytes()
    manifest[path] = {'sha256': hashlib.sha256(raw).hexdigest(), 'gitBlobSha': git_blob_sha(raw)}
    return json.loads(raw)


def row_bounds(label):
    m = re.fullmatch(r'(\d+)(?:-(\d+))?', str(label))
    require(m is not None, f'Unsupported source verse label: {label}')
    lo = int(m[1]); hi = int(m[2] or m[1])
    require(0 < lo <= hi, f'Invalid verse label: {label}')
    return lo, hi


def build_verse_index(bible):
    books = [b[0] for b in bible['books']]
    require(len(books) == len(set(books)) == 66, 'Bible book identities changed')
    require(len(bible['cards']) == 16255, 'Bible card count changed')
    index = defaultdict(list)
    for card_id, card in enumerate(bible['cards']):
        book, chapter = books[card[0]], card[1]
        for row_index, (label, text) in enumerate(card[7]):
            lo, hi = row_bounds(label)
            require(isinstance(text, str) and text.strip(), f'Empty verse: {card_id}/{row_index}')
            index[(book, chapter)].append((lo, hi, card_id, row_index))
    require(sum(map(len, index.values())) == 31021, 'Bible row count changed')
    return books, index


def expected_mapping(reference, index):
    book = reference['book']; sc, sv = reference['start']; ec, ev = reference['end']
    # The approved v1 references all use one chapter. Reject a new kind rather than
    # silently adopting a different ID or verse-boundary convention.
    require(sc == ec and 0 < sv <= ev, f'Unsupported/inverted v1 reference: {reference}')
    selected = []
    positions = set()
    for lo, hi, cid, ri in index.get((book, sc), []):
        if lo <= ev and hi >= sv:
            require(sv <= lo <= hi <= ev, f'Reference cuts an indivisible source verse row: {reference}, {lo}-{hi}')
            row_positions = set(range(lo, hi + 1))
            require(not positions.intersection(row_positions), f'Duplicate numbered verse in {reference}')
            positions.update(row_positions)
            selected.append((cid, ri))
    require(positions == set(range(sv, ev + 1)), f'Missing numbered verses: {reference}')
    require(selected and selected == sorted(selected), f'Missing or misordered verse rows: {reference}')
    slices = []
    for cid, ri in selected:
        if not slices or slices[-1]['cardId'] != cid:
            slices.append({'cardId': cid, 'rowIndices': []})
        slices[-1]['rowIndices'].append(ri)
    return {'slices': slices}


def ident(entry):
    return entry['reviewPath'], entry['topic'], entry['id']


def relation(entry):
    return entry['topic'], entry['id']


def attach(entry, path, round_number):
    return {**deepcopy(entry), 'reviewPath': path, 'round': round_number}


def get_unique(entries, round_number, topic, passage_id):
    hits = [e for e in entries if e['round'] == round_number and e['topic'] == topic and e['id'] == passage_id]
    require(len(hits) == 1, f'Expected exactly one review entry: {round_number}/{topic}/{passage_id}')
    return hits[0]


def validate_entry(entry, index):
    ref = entry['reference']; s = ref['start']; e = ref['end']
    require(entry['id'] == f"{ref['book']}.{s[0]}.{s[1]}-{e[1]}", f"Passage ID/reference mismatch: {entry['id']}")
    require(entry['decision'] in ('approved', 'reuse_approved', 'deferred'), f'Unknown review decision: {entry}')
    require(entry['zhMapping'] == expected_mapping(ref, index), f"Verse mapping mismatch: {entry['topic']}/{entry['id']}")


def prove_sources(entry, groups, pending):
    original = entry.get('originalGroups', [])
    indices = entry.get('originalGroupIndices', [])
    require([g['index'] for g in original] == indices, f"Inconsistent original group list: {entry['id']}")
    for source in original:
        group = groups[source['index']]
        require(group['topic'] == entry['topic'], 'Original topic identity changed')
        require(source['reference'] == {k: group[k] for k in ('book', 'start', 'end')}, 'Original source range changed')
        require(source['sources'] == group['sources'], 'Original source provenance changed')
    if 'pendingReferenceIndex' in entry:
        i = entry['pendingReferenceIndex']; original_pending = pending[i]
        require(0 <= i < 14 and entry['pendingSource'] == original_pending, f'Original Clarke pending source differs: {i}')
    supplementary = entry.get('originalSources', [])
    require([r['pendingReferenceIndex'] for r in supplementary] == entry.get('pendingReferenceIndices', []), 'Supplement source indices differ')
    for s in supplementary:
        i = s['pendingReferenceIndex']; p = pending[i]
        require(14 <= i < 39 and p['topic'] == entry['topic'] == 'generosity', 'Invalid supplementary source identity')
        require(s['provenance'] == p['provenance'] and s['sourceReference'] == p['reference'] and s['originalPendingReason'] == p['reason'], 'Supplement provenance differs')
        n = p['reference']['normalized']; r = s['normalizedReference']
        require(r == {'book': n['book'], 'start': n['start'], 'end': n['end'] or n['start']}, 'Supplement reference changed')
        selected = entry['reference']
        require(r['book'] == selected['book'] and selected['start'] <= r['start'] <= r['end'] <= selected['end'], 'Supplement source not covered')


def canonical_entries(root, manifest, index):
    audit = read_input(root, AUDIT, manifest)
    require(audit['status'] == 'completed_context_review_not_runtime' and audit['bibleBlobSha'] == VERIFIED_BIBLE_BLOB, 'Missing verified completion audit')
    review_entries = []
    for i in range(1, 23):
        path = REVIEW + f'life-circumstances-zh-{i:02}.json'
        review_entries.extend(attach(e, path, i) for e in read_input(root, path, manifest)['entries'])
    require(len(review_entries) == 750, 'Unexpected 22-round review entry count')
    groups = {}
    for i in range(1, 8):
        part = read_input(root, INTEGRATION + f'life-circumstances-global-{i:02}.json', manifest)
        for j, group in enumerate(part['groups'], part['offset']):
            require(j not in groups, 'Duplicate original group index')
            groups[j] = group
    overlap = read_input(root, INTEGRATION + 'life-circumstances-global-overlaps.json', manifest)
    pending = overlap['pending']
    require(set(groups) == set(range(943)) and len(pending) == 39 and len(overlap['overlaps']) == 94, 'Original inventory count changed')
    for e in review_entries:
        validate_entry(e, index)
        prove_sources(e, groups, pending)
    recheck = read_input(root, RECHECK, manifest)
    require(recheck['bibleBlobSha'] == VERIFIED_BIBLE_BLOB, 'Incorrect historical correction source')
    for o in recheck['decisionOverrides']:
        old = get_unique(review_entries, int(o['round']), o['topic'], o['id'])
        require(old['decision'] == o['previousDecision'], 'Historical correction decision does not match')
        require(old['originalGroupIndices'] == o['entry']['originalGroupIndices'], 'Historical correction groups changed')
        old.update(deepcopy(o['entry']))
        old['decisionOverridePath'] = RECHECK
    removed = set()
    for s in audit['duplicateReviewSuppressions']:
        old = get_unique(review_entries, s['round'], s['topic'], s['id'])
        keep = get_unique(review_entries, s['keep']['round'], s['topic'], s['keep']['id'])
        require(old['decision'] == keep['decision'] == 'approved', 'Suppression must refer to approved decisions')
        require(old['originalGroupIndices'] == keep['originalGroupIndices'] == s['groups'], 'Suppressed provenance differs')
        require(ident(old) not in removed, 'Duplicate suppression')
        removed.add(ident(old))
        keep.setdefault('reconciledFrom', []).append({'reviewPath': old['reviewPath'], 'id': old['id']})
    replacements = []
    for s in audit['overlappingPassageReplacements']:
        source_entries = [get_unique(review_entries, v['round'], s['topic'], v['id']) for v in s['remove']]
        require(all(e['decision'] == 'approved' and ident(e) not in removed for e in source_entries), 'Invalid replacement sources')
        require(set(s['entry']['originalGroupIndices']) == {i for e in source_entries for i in e['originalGroupIndices']}, 'Replacement group coverage differs')
        removed.update(ident(e) for e in source_entries)
        replacement = attach(s['entry'], AUDIT, 'reconciliation')
        replacement['reconciledFrom'] = [{'reviewPath': e['reviewPath'], 'id': e['id']} for e in source_entries]
        replacements.append(replacement)
    canonical = [e for e in review_entries if ident(e) not in removed] + replacements
    require(len(canonical) == 745, 'Reconciliation count differs')
    supplement = read_input(root, SUPPLEMENT, manifest)
    require(supplement['topicAdmission']['decision'] == 'approved' and supplement['bibleBlobSha'] == VERIFIED_BIBLE_BLOB, 'Generosity admission is not approved')
    canonical.extend(attach(e, SUPPLEMENT, 'generosity-supplement') for e in supplement['entries'])
    require(len(canonical) == 764, 'Combined review count differs')
    approved = []; relations = {}; group_coverage = set(); clarke = set(); generosity = []
    for entry in canonical:
        validate_entry(entry, index)
        prove_sources(entry, groups, pending)
        group_coverage.update(entry.get('originalGroupIndices', []))
        if 'pendingReferenceIndex' in entry:
            clarke.add(entry['pendingReferenceIndex'])
        generosity.extend(entry.get('pendingReferenceIndices', []))
        if entry['decision'] == 'approved':
            require(relation(entry) not in relations, f'Duplicate approved topic relation: {relation(entry)}')
            relations[relation(entry)] = entry
            approved.append(entry)
    require(group_coverage == set(range(943)) and clarke == set(range(14)) and sorted(generosity) == list(range(14, 39)), 'Candidate or pending-source coverage differs')
    require(all(p['a'] in group_coverage and p['b'] in group_coverage for p in overlap['overlaps']), 'Original overlap inventory incomplete')
    for entry in canonical:
        if entry['decision'] == 'reuse_approved':
            require(relation(entry) in relations and entry['zhMapping'] == relations[relation(entry)]['zhMapping'], 'Unresolved reused topic relation')
    require(len(approved) == EXPECTED['relations'], 'Approved relation count differs from final audit')
    require(len([e for e in canonical if e['decision'] == 'deferred']) == 26, 'Deferred review count differs')
    total_rows = sum(len(s['rowIndices']) for e in canonical for s in e['zhMapping']['slices'])
    require(total_rows == audit['afterSupplement']['canonicalRowMappings'] == 3668, 'Canonical mapping count differs from final audit')
    by_topic_book = defaultdict(list)
    for e in approved:
        by_topic_book[(e['topic'], e['reference']['book'], e['reference']['start'][0])].append(e['reference'])
    for key, refs in by_topic_book.items():
        refs.sort(key=lambda r: r['start'])
        require(all(a['end'] < b['start'] for a, b in zip(refs, refs[1:])), f'Approved same-topic overlap: {key}')
    return canonical, approved, audit


def evidence(entry):
    result = {k: entry[k] for k in ('reviewPath', 'round', 'topic', 'id', 'decision', 'reason')}
    for k in ('originalGroupIndices', 'originalGroups', 'pendingReferenceIndex', 'pendingSource', 'pendingReferenceIndices', 'originalSources', 'decisionOverridePath', 'reconciledFrom'):
        if k in entry:
            result[k] = entry[k]
    return result


def generate(root):
    manifest = {}
    bible = read_input(root, BIBLE, manifest)
    require(manifest[BIBLE]['gitBlobSha'] == VERIFIED_BIBLE_BLOB, 'Bible text blob changed; rerun source integrity audit and approve a new library version')
    books, index = build_verse_index(bible)
    canonical, approved, audit = canonical_entries(root, manifest, index)
    directory = read_input(root, DIRECTORY, manifest)
    require(len(directory['topics']) == len({t['id'] for t in directory['topics']}) == directory['counts']['topics'], 'Topic directory identities differ')
    book_order = {code: i for i, code in enumerate(books)}
    refs = {}
    mappings = {}
    by_topic = defaultdict(list)
    by_relation = defaultdict(list)
    for e in approved:
        pid = e['id']; ref = e['reference']; mapping = e['zhMapping']
        require(pid not in refs or (refs[pid] == ref and mappings[pid] == mapping), f'Shared passage identity conflict: {pid}')
        refs[pid] = ref; mappings[pid] = mapping
        by_topic[e['topic']].append(pid)
    for e in canonical:
        if e['decision'] in ('approved', 'reuse_approved'):
            by_relation[relation(e)].append(evidence(e))
    require(len(by_topic) == EXPECTED['topics'] and len(refs) == EXPECTED['passages'], 'Final unique topic/passage count differs')
    def passage_key(pid):
        ref = refs[pid]
        return book_order[ref['book']], ref['start'], ref['end'], pid
    topic_records = []; labels = {}; category_labels = {}; provenance = []
    for t in directory['topics']:
        tid = t['id']
        if tid not in by_topic:
            continue
        cat = t['category']
        require(cat in CATEGORY_LABELS and t['label']['zh'], f'Unknown label/category: {tid}')
        ids = sorted(by_topic[tid], key=passage_key)
        topic_records.append({'id': tid, 'categoryId': cat, 'passageIds': ids})
        labels[tid] = t['label']['zh']; category_labels[cat] = CATEGORY_LABELS[cat]
        for pid in ids:
            provenance.append({'topicId': tid, 'passageId': pid, 'reviewEvidence': by_relation[(tid, pid)]})
    require(set(labels) == set(by_topic), 'Approved theme missing from directory')
    pids = sorted(refs, key=passage_key)
    digest = hashlib.sha256(encoded(manifest)).hexdigest()
    unique_mapped_rows = sum(len(s['rowIndices']) for p in pids for s in mappings[p]['slices'])
    partial_slices = sum(len(s['rowIndices']) != len(bible['cards'][s['cardId']][7]) for p in pids for s in mappings[p]['slices'])
    result = {
        'schemaVersion': 1,
        'libraryId': 'biblecards-reviewed-topics-v1',
        'status': 'reviewed',
        'reviewDigestSha256': digest,
        'counts': {**EXPECTED, 'passageVerseRowMappings': unique_mapped_rows, 'partialCardSlices': partial_slices},
        'topics': topic_records,
        'passages': [{'id': pid, 'reference': refs[pid]} for pid in pids],
        'localization': {'language': 'zh-Hans', 'editionId': 'cmn-cu89s', 'bibleBlobSha': VERIFIED_BIBLE_BLOB,
                         'topicLabels': labels, 'categoryLabels': category_labels,
                         'passageMappings': {pid: mappings[pid] for pid in pids}},
    }
    require(audit['afterSupplement']['uniqueApprovedTopicRelations'] == len(provenance), 'Final audit differs from exported relations')
    prov = {'schemaVersion': 1, 'libraryId': result['libraryId'], 'reviewDigestSha256': digest,
            'runtimeLibrarySha256': hashlib.sha256(runtime_encoded(result)).hexdigest(),
            'inputFiles': manifest, 'counts': result['counts'],
            'reviewCoverage': {'globalCandidateGroups': 943, 'clarkeNonContinuousReferences': 14, 'generositySourceReferences': 25,
                               'canonicalReviewEntries': 764, 'deferredReviewEntries': 26, 'canonicalReviewRowMappings': 3668},
            'relations': provenance}
    return result, prov


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--check', action='store_true', help='Validate committed outputs byte-for-byte without writing')
    args = parser.parse_args()
    library, provenance = generate(args.root)
    outputs = [(LIBRARY, runtime_encoded(library)), (PROVENANCE, encoded(provenance))]
    if args.check:
        for name, raw in outputs:
            require((args.root / name).read_bytes() == raw, f'Generated data is stale: {name}')
    else:
        for name, raw in outputs:
            path = args.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print(json.dumps({'checked' if args.check else 'generated': library['counts'], 'reviewDigestSha256': library['reviewDigestSha256']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
