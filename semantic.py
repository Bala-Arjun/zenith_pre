def make_ranker(path):
    import faiss
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(path, local_files_only=True)

    def rank(query, rows):
        documents = [" ".join([r["name"], r["category"], r["features"].replace("|"," ")]) for r in rows]
        vectors = model.encode([query] + documents, normalize_embeddings=True).astype("float32")
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors[1:])
        return index.search(vectors[:1], len(rows))[1][0].tolist()
    return rank
