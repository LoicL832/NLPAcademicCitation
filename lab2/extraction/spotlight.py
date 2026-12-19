"""Part 3: entity linking with DBpedia Spotlight, with a cache on disk."""

import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

import requests

LOCAL_URL = "http://localhost:2222/rest/annotate"
PUBLIC_URL = "https://api.dbpedia-spotlight.org/en/annotate"
TIMEOUT_SECONDS = 60
NIL = "NIL"


class Spotlight:
    """Spotlight client. Answers are cached by server, text and parameters."""

    def __init__(self, cache_path, url=LOCAL_URL):
        self.url = url
        self.cache_path = Path(cache_path)
        self.cache = (
            json.loads(self.cache_path.read_text(encoding="utf-8")) if self.cache_path.exists() else {}
        )

    def annotate(self, text, confidence=0.5, support=20):
        """Links found in the text: [{"surface", "uri", "score", "offset"}]."""
        if not text.strip():
            raise ValueError("Empty text")
        params = {"text": text, "confidence": float(confidence), "support": int(support)}
        key = json.dumps({"url": self.url, **params}, sort_keys=True, ensure_ascii=False)
        if key not in self.cache:
            response = requests.post(
                self.url, data=params, headers={"Accept": "application/json"}, timeout=TIMEOUT_SECONDS
            )
            response.raise_for_status()
            self.cache = {**self.cache, key: response.json()}
            self._save()
        return [
            {
                "surface": r["@surfaceForm"],
                "uri": r["@URI"],
                "score": float(r["@similarityScore"]),
                "offset": int(r["@offset"]),
            }
            for r in self.cache[key].get("Resources", [])
        ]

    def _save(self):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.cache_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporary, self.cache_path)


def mention_offsets(mention, text):
    """Start of each whole-word occurrence, counted like `occurrence` in the gold files."""
    return [m.start() for m in re.finditer(rf"(?<!\w){re.escape(mention)}(?!\w)", text)]


def pick_link(mention, text, links, occurrence=None, partial=False):
    """URI of the link that covers exactly the mention, or NIL.

    By default, a link on a part of the mention only ("Toronto" in "University of Toronto") is not a
    link of the mention. With partial=True it is, when no link covers the whole mention: then the
    link inside the mention with the best score wins ("Hinton" over "Everest" in
    "Geoffrey Everest Hinton"). Without `occurrence`, the occurrence with the best score wins.
    """
    offsets = mention_offsets(mention, text)
    if occurrence is not None:
        offsets = offsets[occurrence - 1 : occurrence]
    exact = [k for k in links if k["offset"] in offsets and len(k["surface"]) == len(mention)]
    if not exact and partial:
        exact = [
            k for k in links
            if any(o <= k["offset"] and k["offset"] + len(k["surface"]) <= o + len(mention) for o in offsets)
        ]
    return max(exact, key=lambda k: k["score"])["uri"] if exact else NIL


def link_in_block(client, mention, text, occurrence=None, partial=False, **params):
    """Mode 1: Spotlight sees the whole block."""
    return pick_link(mention, text, client.annotate(text, **params), occurrence, partial)


def link_alone(client, mention, partial=False, **params):
    """Mode 2: Spotlight only sees the mention."""
    return pick_link(mention, mention, client.annotate(mention, **params), partial=partial)


def same_uri(a, b):
    """Compare two URIs whatever the percent-encoding (King's / King%27s) and http(s)."""
    def normal(uri):
        return unquote(uri).replace("https://", "http://", 1)

    return normal(a) == normal(b)
