import os
from pathlib import Path
import streamlit as st
from corecoder.llm import LLM
from corecoder.config import Config

from corecoder.tools.paper_library_langchain import (
    AddPaperToLibraryTool,
    SearchPaperLibraryTool,
)
from corecoder.tools.paper_library import (
    AddPaperRecordTool,
    ExportPaperLibraryTool,
    ListPaperLibraryTool,
    UpdatePaperMetadataTool,
)

PAPER_DIR = Path("papers")
PAPER_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="researchMind", layout="wide")

st.title("researchMind")
st.write("A lightweight multi-paper RAG assistant with paper library management.")

library_name = st.sidebar.text_input("Library name", value="medlib")
answer_model = st.sidebar.text_input(
    "Answer model",
    value=os.getenv("RESEARCHMIND_ANSWER_MODEL") or os.getenv("RESEARCHMIND_MODEL") or "gpt-4o",
)

st.sidebar.header("Upload Paper")
uploaded_file = st.sidebar.file_uploader("Upload PDF", type=["pdf"])

if uploaded_file is not None:
    save_path = PAPER_DIR / uploaded_file.name
    with open(save_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    st.sidebar.success(f"Uploaded: {save_path}")

    title = st.sidebar.text_input("Title", value=save_path.stem)
    authors = st.sidebar.text_input("Authors", value="")
    year = st.sidebar.text_input("Year", value="")
    tags = st.sidebar.text_input("Tags", value="")
    notes = st.sidebar.text_area("Notes", value="", height=80)

    if st.sidebar.button("Add to Vector Library"):
        with st.spinner("Building embeddings and adding paper to library..."):
            tool = AddPaperToLibraryTool()
            result = tool.execute(
                file_path=str(save_path),
                library_name=library_name,
            )
            AddPaperRecordTool().execute(
                file_path=str(save_path),
                library_name=library_name,
                title=title,
                authors=authors,
                year=year,
                tags=tags,
                notes=notes,
            )
        st.sidebar.success("Done")
        st.sidebar.text(result)

    if st.sidebar.button("Save Metadata Only"):
        result = AddPaperRecordTool().execute(
            file_path=str(save_path),
            library_name=library_name,
            title=title,
            authors=authors,
            year=year,
            tags=tags,
            notes=notes,
        )
        st.sidebar.success("Metadata saved")
        st.sidebar.text(result)

st.sidebar.header("Library Management")
catalog_query = st.sidebar.text_input("Filter papers", value="")
catalog = ListPaperLibraryTool().execute(library_name=library_name, query=catalog_query, limit=30)
st.sidebar.text_area("Catalog", value=catalog, height=240)

with st.sidebar.expander("Update metadata"):
    paper_id = st.text_input("Paper ID prefix", value="")
    new_title = st.text_input("New title", value="")
    new_authors = st.text_input("New authors", value="")
    new_year = st.text_input("New year", value="")
    new_tags = st.text_input("New tags", value="")
    new_notes = st.text_area("New notes", value="", height=80)
    if st.button("Update Paper Metadata"):
        result = UpdatePaperMetadataTool().execute(
            paper_id=paper_id,
            library_name=library_name,
            title=new_title or None,
            authors=new_authors or None,
            year=new_year or None,
            tags=new_tags or None,
            notes=new_notes or None,
        )
        st.text(result)

with st.sidebar.expander("Export catalog"):
    export_format = st.selectbox("Format", ["json", "csv"])
    export_path = st.text_input("Output path", value=f"papers/{library_name}_catalog.{export_format}")
    if st.button("Export Catalog"):
        result = ExportPaperLibraryTool().execute(
            library_name=library_name,
            output_path=export_path,
            format=export_format,
        )
        st.text(result)

st.header("Ask Your Paper Library")

query = st.text_area(
    "Question",
    value="Compare SAM and MedSAM in terms of research problem, method, dataset, and limitations.",
    height=120,
)

top_k = st.slider("Top-k retrieved chunks", 1, 10, 5)

if st.button("Search + Generate Answer"):
    with st.spinner("Searching paper library..."):
        search_tool = SearchPaperLibraryTool()
        evidence = search_tool.execute(
            query=query,
            library_name=library_name,
            top_k=top_k,
        )

    st.subheader("Retrieved Evidence")
    st.text_area("Evidence", value=evidence, height=350)

    with st.spinner("Generating answer..."):
        config = Config.from_env()
        llm = LLM(
            model=answer_model,
            api_key=config.api_key,
            base_url=config.base_url,
            temperature=0.2,
            max_tokens=3000,
        )

        prompt = f"""
You are researchMind, a research paper assistant.

Answer the user's question based only on the retrieved evidence.

User question:
{query}

Retrieved evidence:
{evidence}

Please provide a clear, structured answer in Chinese.
"""

        resp = llm.chat(
            messages=[{"role": "user", "content": prompt}],
            tools=[],
        )

    st.subheader("Generated Answer")
    st.markdown(resp.content)

if st.button("Generate Research Review"):
    search_queries = [
        query,
        f"{query} method",
        f"{query} limitation",
        f"{query} experiment",
        f"{query} future work",
    ]

    all_evidence = []

    with st.spinner("Retrieving related evidence from paper library..."):
        search_tool = SearchPaperLibraryTool()
        for q in search_queries:
            result = search_tool.execute(
                query=q,
                library_name=library_name,
                top_k=top_k,
            )
            all_evidence.append(f"## Query: {q}\n{result}")

    evidence = "\n\n".join(all_evidence)

    st.subheader("Retrieved Evidence")
    st.text_area("Evidence", value=evidence, height=350)

    with st.spinner("Generating research review..."):
        config = Config.from_env()
        llm = LLM(
            model=answer_model,
            api_key=config.api_key,
            base_url=config.base_url,
            temperature=0.2,
            max_tokens=4000,
        )

        prompt = f"""
You are researchMind, a research assistant for academic literature review.

The user is studying the following topic:
{query}

Below are retrieved chunks from a multi-paper RAG library:
{evidence}

Please write a structured Chinese research review with the following sections:

1. 研究背景
2. 代表性方法
3. 方法分类
4. 主要差异
5. 当前不足
6. 可能的研究机会
7. 可以写进论文 Related Work 的简短版本

要求：
- 不要编造未在证据中出现的论文名称。
- 如果证据不足，请明确说明。
- 语言要像研究生论文/论文 related work。
"""

        resp = llm.chat(
            messages=[{"role": "user", "content": prompt}],
            tools=[],
        )

    st.subheader("Research Review")
    st.markdown(resp.content)
