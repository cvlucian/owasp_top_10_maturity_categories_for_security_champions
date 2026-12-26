"""Make securifu/words.bin: a small map of the meaning of words, so that a teacher understands free sentences without a model at work.

python3 studio/words.py MODEL WORDNET

MODEL is a folder with model.onnx and vocab.txt of the sentence model all-MiniLM-L6-v2 (Apache License 2.0).
WORDNET is a folder with the files data.noun, data.verb, data.adj and data.adv of WordNet 3.0 (Princeton University).
The script needs numpy, scipy and onnxruntime, and about five minutes. The academy itself needs none of them.

The model says for each of 170,000 sentences where it points to: definitions and examples from WordNet, and the
sentences of our own lessons, guides and pages. Then we look for one short vector for each word, so that the mean
of the words of a sentence comes as near as possible to what the model says about the whole sentence. What is
left is a table of words that Python can read by itself. The messages in tests/heard.json stay out of it, because
they are there to test the result.
"""

import collections
import functools
import json
import pathlib
import re
import sys
import unicodedata
import zlib

import numpy as np
import onnxruntime
from scipy import sparse

HOUSE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOUSE))
from securifu import ears  # noqa: E402

SIZE = 96  # Places in a vector. With 128 the file grows by a third, and hardly anything gets better.
MANY = 150_000  # Sentences from WordNet.
ABOUT = "Vectors for words, distilled from the sentence model all-MiniLM-L6-v2 (Apache License 2.0) with sentences from WordNet 3.0 and from our own lessons. Made by studio/words.py."
NATURAL = {"signin": "sign in", "signout": "sign out", "servicedesk": "service desk", "secondfactor": "two-factor authentication", "pullrequest": "pull request", "callback": "call back",
           "assistant": "AI assistant", "leastprivilege": "least privilege", "rollback": "roll back"}


class Model:
    """The sentence model, with a tokenizer in the way of BERT."""

    def __init__(self, folder):
        self.vocab = {word.rstrip("\n"): n for n, word in enumerate(open(folder / "vocab.txt", encoding="utf-8"))}
        self.run = onnxruntime.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"]).run

    @functools.lru_cache(200_000)
    def pieces(self, word):
        out, at = [], 0
        while at < len(word):
            end = len(word)
            while end > at and ("##" if at else "") + word[at:end] not in self.vocab:
                end -= 1
            if end == at:
                return (self.vocab["[UNK]"],)
            out.append(self.vocab[("##" if at else "") + word[at:end]])
            at = end
        return tuple(out)

    def numbers(self, text, most=48):
        text = "".join(letter for letter in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(letter) != "Mn").translate(str.maketrans("’“”", "'\"\""))
        return [self.vocab["[CLS]"], *[piece for word in re.findall(r"[a-z0-9]+|[^\sa-z0-9]", text) for piece in self.pieces(word)][:most - 2], self.vocab["[SEP]"]]

    def embed(self, texts, batch=256):
        known, out = [self.numbers(text) for text in texts], np.zeros((len(texts), 384), np.float32)
        order = sorted(range(len(texts)), key=lambda n: len(known[n]))
        for at in range(0, len(order), batch):
            part = order[at:at + batch]
            wide = max(len(known[n]) for n in part)
            ids = np.array([known[n] + [0] * (wide - len(known[n])) for n in part], np.int64)
            mask = np.array([[1] * len(known[n]) + [0] * (wide - len(known[n])) for n in part], np.int64)
            hidden = self.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
            mean = (hidden * mask[..., None]).sum(1) / mask.sum(1)[:, None]
            out[part] = mean / np.linalg.norm(mean, axis=1, keepdims=True)
        return out


def everyday(folder):
    """Definitions and examples from WordNet, in an order that is always the same."""
    out = []
    for path in sorted(folder.glob("data.*")):
        for line in open(path, encoding="latin-1"):
            if line.startswith("  ") or "|" not in line:
                continue
            fields, gloss = line.split(" "), line.split("|", 1)[1].strip()
            words = [word.replace("_", " ").split("(")[0] for word in fields[4:4 + 2 * int(fields[3], 16):2]]
            parts = [part.strip(' "') for part in re.split(r";\s*", gloss)]
            out += [part for part in parts if 3 <= len(part.split()) <= 18]
            if len(parts[0].split()) <= 14 and len(words) <= 4:
                out.append(f"{', '.join(words)}: {parts[0]}")
    out = list(dict.fromkeys(out))
    return [out[n] for n in np.random.default_rng(1).permutation(len(out))[:MANY]]


