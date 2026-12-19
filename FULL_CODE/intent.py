"""Local nearest-centroid classifier for shopping goals, trained on bilingual clues."""

from collections import Counter
from math import log, sqrt

from purposes import CLUES


def features(words):
    for word in words:
        yield word
        yield word
        padded = "^" + word + "$"
        for i in range(len(word)):
            yield "#" + padded[i:i+3]


def normalize(vector):
    length = sqrt(sum(x*x for x in vector.values())) or 1
    return {k: v/length for k, v in vector.items()}


class GoalClassifier:
    """Fit one TF-IDF prototype per category without reading any question files."""

    def __init__(self):
        docs = {name: Counter(features(" ".join(groups).split())) for name, groups in CLUES.items()}
        df = Counter(term for doc in docs.values() for term in doc)
        self.idf = {k: 1 + log((1 + len(docs))/(1 + count)) for k, count in df.items()}
        self.centroids = {name: self.vector(doc) for name, doc in docs.items()}

    def vector(self, counts):
        return normalize({k: count*self.idf[k] for k, count in counts.items() if k in self.idf})

    def predict(self, purpose):
        words = purpose.split()
        query = self.vector(Counter(features(words)))
        scores = sorted(((sum(v*doc.get(k, 0) for k, v in query.items()), name)
                         for name, doc in self.centroids.items()), reverse=True)
        score, name = scores[0]
        if score < 0.30 or score - scores[1][0] < 0.10:
            return None
        return name


def english_gloss(purpose):
    """Expand common Romanized Hindi actions for the English MiniLM encoder."""
    translations = {
        "daudne": "running", "daud": "running", "bhaagne": "running",
        "tehalne": "walking", "tahalne": "walking", "jog": "running", "jogging": "running",
        "baal": "hair", "sukhane": "dry", "paani": "water", "pani": "water",
        "kamra": "room", "garam": "warm", "safar": "travel", "dhoop": "sunlight",
        "bachane": "protect", "khana": "food", "pakane": "cook",
    }
    words = [translations.get(w, w) for w in purpose.split()
             if w not in {"some", "something", "for", "my", "to", "ke", "liye", "chahiye", "karne", "mein"}]
    return "something for " + " ".join(words)
