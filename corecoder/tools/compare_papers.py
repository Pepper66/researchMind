from .base import Tool
from .paper_library_langchain import LIB_DIR, get_embeddings, _load_langchain


class ComparePapersTool(Tool):
    name = "compare_papers"
    description = "Retrieve evidence from a multi-paper library for several papers/topics and return evidence for comparison."

    def schema(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "queries": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Paper names or topics to compare, e.g., ['SAM', 'MedSAM']."
                        },
                        "library_name": {
                            "type": "string",
                            "default": "default"
                        },
                        "top_k": {
                            "type": "integer",
                            "default": 4
                        }
                    },
                    "required": ["queries"]
                },
            },
        }

    def execute(self, queries: list[str], library_name: str = "default", top_k: int = 4) -> str:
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

        sections = []

        for query in queries:
            results = db.similarity_search_with_score(query, k=top_k)
            evidence = []

            for doc, score in results:
                evidence.append(
                    f"[Score: {score:.4f} | Paper: {doc.metadata.get('paper_name')} | "
                    f"Page: {doc.metadata.get('page')} | File: {doc.metadata.get('file_path')}]\n"
                    f"{doc.page_content}"
                )

            sections.append(
                f"## Evidence for: {query}\n\n" + "\n\n---\n\n".join(evidence)
            )

        return "\n\n====================\n\n".join(sections)
