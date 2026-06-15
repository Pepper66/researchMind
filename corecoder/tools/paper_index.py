from pathlib import Path
import json
import os
import re
from .base import Tool

def _default_index_dir() -> Path:
    configured = os.getenv("RESEARCHMIND_INDEX_DIR")
    if configured:
        return Path(configured)
    new = Path(".researchmind_index")
    legacy = Path(".paperagent_index")
    return legacy if legacy.exists() and not new.exists() else new


INDEX_DIR = _default_index_dir()
_EMBED_MODEL = None

def get_embed_model():
    global _EMBED_MODEL
    if _EMBED_MODEL is None:
        from sentence_transformers import SentenceTransformer

        model_name = os.getenv("RESEARCHMIND_EMBED_MODEL") or os.getenv(
            "PAPERAGENT_EMBED_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2",
        )
        _EMBED_MODEL = SentenceTransformer(model_name)
    return _EMBED_MODEL


def _chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200):
    text = re.sub(r"\s+", " ", text).strip()
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _score(query: str, text: str) -> int:
    q_terms = [t.lower() for t in re.findall(r"[A-Za-z0-9_\-]+", query)]
    low = text.lower()
    return sum(low.count(t) for t in q_terms)


class BuildPaperIndexTool(Tool):
    name = "build_paper_index"
    description = "Build a lightweight searchable index for a PDF paper."

    def schema(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string"},
                        "index_name": {"type": "string", "default": "default"},
                        "max_pages": {"type": "integer", "default": 30},
                    },
                    "required": ["file_path"]
                }
            }
        }

    def execute(self, file_path: str, index_name: str = "default", max_pages: int = 30) -> str:
        try:
            import fitz
        except ImportError:
            return "Error: PyMuPDF is required. Install it with: pip install pymupdf"

        path = Path(file_path)
        if not path.exists():
            return f"Error: file not found: {file_path}"

        doc = fitz.open(str(path))
        records = []

        for page_id in range(min(max_pages, len(doc))):
            text = doc[page_id].get_text("text")
            for chunk_id, chunk in enumerate(_chunk_text(text)):
                if len(chunk.strip()) < 50:
                    continue
                records.append({
                    "page": page_id + 1,
                    "chunk_id": chunk_id,
                    "text": chunk,
                })

        model = get_embed_model()
        texts = [r["text"] for r in records]
        embeddings = model.encode(texts, normalize_embeddings=True)

        for r, emb in zip(records, embeddings):
            r["embedding"] = emb.tolist()

        INDEX_DIR.mkdir(exist_ok=True)
        out_path = INDEX_DIR / f"{index_name}.json"
        out_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

        return f"Built paper index '{index_name}' with {len(records)} chunks from {file_path}."


class SearchPaperTool(Tool):
    name = "search_paper"
    description = "Search relevant chunks from a built paper index."

    def schema(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "index_name": {"type": "string", "default": "default"},
                        "top_k": {"type": "integer", "default": 5},
                    },
                    "required": ["query"]
                }
            }
        }

    def execute(self, query: str, index_name: str = "default", top_k: int = 5) -> str:
        try:
            import numpy as np
        except ImportError:
            return "Error: numpy is required. Install it with: pip install numpy"

        index_path = INDEX_DIR / f"{index_name}.json"
        if not index_path.exists():
            return f"Error: index '{index_name}' not found. Please run build_paper_index first."

        records = json.loads(index_path.read_text(encoding="utf-8"))
        
        model = get_embed_model()
        query_emb = model.encode([query], normalize_embeddings=True)[0]

        scored = []
        for r in records:
            chunk_emb = np.array(r["embedding"], dtype=np.float32)
            score = float(np.dot(query_emb, chunk_emb))  # normalized 后点积就是 cosine similarity
            scored.append((score, r))    
        
        scored.sort(key=lambda x: x[0], reverse=True)

        if not scored:
            return "No relevant chunks found."

        outputs = []
        for score, r in scored[:top_k]:
            outputs.append(
                    f"[Page {r['page']}, Chunk {r['chunk_id']}, Score {score:.4f}]\n{r['text']}"
            )

        return "\n\n---\n\n".join(outputs)
