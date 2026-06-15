# researchMind

researchMind 是一个轻量级论文研究 Agent。它保留了一个清晰可读的终端 Agent 核心，并加入论文阅读、单篇论文检索、多论文 RAG、论文对比和论文库元数据管理。

[English](README.md) | [环境说明](ENVIRONMENT.md)

## 功能

- 支持 OpenAI 兼容 API 的终端 Agent。
- 使用 PyMuPDF 读取 PDF，扫描版 PDF 可选 OCR fallback。
- 通过 `build_paper_index` 和 `search_paper` 做单篇论文语义检索。
- 通过 `add_paper_to_library`、`search_paper_library`、`compare_papers` 做多论文 RAG 和证据对比。
- 通过 `add_paper_record`、`list_paper_library`、`update_paper_metadata`、`remove_paper_record`、`export_paper_library` 管理论文库目录。
- 提供 Streamlit 页面，可上传论文、检索证据、生成回答、生成综述草稿、编辑元数据和导出目录。

旧的内部包名 `corecoder` 仍保留为兼容层；新用户建议使用 `researchmind` 命令和 `researchmind` 包名。

## 快速开始

```bash
git clone https://github.com/Pepper66/researchMind.git
cd researchMind

python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e .

cp .env.example .env
```

编辑 `.env`：

```bash
OPENAI_API_KEY=sk-your-key
OPENAI_BASE_URL=https://api.openai.com/v1
RESEARCHMIND_MODEL=gpt-4o
```

启动命令行：

```bash
researchmind -m gpt-4o
```

单次任务：

```bash
researchmind -p "阅读 papers/SAM.pdf，并总结方法部分。"
```

## 论文 RAG 和 Web 页面

安装论文相关依赖：

```bash
python -m pip install -e ".[paper]"
```

或者：

```bash
python -m pip install -r requirements-paper.txt
```

启动页面：

```bash
streamlit run app.py
```

默认 embedding 模型：

```bash
RESEARCHMIND_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

你可以把它改成任意 Hugging Face sentence-transformer 模型，也可以在自己的 `.env` 里设置成本地模型路径。不要把私人本地路径写死到源码里。

## 示例任务

```text
把 papers/SAM.pdf 加入 medlib 论文库，标签设为 segmentation，然后检索它的局限性。
```

Agent 可以调用：

```text
add_paper_to_library(file_path="papers/SAM.pdf", library_name="medlib")
update_paper_metadata(paper_id="...", library_name="medlib", tags="segmentation")
search_paper_library(query="SAM limitations", library_name="medlib")
```

对比多篇论文：

```text
对比 SAM 和 MedSAM 的研究问题、方法、数据集和局限性。
```

导出论文目录：

```text
把 medlib 论文目录导出到 papers/medlib_catalog.csv。
```

## 配置项

| 变量 | 作用 |
| --- | --- |
| `OPENAI_API_KEY` | OpenAI 兼容服务的 API key。 |
| `OPENAI_BASE_URL` | 模型服务地址；使用 OpenAI 官方服务时可不设置。 |
| `RESEARCHMIND_MODEL` | 命令行 Agent 使用的主模型。 |
| `RESEARCHMIND_ANSWER_MODEL` | Streamlit 页面生成最终回答时使用的模型。 |
| `RESEARCHMIND_EMBED_MODEL` | embedding 模型 id 或本地路径。 |
| `RESEARCHMIND_INDEX_DIR` | 单篇论文索引目录。 |
| `RESEARCHMIND_LIBRARY_DIR` | 多论文向量库目录。 |
| `RESEARCHMIND_PROVIDER` | 设为 `litellm` 时使用 LiteLLM 后端。 |

更多环境信息见 [ENVIRONMENT.md](ENVIRONMENT.md)。

## 本地数据

以下运行时数据默认不提交到 git：

- `papers/`
- `.researchmind_index/`
- `.researchmind_library/`
- 兼容旧版本的 `.paperagent_index/`
- 兼容旧版本的 `.paperagent_library/`

请不要提交私人 PDF、向量索引、API key 或本地模型路径。

## 开发

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m compileall -q corecoder researchmind tests
```

构建包：

```bash
python -m pip install -U build twine
python -m build
python -m twine check dist/*
```

## License

MIT.
