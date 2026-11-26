# ScormSmith

Turn documents (PDF, DOCX, PPTX) into an interactive SCORM 1.2 course. Everything runs locally with Ollama and costs $0.

The full plan is in [build.md](build.md).

## Setup

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/).

```
ollama pull qwen3.5:9b
ollama pull nomic-embed-text
uv sync
cp .env.example .env        # optional: change models, num_ctx, folders
uv run scormsmith doctor    # checks Ollama and the models
uv run pytest
```

## Progress

- [x] M0: Project setup. `scormsmith doctor` checks that Ollama is running and the models are pulled.
