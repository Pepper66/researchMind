from .base import Tool
from pathlib import Path
import re
import shutil

class ReadPaperTool(Tool):
    name = "read_paper"
    description = "Read a PDF paper. Supports text-based PDFs and OCR fallback for scanned PDFs."

    def schema(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path to the PDF paper."},
                        "max_pages": {"type": "integer", "description": "Maximum pages to read.", "default": 8},
                        "max_chars": {"type": "integer", "description": "Maximum characters returned.", "default": 12000},
                        "ocr": {"type": "boolean", "description": "Use OCR if text extraction fails.", "default": True},
                    },
                    "required": ["file_path"]
                }
            }
        }

    def execute(self, file_path: str, max_pages: int = 8, max_chars: int = 12000, ocr: bool = True) -> str:
        try:
            import fitz
        except ImportError:
            return "Error: PyMuPDF is required. Install it with: pip install pymupdf"

        path = Path(file_path)

        if not path.exists():
            return f"Error: file not found: {file_path}"
        if path.suffix.lower() != ".pdf":
            return f"Error: read_paper only supports PDF files, got: {path.suffix}"

        try:
            doc = fitz.open(str(path))
        except Exception as e:
            return f"Error: failed to open PDF: {e}"

        total_pages = len(doc)
        pages_to_read = min(max_pages, total_pages)

        # 1. first try normal text extraction
        page_texts = []
        for i in range(pages_to_read):
            text = doc[i].get_text("text").strip()
            if text:
                page_texts.append(f"\n--- Page {i + 1} ---\n{text}")

        full_text = "\n".join(page_texts).strip()
        used_ocr = False

        # 2. OCR fallback
        if len(full_text) < 100 and ocr:
            if shutil.which("tesseract") is None:
                return (
                    "Error: failed to extract readable text from this PDF. "
                    "It may be a scanned image-based PDF. OCR is enabled, "
                    "but the system command `tesseract` is not installed or not in PATH. "
                    "Please install tesseract first, then retry."
                )

            try:
                from PIL import Image
                import pytesseract
            except ImportError:
                return "Error: OCR requires pillow and pytesseract. Install them with: pip install pillow pytesseract"

            ocr_texts = []
            for i in range(pages_to_read):
                page = doc[i]
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

                try:
                    text = pytesseract.image_to_string(img, lang="eng")
                except Exception as e:
                    return f"Error: OCR failed on page {i + 1}: {e}"

                if text.strip():
                    ocr_texts.append(f"\n--- Page {i + 1} OCR ---\n{text.strip()}")

            full_text = "\n".join(ocr_texts).strip()
            used_ocr = True

        if len(full_text) < 100:
            return (
                "Error: no readable text extracted. "
                "This PDF may be scanned, low-resolution, encrypted, or image-only."
            )

        title = self._extract_title(full_text)
        abstract = self._extract_abstract(full_text)
        sections = self._extract_sections(full_text)

        body = full_text[:max_chars]
        if len(full_text) > max_chars:
            body += "\n\n[Truncated because max_chars was reached.]"

        return (
            f"# Paper Reading Result\n\n"
            f"File: {file_path}\n"
            f"Pages read: {pages_to_read} / {total_pages}\n"
            f"Extraction mode: {'OCR' if used_ocr else 'PDF text layer'}\n\n"
            f"## Detected Title\n{title}\n\n"
            f"## Detected Abstract\n{abstract}\n\n"
            f"## Detected Section Headings\n{sections}\n\n"
            f"## Extracted Text\n{body}"
        )

    def _extract_title(self, text: str) -> str:
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        skip = {"arxiv", "preprint", "proceedings", "doi"}

        for line in lines[:40]:
            low = line.lower()
            if any(s in low for s in skip):
                continue
            if 8 <= len(line) <= 180:
                return line

        return "Not detected"

    def _extract_abstract(self, text: str) -> str:
        pattern = re.compile(
            r"abstract\s*[\n:.-]+(.*?)(?:\n\s*(?:1\.?\s+Introduction|Introduction)\b)",
            re.IGNORECASE | re.DOTALL,
        )
        match = pattern.search(text)
        if not match:
            return "Not detected"

        abstract = re.sub(r"\s+", " ", match.group(1)).strip()
        return abstract[:2500]

    def _extract_sections(self, text: str) -> str:
        headings = []
        for line in text.splitlines():
            line = line.strip()
            if re.match(r"^(\d+(\.\d+)*)\s+[A-Z][A-Za-z0-9 ,:\-()]+$", line):
                headings.append(line)
            elif line in [
                "Abstract", "Introduction", "Related Work", "Method", "Methods",
                "Experiments", "Results", "Discussion", "Conclusion"
            ]:
                headings.append(line)

        if not headings:
            return "Not detected"

        seen = []
        for h in headings:
            if h not in seen:
                seen.append(h)

        return "\n".join(seen[:30])