def ours():
    """Every sentence of the lessons, the guides and what the program says."""
    def texts(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, (dict, list)):
            for item in value.values() if isinstance(value, dict) else value:
                yield from texts(item)
    found = [text for path in sorted((HOUSE / "company").rglob("*.json")) for text in texts(json.loads(path.read_text("utf-8")))]
    found += [re.sub(r"<[^>]+>", " ", path.read_text("utf-8")) for folder in (HOUSE, HOUSE.parent / "academy") for kind in ("*.md", "*.html") for path in sorted(folder.rglob(kind))]
    return list(dict.fromkeys(line.strip() for text in found for line in re.split(r"(?<=[.?:;])\s+|\n+", text) if 2 <= len(line.split()) <= 24 and re.search("[a-z]{3}", line)))


def distil(model, general, own):
    """One vector for each word. The system of equations is large and sparse, so conjugate gradients solve it."""
    lines = [ears.words(text) for text in general + own]
    count, mine = collections.Counter(word for line in lines for word in line), {word for line in lines[len(general):] for word in line}
    names = {word for word in model.vocab if re.fullmatch(r"[a-z]{2,}|[a-z0-9]{2,6}", word) and count[word] >= 3} | {word for word in mine if re.search("[a-z]", word) and len(word) < 22} | set(NATURAL)
    names = sorted(names)
    place, targets = {word: n for n, word in enumerate(names)}, model.embed(general + own)
    mean = targets.mean(0)
    axes = np.linalg.svd(targets[np.random.default_rng(0).permutation(len(targets))[:40_000]] - mean, full_matrices=False)[2][:SIZE].T
    targets, alone = (targets - mean) @ axes, (model.embed([NATURAL.get(word, word) for word in names]) - mean) @ axes * 0.5
    known = [[place[word] for word in line if word in place] for line in lines]
    share = sparse.csr_matrix((np.concatenate([np.full(len(line), 1 / len(line), np.float32) for line in known if line]), (np.repeat(np.arange(len(known)), [len(line) for line in known]), np.concatenate([line for line in known if line]))),
                              (len(known), len(names)), dtype=np.float32)
    weight = np.where(np.arange(len(known)) < len(general), 1, 3).astype(np.float32)[:, None]  # Our own sentences count three times.
    pull = lambda now: share.T @ (weight * (share @ now)) + 0.02 * now  # noqa: E731
    out = alone.copy()
    rest = share.T @ (weight * targets) + 0.02 * alone - pull(out)
    way, old = rest.copy(), (rest * rest).sum(0)
    for _ in range(60):
        step = pull(way)
        far = old / np.maximum((way * step).sum(0), 1e-12)
        out += way * far
        rest -= step * far
        new = (rest * rest).sum(0)
        way, old = rest + way * (new / np.maximum(old, 1e-12)), new
    fit = share @ out
    near = (fit * targets).sum(1) / np.maximum(np.linalg.norm(fit, axis=1) * np.linalg.norm(targets, axis=1), 1e-9)
    print(f"{len(names)} words. How near a sentence comes to the model: {near[:len(general)].mean():.3f} in general, {near[len(general):].mean():.3f} for ours.")
    return names, out


def save(names, vectors, path):
    """Whole numbers from -127 to 127, compressed. The first line says what this is, the second one holds the words."""
    raw = np.clip(np.round(vectors / np.quantile(np.abs(vectors), 0.9995) * 127), -127, 127).astype(np.int8)
    path.write_bytes(zlib.compress(json.dumps({"about": ABOUT, "size": vectors.shape[1], "words": len(names)}).encode() + b"\n" + " ".join(names).encode() + b"\n" + raw.tobytes(), 9))
    print(f"{path}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    general, own = everyday(pathlib.Path(sys.argv[2])), ours()
    print(f"{len(general)} sentences from WordNet, {len(own)} of ours", flush=True)
    save(*distil(Model(pathlib.Path(sys.argv[1])), general, own), HOUSE / "securifu" / "words.bin")
