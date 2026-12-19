"""Tests on invented examples about Marie Curie, never on the text of the TD."""

import pytest
from rdflib import Literal, URIRef

from extraction.graph import EX, build_graph, graph_stats, possible_duplicates, relation_uri
from extraction.rebel import compare_strategies, extract_all, parse_triplets
from extraction.scoring import (gold_aliases, sample_precision, sample_triplets, score_links,
                                score_triplets)
from extraction.spotlight import NIL, Spotlight, link_alone, link_in_block, pick_link, same_uri

DBR = "http://dbpedia.org/resource/"
PARAGRAPHS = {1: "Marie Curie was born in Warsaw. Curie won the Nobel Prize.", 2: "Paris is in France."}


def row(s, r, o, paragraphs=(1,), strategy="paragraph", block="P1"):
    return {"strategy": strategy, "block": block, "paragraphs": list(paragraphs),
            "subject": s, "relation": r, "object": o}


def entity(mention, name, uri, occurrence=1):
    return {"paragraph": 1, "mention": mention, "occurrence": occurrence, "type": "Other",
            "entity": name, "uri": uri}


GOLD = {
    "entities": [entity("Marie Curie", "Marie Curie", DBR + "Marie_Curie"),
                 entity("Curie", "Marie Curie", DBR + "Marie_Curie", 2),
                 entity("Warsaw", "Warsaw", DBR + "Warsaw"),
                 entity("Nobel Prize", "Nobel Prize", NIL)],
    "triplets": [{"paragraph": 1, "subject": "Marie Curie", "relation": "bornIn", "object": "Warsaw"},
                 {"paragraph": 1, "subject": "Marie Curie", "relation": "won", "object": "Nobel Prize"}],
}


# REBEL output

@pytest.mark.parametrize("text", [
    "<s><triplet> Marie Curie <subj> Warsaw <obj> place of birth <subj> Nobel Prize <obj> award</s>",
    "<s><triplet>Marie Curie<subj>Warsaw<obj>place of birth<subj>Nobel Prize<obj>award</s><pad>",
])
def test_parse_shared_subject(text):
    assert [tuple(t.values()) for t in parse_triplets(text)] == [
        ("Marie Curie", "place of birth", "Warsaw"), ("Marie Curie", "award", "Nobel Prize")]


def test_parse_several_subjects_and_cut_output():
    text = "<s><triplet> A <subj> B <obj> r <triplet> C <subj> D <obj> q <triplet> E <subj> F"
    assert [t["subject"] for t in parse_triplets(text)] == ["A", "C"]


def test_parse_empty():
    assert parse_triplets("<s></s>") == []


def test_extract_all_keeps_provenance():
    chunks = {"window": [{"id": "W1", "paragraphs": [1, 2], "text": "x"}]}
    rows = extract_all(chunks, lambda text: [{"subject": "A", "relation": "r", "object": "B"}])
    assert rows == [row("A", "r", "B", (1, 2), "window", "W1")]


def test_compare_strategies():
    result = compare_strategies([row("A", "r", "B"), row("a", "r", "B"), row("A", "r", "C"),
                                 row("A", "r", "B", strategy="window")])
    assert result["paragraph"] == {"triplets": 3, "distinct": 2, "duplicates": 1,
                                   "only_here": [("a", "r", "c")]}
    assert result["window"]["only_here"] == []


# Spotlight

def answer(*links):
    return {"Resources": [{"@surfaceForm": s, "@URI": u, "@similarityScore": "0.9", "@offset": str(o)}
                          for s, u, o in links]}


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_cache_avoids_second_call(tmp_path, monkeypatch):
    calls = []

    def post(url, **kwargs):
        calls.append(kwargs["data"])
        return FakeResponse(answer(("Warsaw", DBR + "Warsaw", 0)))

    monkeypatch.setattr("extraction.spotlight.requests.post", post)
    path = tmp_path / "cache.json"
    assert link_alone(Spotlight(path), "Warsaw", confidence=0.5, support=0) == DBR + "Warsaw"
    assert link_alone(Spotlight(path), "Warsaw", confidence=0.5, support=0) == DBR + "Warsaw"
    assert len(calls) == 1
    link_alone(Spotlight(path), "Warsaw", confidence=0.9, support=0)
    assert len(calls) == 2


