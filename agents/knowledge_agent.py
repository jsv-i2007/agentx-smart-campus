"""
Knowledge Agent - Retrieval-Augmented Generation over institutional documents.

Uses a local, free sentence-transformers embedding model (no API key/cost) and
a FAISS index for similarity search over the policy documents in data/docs/.
"""
import glob
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
import config

_model = None
_index = None
_chunks = []  # list of {"text": str, "source": str}


def _chunk_text(text, source, chunk_size=700, overlap=100):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append({"text": chunk.strip(), "source": source})
        start = end - overlap
    return chunks


def build_index():
    global _model, _index, _chunks
    _model = SentenceTransformer(config.EMBEDDING_MODEL_NAME)

    _chunks = []
    for path in sorted(glob.glob(str(config.DOCS_DIR / "*.txt"))):
        text = open(path, encoding="utf-8").read()
        source = path.replace("\\", "/").split("/")[-1]
        _chunks.extend(_chunk_text(text, source))

    if not _chunks:
        _index = None
        return

    embeddings = _model.encode([c["text"] for c in _chunks], convert_to_numpy=True)
    embeddings = embeddings.astype("float32")
    faiss.normalize_L2(embeddings)

    dim = embeddings.shape[1]
    _index = faiss.IndexFlatIP(dim)  # cosine similarity via normalized inner product
    _index.add(embeddings)


def retrieve(query: str, top_k: int = 3):
    """Returns top-k relevant chunks with their source document."""
    if _index is None:
        build_index()
    if _index is None or not _chunks:
        return []

    q_emb = _model.encode([query], convert_to_numpy=True).astype("float32")
    faiss.normalize_L2(q_emb)
    scores, idxs = _index.search(q_emb, min(top_k, len(_chunks)))

    results = []
    for score, idx in zip(scores[0], idxs[0]):
        if idx == -1:
            continue
        chunk = _chunks[idx]
        results.append({
            "text": chunk["text"],
            "source": chunk["source"],
            "score": float(score),
        })
    return results


def answer_from_docs(query: str, top_k: int = 3):
    """Tool entry point: retrieve + return a compact context bundle for the LLM to reason over."""
    results = retrieve(query, top_k=top_k)
    if not results:
        return {"found": False, "context": "", "sources": []}
    context = "\n\n".join(f"[{r['source']}] {r['text']}" for r in results)
    return {
        "found": True,
        "context": context,
        "sources": list({r["source"] for r in results}),
    }
