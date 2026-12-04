<div align="center">
  <img src="docs/scormsmith-logo.svg" alt="ScormSmith" width="360" />
  <p><strong>Documents in, interactive SCORM course out. Every lesson cites its source.</strong></p>

  ![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
  ![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)
  ![Docling](https://img.shields.io/badge/Docling-2-5A3FC0)
  ![Ollama](https://img.shields.io/badge/Ollama-local-000000?logo=ollama&logoColor=white)
  ![SCORM](https://img.shields.io/badge/SCORM-1.2-E8710A)
  ![Tests](https://img.shields.io/badge/tests-15%20passing-2E7D32)
</div>

## About

Give it a PDF, Word file or slide deck. It builds an e-learning course (lessons, quizzes, charts, flip cards) that runs in any LMS. Everything runs locally with Ollama, for $0.

```
PDF / DOCX / PPTX ─► parse ─► chunk ─► index ─► plan ─► write lessons ─► SCORM .zip
```

**The rule: the AI writes, the code checks.** Every block must cite its source, numbers must appear in that source, and charts come only from real tables.

> 🚧 **Work in progress.** Parsing works today. See the [roadmap](#roadmap).

## Quick start

Needs [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) (`ollama pull qwen3.5:9b` and `ollama pull nomic-embed-text`). Optional, for a better knowledge graph: `ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M`.

```powershell
git clone https://github.com/PranavTiwari44/ScormSmith.git
cd ScormSmith
uv sync
uv run scormsmith doctor                                  # checks Ollama and models
uv run scormsmith parse guide.pdf slides.pptx --course demo  # → work/demo/document.json
uv run pytest                                             # 15 tests, no AI needed
```

## Roadmap

| | Milestone |
|---|---|
| ✅ | **M0 Setup**: settings, `doctor` command |
| ✅ | **M1 Parse**: PDF, DOCX, PPTX → sections, tables, images |
| ⏳ | M2 Chunk · M3 LLM client · M4 Knowledge graph (LightRAG) |
| ⏳ | M5 Plan the course · M6 Write lessons (LangGraph check-and-retry loop) |
| ⏳ | M7 Course player · M8 SCORM package · M9 Concept map |
| ⏳ | M10 Evals · M11 One-command build |

Full plan: [build.md](build.md)

## Limitations

- Scanned PDFs (pictures of pages) aren't supported yet.
- PDF sub-headings come out flat (Docling reports them all as level 1).
