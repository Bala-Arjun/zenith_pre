"""Local MiniLM for category suggestions and ranking filtered products."""

import re
from threading import Lock

import numpy as np
from setup_data import MODEL
from intent import GoalClassifier, english_gloss


class Ranker:
    def __init__(self):
        self.cache = {}
        self.category_index = None
        self.goals = GoalClassifier()
        self.lock = Lock()
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=64)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(MODEL / "model_quint8_avx2.onnx"), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        enc = self.tokenizer.encode_batch(texts)
        inputs = {
            name: np.array([getattr(x, key) for x in enc], dtype=np.int64)
            for name, key in [
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            ]
        }
        hidden = self.session.run(None, inputs)[0]
        vec = (hidden * inputs["attention_mask"][:, :, None]).sum(axis=1)
        return vec / np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1e-9)

    def suggest_category(self, purpose, categories):
        """Only propose a distinct match. The shopper must confirm it."""
        names = tuple(sorted(set(categories)))
        if len(names) < 2:
            return None
        with self.lock:
            if self.category_index is None or self.category_index[0] != names:
                self.category_index = names, self.encode(list(names))
            vectors = self.category_index[1]
        gloss = english_gloss(purpose)
        if gloss in {"something for gym", "something for hair", "something for sports"}:
            return None
        goal = self.goals.predict(purpose)
        if goal in names:
            return goal
        texts = [purpose, gloss] if gloss != purpose else [purpose]
        for text in texts:
            scores = vectors @ self.encode([text])[0]
            first, second = np.argsort(-scores)[:2]
            if scores[first] >= 0.50 and scores[first] - scores[second] >= 0.06:
                return names[first]
        return None

    def __call__(self, query, rows):
        # Cache per catalogue instance. Avoid padding a full department in one batch.
        titles = [r["title"] for r in rows]
        with self.lock:
            missing = list(dict.fromkeys(t for t in titles if t not in self.cache))
            for start in range(0, len(missing), 32):
                batch = missing[start:start+32]
                self.cache.update(zip(batch, self.encode(batch)))
            vectors = np.stack([self.cache[t] for t in titles])
        semantic = vectors @ self.encode([query])[0]
        # Exact title terms complement embeddings for model names and codes.
        tokens = set(re.findall(r"\w+", query.lower()))
        matches = [len(tokens.intersection(re.findall(r"\w+", t.lower()))) for t in titles]
        scores = 0.8 * semantic + 0.2 * np.array(matches) / max(1, len(tokens))
        return [rows[i] for i in np.argsort(-scores, kind="stable")]
