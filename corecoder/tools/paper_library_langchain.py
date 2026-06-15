from pathlib import Path
import os

from .base import Tool
from .paper_library import LIB_DIR, upsert_paper_record


DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def get_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    model_name = os.getenv("RESEARCHMIND_EMBED_MODEL") or os.getenv("PAPERAGENT_EMBED_MODEL", DEFAULT_MODEL)
    return HuggingFaceEmbeddings(model_name=model_name)


def _load_langchain():
    try:
        from langchain_community.document_loaders import PyPDFLoader
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        from langchain_community.vectorstores import FAISS
    except ImportError as e:
        raise ImportError(
            "LangChain paper library dependencies are required. "
            "Install with: pip install langchain-community langchain-text-splitters "
            "langchain-huggingface faiss-cpu sentence-transformers"
        ) from e

    return PyPDFLoader, RecursiveCharacterTextSplitter, FAISS


class AddPaperToLibraryTool(Tool):
    name = "add_paper_to_library"
    description = "Add a PDF paper into a persistent multi-paper FAISS vector library."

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
                        "library_name": {"type": "string", "default": "default"},
                    },
                    "required": ["file_path"],
                },
            },
        }

    def execute(self, file_path: str, library_name: str = "default") -> str:
        path = Path(file_path)
        if not path.exists():
            return f"Error: file not found: {file_path}"

        try:
            PyPDFLoader, RecursiveCharacterTextSplitter, FAISS = _load_langchain()
        except ImportError as e:
            return f"Error: {e}"

        loader = PyPDFLoader(str(path))
        docs = loader.load()

        for d in docs:
            d.metadata["file_path"] = str(path)
            d.metadata["paper_name"] = path.stem

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1200,
            chunk_overlap=200,
        )
        chunks = splitter.split_documents(docs)

        embeddings = get_embeddings()
        save_path = LIB_DIR / library_name

        if save_path.exists():
            db = FAISS.load_local(
                str(save_path),
                embeddings,
                allow_dangerous_deserialization=True,
            )
            db.add_documents(chunks)
        else:
            db = FAISS.from_documents(chunks, embeddings)

        save_path.mkdir(parents=True, exist_ok=True)
        db.save_local(str(save_path))
        record = upsert_paper_record(file_path=str(path), library_name=library_name)

        return (
            f"Added paper to library.\n"
            f"Library: {library_name}\n"
            f"File: {file_path}\n"
            f"Chunks added: {len(chunks)}\n"
            f"Catalog ID: {record['id'][:12]}"
        )


class SearchPaperLibraryTool(Tool):
    name = "search_paper_library"
    description = "Search relevant chunks from a persistent multi-paper FAISS vector library."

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
                        "library_name": {"type": "string", "default": "default"},
                        "top_k": {"type": "integer", "default": 5},
                    },
                    "required": ["query"],
                },
            },
        }

    def execute(self, query: str, library_name: str = "default", top_k: int = 5) -> str:
        save_path = LIB_DIR / library_name
        if not save_path.exists():
            return f"Error: library '{library_name}' not found. Please add papers first."

        try:
            _, _, FAISS = _load_langchain()
        except ImportError as e:
            return f"Error: {e}"

        embeddings = get_embeddings()
        db = FAISS.load_local(
            str(save_path),
            embeddings,
            allow_dangerous_deserialization=True,
        )

        results = db.similarity_search_with_score(query, k=top_k)

        outputs = []
        for doc, score in results:
            outputs.append(
                f"[Score: {score:.4f} | Paper: {doc.metadata.get('paper_name')} | "
                f"Page: {doc.metadata.get('page')} | File: {doc.metadata.get('file_path')}]\n"
                f"{doc.page_content}"
            )

        return "\n\n---\n\n".join(outputs)
