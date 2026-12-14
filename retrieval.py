import faiss
from sentence_transformers import SentenceTransformer

from chunker import CHUNKS_PATH
from embed import INDEX_PATH, MODEL_NAME, QUERY_PREFIX, load_chunks


MIN_SCORE = 0.65
TOP_K = 5


def load_store():
    return {
        "chunks": load_chunks(CHUNKS_PATH),
        "index": faiss.read_index(str(INDEX_PATH)),
        "model": SentenceTransformer(MODEL_NAME),
    }


def topic(chunk):
    return (chunk["chapter"], chunk["heading_path"].split(" > ")[:2])


def with_neighbours(chunks, hit_ids):
    wanted = set()

    for i in hit_ids:
        wanted.add(i)

        for j in (i - 1, i + 1):
            if 0 <= j < len(chunks) and topic(chunks[j]) == topic(chunks[i]):
                wanted.add(j)

    return [chunks[i] for i in sorted(wanted)]


def retrieve(store, query, k=TOP_K):
    vector = store["model"].encode(
        [QUERY_PREFIX + query],
        normalize_embeddings=True,
    ).astype("float32")

    scores, ids = store["index"].search(vector, k)
    pairs = [(float(s), int(i)) for s, i in zip(scores[0], ids[0]) if i != -1]

    chunks = store["chunks"]
    best = pairs[0][0] if pairs else 0.0

    return {
        "best": best,
        "covered": best >= MIN_SCORE,
        "hits": [(score, chunks[i]) for score, i in pairs],
        "context": with_neighbours(chunks, [i for score, i in pairs]),
    }


if __name__ == "__main__":
    store = load_store()

    questions = [
        "What are the danger signs in a child with fever?",
        "How is anaphylaxis treated?",
        "What is the dose of adrenaline for anaphylaxis in a child?",
        "How do I treat a snake bite?",
        "What is the treatment for Lyme disease?",
        "How is a heart transplant performed?",
        "Which programming language should I learn?",
        "What is the capital of Uganda?",
        "How do I fix a flat tire?",
    ]

    for q in questions:
        result = retrieve(store, q)
        print()
        print(round(result["best"], 3), "covered" if result["covered"] else "REFUSED", "|", q)

        for score, c in result["hits"][:3]:
            print("   ", round(score, 3), c["id"], c["heading_path"], "| p.", c["page"])

        print("    context chunks:", [c["id"] for c in result["context"]])
