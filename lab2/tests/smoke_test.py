"""End-to-end check with the real REBEL and the local Spotlight, on a sentence unrelated to the TD.

Run from lab2, with Spotlight started: python tests/smoke_test.py
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extraction.graph import build_graph, graph_stats
from extraction.rebel import Rebel, extract_all
from extraction.spotlight import Spotlight, link_alone, link_in_block

TEXT = "The Eiffel Tower is a wrought-iron tower in Paris, France, designed by the company of Gustave Eiffel."
PARAMS = {"confidence": 0.5, "support": 20}


def main():
    rebel = Rebel()
    print(f"Device: {rebel.device}\nRaw output: {rebel.decode(TEXT)}\n")
    rows = extract_all({"paragraph": [{"id": "P1", "paragraphs": [1], "text": TEXT}]}, rebel)
    if not rows:
        raise SystemExit("REBEL found no triplet")
    with tempfile.TemporaryDirectory() as folder:  # not the cache of the TD
        client = Spotlight(Path(folder) / "cache.json")
        names = sorted({r[k] for r in rows for k in ("subject", "object")})
        uris = {n: link_in_block(client, n, TEXT, **PARAMS) for n in names}
        for n in names:
            print(f"{n}: block {uris[n]} | alone {link_alone(client, n, **PARAMS)}")
        print("No entity:", client.annotate("and then it was", **PARAMS))
    g, _ = build_graph(rows, uris, "local")
    print(f"\n{g.serialize(format='turtle')}\n{graph_stats(g)}")


if __name__ == "__main__":
    main()
