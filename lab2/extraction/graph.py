"""Part 4: raw RDF graph, with local relations (ex:) and DBpedia URIs for the linked entities."""

import re
from collections import Counter
from itertools import combinations
from urllib.parse import quote, unquote

from rdflib import Graph, Literal, Namespace, URIRef

from .spotlight import NIL

EX = Namespace("http://example.org/")
DBR = Namespace("http://dbpedia.org/resource/")
NIL_POLICIES = ("local", "literal", "drop")


def relation_uri(relation):
    """"place of birth" -> ex:placeOfBirth. A name already in camelCase is kept as it is."""
    words = re.findall(r"\w+", relation)
    if not words:
        raise ValueError(f"No usable name in the relation {relation!r}")
    return EX[words[0][0].lower() + words[0][1:] + "".join(w[0].upper() + w[1:] for w in words[1:])]


def local_uri(name):
    return EX[quote("_".join(name.split()), safe="")]


def build_graph(rows, uris, nil_policy):
    """Returns (graph, rows left out).

    uris: {entity string: DBpedia URI or NIL}. An entity missing from it raises an error.
    nil_policy, for the entities without URI:
      "local"   -> local URI ex:Name
      "literal" -> text, only possible for the object (RDF has no literal subject)
      "drop"    -> the triplet is left out
    """
    if nil_policy not in NIL_POLICIES:
        raise ValueError(f"nil_policy must be one of {NIL_POLICIES}")

    def node(name, is_subject):
        if uris[name] != NIL:
            return URIRef(uris[name])
        if nil_policy == "local":
            return local_uri(name)
        return Literal(name) if nil_policy == "literal" and not is_subject else None

    g = Graph()
    g.bind("ex", EX)
    g.bind("dbr", DBR)
    left_out = []
    for row in rows:
        subject, obj = node(row["subject"], True), node(row["object"], False)
        if subject is None or obj is None:
            left_out.append(row)
        else:
            g.add((subject, relation_uri(row["relation"]), obj))
    return g, left_out


def node_name(node):
    text = str(node)
    return unquote(re.split(r"[/#]", text)[-1]).replace("_", " ") if isinstance(node, URIRef) else text


def graph_stats(g, top=10):
    degree = Counter(n for s, _, o in g for n in (s, o))
    return {
        "nodes": len(degree),
        "edges": len(g),
        "most_connected": [(g.namespace_manager.normalizeUri(n) if isinstance(n, URIRef) else str(n), d)
                           for n, d in degree.most_common(top)],
    }


def possible_duplicates(g):
    """Pairs of nodes where all the words of one name are in the other ("Curie", "Marie Curie").

    Only candidates to check by hand: "Toronto" and "University of Toronto" also come out.
    """
    nodes = sorted({n for s, _, o in g for n in (s, o)}, key=str)
    words = {n: frozenset(re.findall(r"\w+", node_name(n).casefold())) for n in nodes}
    return [
        (str(a), str(b))
        for a, b in combinations(nodes, 2)
        if words[a] and words[b] and (words[a] <= words[b] or words[b] <= words[a])
    ]
