"""Hybrid RAG. Dense MiniLM embeddings + BM25 with identifier-aware reranking."""

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path


from .ingest import chunks, imports

ROOT = Path(__file__).resolve().parents[1]
STOP = set(
    "a an what is are does do where how why when which in this that to the for me show explain work works it here about of with can you i and files file code on using use from my repository there".split()
)


def normalize(term):
    # Compare common natural-language inflections to camelCase identifiers.
    if term.endswith("ies") and len(term) > 5:
        return term[:-3] + "y"
    if (
        term.endswith("s")
        and not term.endswith(("ss", "is", "us", "js"))
        and len(term) > 3
    ):
        return term[:-1]
    if term.endswith(("ed", "ing")) and len(term) > 6:
        base = term[:-2] if term.endswith("ed") else term[:-3]
        return base[:-1] if len(base) > 3 and base[-1] == base[-2] else base
    return term


def words(s):
    s = re.sub("([a-z])([A-Z])", r"\1 \2", s)
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


@lru_cache(1)
def model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    t = Tokenizer.from_file(str(ROOT / "model/tokenizer.json"))
    t.enable_padding()
    t.enable_truncation(max_length=256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    runtime = ort.InferenceSession(
        str(ROOT / "model/model_quantized.onnx"),
        opts,
        providers=["CPUExecutionProvider"],
    )
    return t, runtime


def encode(texts):
    import numpy as np

    t, runtime = model()
    batches = t.encode_batch(texts)
    inputs = {
        key: np.asarray([getattr(x, attr) for x in batches], dtype="int64")
        for key, attr in [
            ("input_ids", "ids"),
            ("attention_mask", "attention_mask"),
            ("token_type_ids", "type_ids"),
        ]
    }
    output = runtime.run(None, inputs)[0]
    mask = inputs["attention_mask"][..., None]
    avg = (output * mask).sum(1) / mask.sum(1).clip(min=1)
    return (avg / np.linalg.norm(avg, axis=1, keepdims=True).clip(min=1e-9)).astype(
        "float32"
    )


def build(files, old=None, progress=lambda *_: None):
    old = old or {"chunks": [], "files": {}}
    reused = {p for p in files if files[p] == old["files"].get(p)}
    items = [c for c in old["chunks"] if c["path"] in reused]
    begin = len(items)
    for path in sorted(files.keys() - reused):
        for item in chunks(path, files[path]):
            items.append(item)
            if len(items) > 2000:
                raise ValueError("More than 2,000 chunks. Import a smaller folder.")
    if not items:
        raise ValueError("No readable code found.")
    for i in range(begin, len(items), 12):
        progress(
            f"Embedding {i + 1} of {len(items)} chunks", 15 + int(i / len(items) * 80)
        )
        batch = items[i : i + 12]
        vecs = encode([c["path"] + " " + c["symbol"] + " " + c["body"] for c in batch])
        for item, v in zip(batch, vecs):
            item["v"] = v.tolist()
    return dict(
        files=files,
        chunks=items,
        edges=imports(files),
        reused=len(reused),
        embedded=len(items) - begin,
    )


class Index:
    def __init__(self, data):
        from qdrant_client import QdrantClient, models

        self.items = data["chunks"]
        self.q = QdrantClient(":memory:")
        self.q.create_collection(
            "source",
            vectors_config=models.VectorParams(
                size=384, distance=models.Distance.COSINE
            ),
        )
        self.q.upsert(
            "source",
            points=models.Batch(
                ids=list(range(len(self.items))), vectors=[c["v"] for c in self.items]
            ),
        )
        self.counts = [
            Counter(words((c["path"] + " " + c["symbol"] + " ") * 2 + c["body"]))
            for c in self.items
        ]
        self.df = Counter(w for counts in self.counts for w in counts)
        self.avg = (
            sum(map(lambda c: sum(c.values()), self.counts)) / len(self.counts) or 1
        )

    def search(self, query, limit=6, scope=None, *, enhanced=True):
        n = len(self.items)
        vec = encode([query[:1200]])[0]
        matches = self.q.query_points("source", query=vec.tolist(), limit=n).points
        terms = set(words(query))
        normalized = {normalize(t) for t in terms} - {
            "project",
            "implement",
            "function",
            "method",
            "class",
            "app",
            "application",
            "please",
            "happen",
            "used",
            "define",
            "defined",
            "give",
            "system",
            "feature",
            "tell",
            "name",
            "detail",
            "codebase",
            "component",
        }
        identifiers = set(re.findall(r"[a-zA-Z_$][a-zA-Z_$0-9]*", query.lower()))
        ranked = []
        for hit in matches:
            c = self.items[hit.id]
            if scope and c["path"] != scope:
                continue
            counts = self.counts[hit.id]
            bm = 0
            for term in terms & counts.keys():
                tf, df = counts[term], self.df[term]
                bm += (
                    math.log(1 + (n - df + 0.5) / (df + 0.5))
                    * tf
                    * 2.2
                    / (tf + 1.2 * (0.25 + 0.75 * sum(counts.values()) / self.avg))
                )
            ident = set(words(c["symbol"] + " " + c["path"].split("/")[-1]))
            overlap = len(terms & ident) / max(len(terms), 1)
            score = (
                0.55 * hit.score
                + 0.32 * (bm / (bm + 3))
                + 0.13 * overlap
                + 0.025 * bool(c["symbol"])
            )
            if enhanced:
                symbol = c["symbol"].lower()
                names = {normalize(t) for t in ident}
                covered = normalized & names
                score += 0.20 * len(covered) / max(1, len(normalized))
                if (
                    symbol
                    and symbol in identifiers
                    and (
                        len(identifiers) == 1
                        or len(normalized) <= 1
                        or normalized & {"interface", "type", "definition"}
                    )
                ):
                    score += 0.24
                if re.search(
                    r"(?m)^\s*(?:export\s+)?(?:declare\s+)?(?:interface|type)\s",
                    c["body"],
                ) and not (
                    terms & {"type", "interface", "defines", "defined", "definition"}
                ):
                    score -= 0.11
                if "function" in identifiers and re.search(
                    r"\b(?:function|def)\s|=>", c["body"]
                ):
                    score += 0.12
                if (
                    normalized
                    and not covered
                    and not normalized.intersection(normalize(k) for k in counts)
                ):
                    score -= 0.055
                if re.search(
                    r"(?:^|/)(?:tests?|__tests__)/|[.](?:spec|test)[.]",
                    c["path"].lower(),
                ):
                    score += 0.10 if normalized & {"test", "spec"} else -0.085
                if (
                    c["body"].lstrip().startswith(("import ", "from "))
                    and not symbol
                    and "import" not in normalized
                ):
                    score -= 0.07
                if c["path"].lower().endswith("package.json") and normalized & {
                    "command",
                    "script",
                    "npm",
                    "install",
                }:
                    score += 0.22
            if score < 0.18 and not bm and not scope:
                continue
            ranked.append(
                dict(**{k: v for k, v in c.items() if k != "v"}, score=round(score, 4))
            )
        results, paths = [], Counter()
        while ranked and len(results) < limit:
            best = max(ranked, key=lambda c: c["score"] - 0.12 * paths[c["path"]])
            ranked.remove(best)
            results.append(best)
            paths[best["path"]] += 1
        return results


def local_answer(sources, question=""):
    """Show actual matching behavior, with a citation for each excerpt."""
    if not sources:
        return "I couldn’t verify that from the indexed code. Try a specific file, function or error message."
    terms = {normalize(w) for w in words(question)}

    def snippet(c):
        lines = c["body"].splitlines()
        choices = []
        for n, line in enumerate(lines):
            text = line.strip()
            if len(text) < 4 or text.startswith(
                ("//", "/*", "*", "#", "import ", "from ")
            ):
                continue
            score = 2 * len(terms & {normalize(w) for w in words(text)})
            if re.search(r"\b(return|throw|raise|await|except|catch|if|yield)\b", text):
                score += 1
            if re.search(r"\b(throw|raise|except|catch)\b", text) and terms & {
                "fail",
                "error",
                "exception",
                "decline",
                "reject",
                "invalid",
            }:
                score += 3
            if (
                text.startswith(("def ", "class ", "function ", "export "))
                and len(lines) > 2
            ):
                score -= 1
            choices.append((score, -n))
        if not choices:
            return lines[0][:200]
        n = -max(choices)[1]
        return "\n".join(line[:200] for line in lines[max(n - 1, 0) : n + 2]).strip()

    c = sources[0]
    name = (c["symbol"] or c["path"].split("/")[-1]).replace("`", "")
    location = c["path"].replace("`", "")
    lead = f"Start with **{name}** in `{location}` [1]."
    comment = re.match(r"\s*(?://|#|/\*+|\*)\s*([^\n]{8,180})", c["body"])
    if comment:
        lead += "\n\n" + comment[1].rstrip("*/ ")
    excerpt = snippet(c).replace("```", "")
    lead += "\n\n```\n" + excerpt + "\n```"
    calls = list(dict.fromkeys(c.get("calls", [])))[:5]
    if calls:
        lead += (
            "\n\nCalls in this section include "
            + ", ".join("`" + x + "`" for x in calls)
            + " [1]."
        )
    related = []
    for i, item in enumerate(sources[1:], 2):
        if item["path"] == c["path"] or item["score"] < max(0.24, c["score"] * 0.47):
            continue
        related.append(f"- `{item['path'].replace(chr(96), '')}` [{i}]")
        if len(related) == 2:
            break
    if related:
        lead += "\n\n**Related code**\n\n" + "\n".join(related)
    return lead


def call_trace(sources, data):
    """Resolve unambiguous bare calls in this file or locally imported modules."""
    head = sources[0]
    if not head["symbol"] or not head.get("calls"):
        return None, sources
    permitted = {head["path"]} | {b for a, b in data["edges"] if a == head["path"]}
    trace = [head]
    for name in dict.fromkeys(head["calls"]):
        matches = [
            c for c in data["chunks"] if c["path"] in permitted and c["symbol"] == name
        ]
        if len(matches) == 1 and name != head["symbol"]:
            trace.append({k: v for k, v in matches[0].items() if k != "v"})
        if len(trace) == 4:
            break
    if len(trace) == 1:
        return None, sources
    flow = []
    for c in trace:
        first = c["body"].strip().splitlines()[0].strip()
        label = c["symbol"]
        flow.append([label, label, first.strip("/#* ")[:160]])
    return flow, trace
