# Environment

researchMind runs on Python 3.10 or newer.

## Basic CLI

Install the core package:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e .
```

Copy `.env.example` to `.env`, then set:

```bash
OPENAI_API_KEY=sk-your-key
OPENAI_BASE_URL=https://api.openai.com/v1
RESEARCHMIND_MODEL=gpt-4o
```

For DeepSeek, Kimi, Qwen, Ollama, or other OpenAI-compatible services, change
`OPENAI_BASE_URL` and `RESEARCHMIND_MODEL`.

## Paper RAG and Streamlit App

Install the optional paper stack:

```bash
python -m pip install -e ".[paper]"
```

or:

```bash
python -m pip install -r requirements-paper.txt
```

Run the app:

```bash
streamlit run app.py
```

## Embedding Model

By default, researchMind uses:

```bash
RESEARCHMIND_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

You can replace it with another Hugging Face model id or a local model path.
Local paths should be set only in your own `.env`; do not hard-code them in
source files.

## OCR

Text PDFs work with PyMuPDF. Scanned PDFs need Tesseract installed on the
system path in addition to the Python packages `pillow` and `pytesseract`.

## Local Data

The following paths are local runtime data and are ignored by git:

- `papers/`
- `.researchmind_index/`
- `.researchmind_library/`
- legacy `.paperagent_index/`
- legacy `.paperagent_library/`

Use `RESEARCHMIND_INDEX_DIR` and `RESEARCHMIND_LIBRARY_DIR` if you want custom
locations.