def test_no_resources_is_nil(tmp_path, monkeypatch):
    monkeypatch.setattr("extraction.spotlight.requests.post", lambda url, **k: FakeResponse({}))
    assert link_in_block(Spotlight(tmp_path / "c.json"), "Warsaw", "Warsaw is big") == NIL


def test_failed_call_is_not_cached(tmp_path, monkeypatch):
    class Failed(FakeResponse):
        def raise_for_status(self):
            raise RuntimeError("503")

    monkeypatch.setattr("extraction.spotlight.requests.post", lambda url, **k: Failed({}))
    with pytest.raises(RuntimeError):
        Spotlight(tmp_path / "c.json").annotate("Warsaw")
    assert not (tmp_path / "c.json").exists()


def test_pick_link_needs_exact_span_and_occurrence():
    text = PARAGRAPHS[1]
    links = [{"surface": "Curie", "uri": "first", "score": 1.0, "offset": text.index("Curie")},
             {"surface": "Curie", "uri": "second", "score": 0.5, "offset": text.rindex("Curie")}]
    assert pick_link("Marie Curie", text, links) == NIL
    assert pick_link("Curie", text, links) == "first"
    assert pick_link("Curie", text, links, occurrence=2) == "second"
    assert pick_link("Curie", text, links, occurrence=3) == NIL


def test_pick_link_partial():
    text = "Geoffrey Everest Hinton studied at the University of Edinburgh."
    links = [{"surface": "Everest", "uri": "mountain", "score": 0.9, "offset": text.index("Everest")},
             {"surface": "Hinton", "uri": "person", "score": 1.0, "offset": text.index("Hinton")},
             {"surface": "Edinburgh", "uri": "city", "score": 0.8, "offset": text.index("Edinburgh")}]
    assert pick_link("Geoffrey Everest Hinton", text, links) == NIL
    assert pick_link("Geoffrey Everest Hinton", text, links, partial=True) == "person"
    assert pick_link("University of Edinburgh", text, links, partial=True) == "city"
    # a link outside the mention never counts
    assert pick_link("studied", text, links, partial=True) == NIL
    # an exact link wins over a partial one with a better score
    exact = links + [{"surface": "Geoffrey Everest Hinton", "uri": "exact", "score": 0.1, "offset": 0}]
    assert pick_link("Geoffrey Everest Hinton", text, exact, partial=True) == "exact"


def test_same_uri():
    assert same_uri(DBR + "King%27s", "https://dbpedia.org/resource/King's")
    assert not same_uri(DBR + "Warsaw", DBR + "Paris")


# Graph

URIS = {"Marie Curie": DBR + "Marie_Curie", "Curie": NIL, "Warsaw": NIL}


def test_relation_uri():
    assert relation_uri("place of birth") == EX.placeOfBirth
    assert relation_uri("worksAt") == EX.worksAt


def test_nil_policies():
    rows = [row("Marie Curie", "born in", "Warsaw"), row("Curie", "born in", "Warsaw")]
    curie = URIRef(DBR + "Marie_Curie")
    g, left = build_graph(rows, URIS, "local")
    assert (curie, EX.bornIn, EX.Warsaw) in g and len(g) == 2 and not left
    g, left = build_graph(rows, URIS, "literal")
    assert list(g) == [(curie, EX.bornIn, Literal("Warsaw"))] and left == rows[1:]
    g, left = build_graph(rows, URIS, "drop")
    assert len(g) == 0 and left == rows
    with pytest.raises(ValueError):
        build_graph(rows, URIS, "other")


