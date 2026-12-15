"""Local MiniLM. Only reorder products already admitted by exact filters."""

import numpy as np
from setup_data import MODEL


class Ranker:
    def __init__(self):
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

    def __call__(self, query, rows):
        vectors = self.encode([query] + [r["title"] for r in rows])
        return [rows[i] for i in np.argsort(-(vectors[1:] @ vectors[0]))]
