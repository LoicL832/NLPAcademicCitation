"""Part 2: triplet extraction with REBEL, keeping the block each triplet comes from."""

import re
from collections import Counter

MODEL_NAME = "Babelscape/rebel-large"
MAX_INPUT_TOKENS = 512
MAX_NEW_TOKENS = 256
NUM_BEAMS = 3

_MARKERS = re.compile(r"(<triplet>|<subj>|<obj>)")
_SPECIAL = re.compile(r"</?s>|<pad>")


def parse_triplets(decoded):
    """Read REBEL's output: <triplet> subject <subj> object <obj> relation.

    One <triplet> can be followed by several <subj> ... <obj> ... groups that share the subject.
    Incomplete triplets (output cut by the length limit) are ignored.
    """
    triplets = []
    subject = obj = ""
    parts = _MARKERS.split(_SPECIAL.sub("", decoded))
    for marker, text in zip(parts[1::2], parts[2::2]):
        text = text.strip()
        if marker == "<triplet>":
            subject, obj = text, ""
        elif marker == "<subj>":
            obj = text
        else:
            if subject and obj and text:
                triplets.append({"subject": subject, "relation": text, "object": obj})
            obj = ""
    return triplets


class Rebel:
    """REBEL loaded once. We call generate() directly: transformers 5 no longer has
    the "text2text-generation" pipeline used in the TD's skeleton."""

    def __init__(self, model_name=MODEL_NAME, device=None):
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device).eval()

    def decode(self, text):
        """Raw output of the model, with its <triplet>, <subj> and <obj> markers."""
        inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
        length = inputs["input_ids"].shape[1]
        if length > MAX_INPUT_TOKENS:
            raise ValueError(f"Block of {length} tokens, the maximum is {MAX_INPUT_TOKENS}")
        output = self.model.generate(
            input_ids=inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            max_length=None,
            max_new_tokens=MAX_NEW_TOKENS,
            num_beams=NUM_BEAMS,
            length_penalty=0.0,  # value of the model card
            do_sample=False,
        )
        return self.tokenizer.decode(output[0], skip_special_tokens=False)

    def __call__(self, text):
        return parse_triplets(self.decode(text))


def extract_all(chunks, extractor):
    """chunks: {strategy: [{"id", "paragraphs", "text"}]}, as built in part 0 of the notebook."""
    return [
        {"strategy": strategy, "block": block["id"], "paragraphs": block["paragraphs"], **triplet}
        for strategy, blocks in chunks.items()
        for block in blocks
        for triplet in extractor(block["text"])
    ]


def triplet_key(row):
    return tuple(row[k].casefold() for k in ("subject", "relation", "object"))


def compare_strategies(rows):
    """Per strategy: triplets, distinct ones, duplicates, and those no other strategy found."""
    counts = {}
    for row in rows:
        counts.setdefault(row["strategy"], Counter())[triplet_key(row)] += 1
    result = {}
    for strategy, counter in counts.items():
        others = {key for other, c in counts.items() if other != strategy for key in c}
        result[strategy] = {
            "triplets": counter.total(),
            "distinct": len(counter),
            "duplicates": counter.total() - len(counter),
            "only_here": sorted(set(counter) - others),
        }
    return result
