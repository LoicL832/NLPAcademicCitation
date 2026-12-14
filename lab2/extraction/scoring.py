"""Part 5: scores against the gold set. The error categories stay a manual job."""

import random

from .spotlight import NIL, mention_offsets, same_uri

INVERSE = "^"


def prf(gold, predicted):
    """Precision, recall and F1 of two sets. None when the denominator is 0."""
    correct = len(gold & predicted)
    precision = correct / len(predicted) if predicted else None
    recall = correct / len(gold) if gold else None
    f1 = 2 * correct / (len(gold) + len(predicted)) if gold or predicted else None
    return {"correct": correct, "predicted": len(predicted), "gold": len(gold),
            "precision": precision, "recall": recall, "f1": f1}


def gold_aliases(gold):
    """{(paragraph, mention or entity name in lower case): entity name}"""
    aliases = {}
    for e in gold["entities"]:
        for name in (e["mention"], e["entity"]):
            key = (e["paragraph"], name.casefold())
            if aliases.setdefault(key, e["entity"]) != e["entity"]:
                raise ValueError(f"Paragraph {e['paragraph']}: {name!r} names two gold entities")
    return aliases


def gold_paragraph(row, paragraphs, gold_numbers):
    """Gold paragraph a triplet is scored on, or None if it's out of scope.

    A block inside one gold paragraph always counts. A window over several paragraphs only counts if
    its subject and object are both in the same gold paragraph: the others have no gold.
    """
    inside = [n for n in row["paragraphs"] if n in gold_numbers]
    if len(row["paragraphs"]) == 1:
        return inside[0] if inside else None
    for n in inside:
        if all(mention_offsets(row[k].casefold(), paragraphs[n].casefold()) for k in ("subject", "object")):
            return n
    return None


def map_relation(row, relation_map):
    """REBEL relation -> closed list. {"student": "^doctoralAdvisor"} also swaps subject and object.
    A relation missing from the map is kept as "REBEL:..." and can't match the gold."""
    target = relation_map.get(row["relation"])
    if target is None:
        return row["subject"], f"REBEL:{row['relation']}", row["object"]
    if target.startswith(INVERSE):
        return row["object"], target[len(INVERSE):], row["subject"]
    return row["subject"], target, row["object"]


def score_triplets(rows, gold, paragraphs, gold_numbers, relation_map):
    """Scores of one strategy. Duplicates count once.

    Strings are replaced by the gold entity they're a mention of, so "Hinton" or "he" counts as
    Geoffrey Hinton. Unlabelled: the two entities are linked, in any direction.
    """
    strategies = {r["strategy"] for r in rows}
    if len(strategies) > 1:
        raise ValueError(f"Score one strategy at a time, not {sorted(strategies)}")
    aliases = gold_aliases(gold)
    gold_set = {(t["paragraph"], t["subject"], t["relation"], t["object"]) for t in gold["triplets"]}
    predicted, out_of_scope = {}, []
    for row in rows:
        n = gold_paragraph(row, paragraphs, gold_numbers)
        if n is None:
            if set(row["paragraphs"]) & set(gold_numbers):
                out_of_scope.append(row)
            continue
        subject, relation, obj = map_relation(row, relation_map)
        key = (n, aliases.get((n, subject.casefold()), subject), relation,
               aliases.get((n, obj.casefold()), obj))
        predicted.setdefault(key, []).append(row)

    def pairs(triplets):
        return {(n, frozenset((s, o))) for n, s, _, o in triplets}

    found = set(predicted)
    return {
        "labelled": prf(gold_set, found),
        "unlabelled": prf(pairs(gold_set), pairs(found)),
        "wrong": [{"triplet": k, "rows": predicted[k]} for k in sorted(found - gold_set)],
        "missed": sorted(gold_set - found),
        "unmapped_relations": sorted({r["relation"] for rs in predicted.values() for r in rs}
                                     - set(relation_map)),
        "out_of_scope": out_of_scope,
    }


def score_links(entities, link):
    """Linking scores. `link` takes a gold mention and returns a URI or NIL.

    correct / wrong / unlinked follow the TD. For a mention that is NIL in the gold, a link is wrong
    and no link is `correct_nil`. Accuracy counts both kinds of right answers.
    """
    counts = {"correct": 0, "wrong": 0, "unlinked": 0, "correct_nil": 0}
    details = []
    for e in entities:
        uri = link(e)
        if uri == NIL:
            outcome = "correct_nil" if e["uri"] == NIL else "unlinked"
        else:
            outcome = "correct" if e["uri"] != NIL and same_uri(uri, e["uri"]) else "wrong"
        counts[outcome] += 1
        details.append({**e, "predicted": uri, "outcome": outcome})
    linked = counts["correct"] + counts["wrong"]
    linkable = sum(e["uri"] != NIL for e in entities)
    return {
        **counts,
        "precision": counts["correct"] / linked if linked else None,
        "recall": counts["correct"] / linkable if linkable else None,
        "accuracy": (counts["correct"] + counts["correct_nil"]) / len(entities) if entities else None,
        "details": details,
    }


def sample_triplets(rows, gold_numbers, size=20, seed=0):
    """Random distinct triplets from blocks without gold, with an empty `correct` to fill in by hand."""
    distinct = {}
    for r in rows:
        if not set(r["paragraphs"]) & set(gold_numbers):
            distinct.setdefault((r["subject"], r["relation"], r["object"]), r)
    pool = list(distinct.values())
    return [{**r, "correct": None} for r in random.Random(seed).sample(pool, min(size, len(pool)))]


def sample_precision(sample):
    """Estimated precision, once every `correct` is True or False."""
    if not sample or any(not isinstance(r["correct"], bool) for r in sample):
        raise ValueError("Every triplet of the sample must be marked True or False")
    return sum(r["correct"] for r in sample) / len(sample)
