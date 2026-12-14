import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from chunker import CHUNKS_PATH


INDEX_PATH = Path("./data/chunks.faiss")
MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
MIN_CHARS = 15


def load_chunks(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def token_report(chunks, model):
    lengths = [len(model.tokenizer(c["embed_text"])["input_ids"]) for c in chunks]
    over = sum(1 for n in lengths if n > model.max_seq_length)
    print("model limit:", model.max_seq_length, "tokens")
    print("longest chunk:", max(lengths), "tokens; chunks over the limit:", over)


def build_index(chunks, model):
    kept = [c for c in chunks if len(c["text"]) >= MIN_CHARS]
    skipped = [c for c in chunks if len(c["text"]) < MIN_CHARS]

    vectors = model.encode(
        [c["embed_text"] for c in kept],
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=True,
    ).astype("float32")

    ids = np.array([c["id"] for c in kept], dtype="int64")

    index = faiss.IndexIDMap(faiss.IndexFlatIP(vectors.shape[1]))
    index.add_with_ids(vectors, ids)

    return index, skipped


def search(index, model, chunks, query, k=5):
    vector = model.encode(
        [QUERY_PREFIX + query],
        normalize_embeddings=True,
    ).astype("float32")

    scores, ids = index.search(vector, k)

    return [
        (float(score), chunks[int(i)])
        for score, i in zip(scores[0], ids[0])
        if i != -1
    ]


if __name__ == "__main__":
    chunks = load_chunks(CHUNKS_PATH)
    model = SentenceTransformer(MODEL_NAME)

    print("dimension:", model.get_sentence_embedding_dimension())
    token_report(chunks, model)

    index, skipped = build_index(chunks, model)
    print("vectors:", index.ntotal)
    print("skipped as too short:", [(c["id"], c["text"]) for c in skipped])

    faiss.write_index(index, str(INDEX_PATH))

    for query in [
        "What are the danger signs in a child with fever?",
        "How is anaphylaxis treated?",
        "What is the best programming language?",
    ]:
        print()
        print(query)
        for score, c in search(index, model, chunks, query):
            print(round(score, 3), c["id"], c["heading_path"], "| p.", c["page"])