def test_stats_duplicates_and_turtle():
    rows = [row("Marie Curie", "born in", "Warsaw"), row("Curie", "born in", "Warsaw")]
    g, _ = build_graph(rows, URIS, "local")
    stats = graph_stats(g)
    assert (stats["nodes"], stats["edges"], stats["most_connected"][0]) == (3, 2, ("ex:Warsaw", 2))
    assert possible_duplicates(g) == [(DBR + "Marie_Curie", str(EX.Curie))]
    assert "dbr:Marie_Curie" in g.serialize(format="turtle")


# Scoring

def score(rows, relation_map):
    return score_triplets(rows, GOLD, PARAGRAPHS, [1], relation_map)


def test_aliases_labelled_and_unlabelled():
    rows = [row("Curie", "place of birth", "Warsaw"), row("Marie Curie", "place of birth", "Warsaw"),
            row("Marie Curie", "owner of", "Nobel Prize")]
    result = score(rows, {"place of birth": "bornIn"})
    assert (result["labelled"]["correct"], result["labelled"]["predicted"]) == (1, 2)
    assert result["labelled"]["f1"] == pytest.approx(0.5)
    assert result["unlabelled"]["f1"] == 1
    assert result["unmapped_relations"] == ["owner of"]
    assert result["missed"] == [(1, "Marie Curie", "won", "Nobel Prize")]
    assert len(result["wrong"]) == 1


def test_uri_aliases():
    rows = [row("M. Curie", "place of birth", "Warsaw")]
    relation_map = {"place of birth": "bornIn"}
    assert score(rows, relation_map)["labelled"]["correct"] == 0
    linked = score_triplets(rows, GOLD, PARAGRAPHS, [1], relation_map,
                            uris={"M. Curie": DBR + "Marie_Curie", "Warsaw": DBR + "Warsaw"})
    assert linked["labelled"]["correct"] == 1
    # NIL and a URI of no gold entity change nothing
    other = score_triplets(rows, GOLD, PARAGRAPHS, [1], relation_map,
                           uris={"M. Curie": DBR + "Pierre_Curie", "Warsaw": NIL})
    assert other["labelled"]["correct"] == 0


def test_inverse_mapping_and_reversed_triplet():
    rows = [row("Nobel Prize", "winner", "Marie Curie")]
    assert score(rows, {"winner": "^won"})["labelled"]["correct"] == 1
    result = score(rows, {"winner": "won"})
    assert result["labelled"]["correct"] == 0 and result["unlabelled"]["correct"] == 1


def test_window_scope():
    rows = [row("Paris", "country", "France", (1, 2), "window"),
            row("Curie", "place of birth", "Warsaw", (1, 2), "window"),
            row("Paris", "country", "France", (2,), "window")]
    result = score(rows, {"place of birth": "bornIn"})
    assert result["labelled"]["predicted"] == 1 and result["out_of_scope"] == rows[:1]


def test_scoring_rejects_mixed_strategies_and_ambiguous_gold():
    with pytest.raises(ValueError):
        score([row("A", "r", "B"), row("A", "r", "B", strategy="window")], {})
    with pytest.raises(ValueError):
        gold_aliases({"entities": [entity("X", "One", NIL), entity("X", "Two", NIL)]})


def test_no_prediction():
    assert score([], {})["labelled"]["precision"] is None


def test_score_links():
    answers = iter([DBR + "Marie_Curie", NIL, DBR + "Warsaw_Pact", NIL])
    result = score_links(GOLD["entities"], lambda e: next(answers))
    assert [result[k] for k in ("correct", "wrong", "unlinked", "correct_nil")] == [1, 1, 1, 1]
    assert (result["precision"], result["recall"], result["accuracy"]) == (1 / 2, 1 / 3, 1 / 2)


def test_sample():
    rows = [row(str(i), "r", "B", (2,)) for i in range(30)] + [row("gold", "r", "B")]
    sample = sample_triplets(rows, [1])
    assert len(sample) == 20 and sample == sample_triplets(rows, [1])
    assert all(r["subject"] != "gold" for r in sample)
    with pytest.raises(ValueError):
        sample_precision(sample)
    marked = [{**r, "correct": i < 15} for i, r in enumerate(sample)]
    assert sample_precision(marked) == 0.75
