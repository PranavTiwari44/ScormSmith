# ScormSmith: Build Plan

> Turn documents (PDF, DOCX, PPTX) into an interactive SCORM course.
> Parse → chunk → knowledge graph + vector search (RAG) → plan the course → write lessons → render → package as SCORM.

This file is the plan for building ScormSmith, one milestone at a time. Each milestone ends with working code, tests and a commit. Give this file to Claude Code at the start of each session, and say which milestone you're on.

---

## 1. Goals

- **Input:** one or more PDF, DOCX or PPTX files (articles, manuals, slide decks).
- **Output:** a SCORM 1.2 `.zip` that plays in any LMS (Moodle, SCORM Cloud, etc.) and reports completion and quiz score.
- **The course is interactive:** carousels, flip cards, charts made from the source tables, timelines, quizzes, key terms, source images and a concept map of how topics connect.
- **Everything in the course comes from the documents.** Every block cites the source sections it came from. Nothing is invented.
- **$0 to run.** Everything is local: Ollama for the LLM and embeddings, LightRAG + NetworkX for knowledge, files on disk.
- **CLI first.** A web upload page comes later (see section 10).

### Non-goals for version 1
- No AI-generated images (use images from the source files and charts from the source tables).
- No SCORM 2004 or xAPI (SCORM 1.2 works in almost every LMS).
- No user accounts or database server.

---

## 2. Design rules (same spirit as TrailSense)

1. **The AI writes, the code decides.** The LLM only fills in Pydantic schemas. The code validates every answer, retries once with the error if it's invalid, and rejects anything that fails the checks.
2. **Grounded or it doesn't ship.** Every lesson block has `source_ids`. A block with no sources, or with numbers that aren't in its sources, is rejected.
3. **Swappable parts.** The app talks to interfaces (`LLMClient`, `KnowledgeStore`, `Parser`), not to libraries directly. That way you can swap Ollama for Claude, or LightRAG for a simpler store, without touching the rest.
4. **Every stage saves its output to disk as JSON.** You can rerun one stage, inspect what it made, or hand-edit it (for example, the course outline) before running the next stage.
5. **Tests never need a model or internet.** Use a scripted `FakeLLM` and a `FakeKnowledgeStore`. Real-model checks live in `evals/`.
6. **Small steps.** One milestone at a time, with tests passing and a commit before moving on.

---

## 3. Tech stack

| Part | Choice | Notes |
|---|---|---|
| Language | Python 3.12 | Managed with `uv`, like TrailSense |
| CLI | Typer | `scormsmith parse/chunk/index/plan/generate/render/package/build` |
| Settings | pydantic-settings + `.env` | Model names, `num_ctx`, folders, timeouts |
| Parsing | Docling | One parser for PDF, DOCX and PPTX; keeps headings, tables and images |
| Schemas | Pydantic 2 | Every stage's input and output |
| LLM | Ollama | Start with `qwen3.5:9b`. Try `qwen3:30b-a3b` (non-thinking mode) for better graph extraction |
| Embeddings | Ollama `nomic-embed-text` | 768 dimensions |
| Knowledge layer | LightRAG (MIT license) | Default storage = nano-vectordb (vectors) + NetworkX (graph) + JSON files. Needs `num_ctx` of at least 32768 |
| Graph work | NetworkX | Read LightRAG's GraphML to order topics and build the concept map |
| Lesson workflow | LangGraph (added in M6b) | Runs the generate → check → retry loop as a graph. Used only here; the rest of LangChain is not needed |
| Templates | Jinja2 | Lesson JSON → HTML |
| Course front end | Vanilla JS + CSS, Chart.js, Cytoscape.js | All files bundled inside the zip, with no CDN links, because many LMSs run courses offline |
| SCORM | SCORM 1.2, your own small `scorm.js` | Finds the LMS API, sets completion and score |
| Tests | pytest, pytest-asyncio | Fake LLM and fake store; small fixture documents |
| Lint and format | ruff | |

**Hardware note (RTX 4060 Ti, 32 GB RAM):** the 9B model is fast enough for development. The 30B-A3B model (a mixture of experts with about 3B parameters active) will run with part of it on the CPU. It's slower but gives a better graph. Building the graph for a 30-page document can take several minutes. That's normal.

---

## 4. Pipeline and data flow

```
input/*.pdf|docx|pptx
  │  M1 parse      → work/<course>/document.json   (sections, tables, images)
  │  M2 chunk      → work/<course>/chunks.json     (chunk id, text, section id, page, source file)
  │  M4 index      → work/<course>/rag/            (LightRAG storage: vectors + graph + JSON)
  │  M5 plan       → work/<course>/outline.json    (modules → lessons → objectives + source ids)
  │     (you may edit outline.json by hand here)
  │  M6 generate   → work/<course>/lessons/*.json  (blocks: text, carousel, quiz, chart...)
  │  M7 render     → work/<course>/site/           (index.html + assets, playable in a browser)
  │  M8 package    → out/<course>.zip              (SCORM 1.2)
```

`scormsmith build input.pdf -o course.zip` runs every stage in order. Each stage can also run by itself.

---

## 5. Folder layout

```
scormsmith/
  pyproject.toml
  .env.example
  README.md
  build.md                      ← this file
  scormsmith/
    __init__.py
    cli.py                      ← Typer commands
    config.py                   ← settings from .env
    models/                     ← Pydantic schemas
      document.py               ← Document, Section, Table, Image
      chunk.py                  ← Chunk
      outline.py                ← CourseOutline, Module, LessonPlan
      lesson.py                 ← Lesson + all Block types
    parse/
      base.py                   ← Parser interface
      docling_parser.py
    chunk/
      chunker.py
    llm/
      base.py                   ← LLMClient interface
      ollama_client.py
      structured.py             ← "ask for JSON, validate, retry once"
      fake.py                   ← FakeLLM for tests
    knowledge/
      base.py                   ← KnowledgeStore interface
      lightrag_store.py
      fake.py                   ← FakeKnowledgeStore for tests
      graph.py                  ← NetworkX helpers (load GraphML, rank topics, order)
    course/
      planner.py                ← outline from documents + graph
      generator.py              ← lessons from outline + retrieval
      checks.py                 ← grounding, numbers, quiz rules
    render/
      renderer.py
      templates/                ← Jinja2: course.html, blocks/*.html
      static/                   ← course.css, course.js, scorm.js, vendor/chart.umd.js, vendor/cytoscape.min.js
    scorm/
      manifest.py               ← builds imsmanifest.xml
      packager.py               ← zips the site
  tests/
    fixtures/                   ← tiny PDF, DOCX and PPTX you make yourself
    test_parse.py, test_chunk.py, test_structured.py, test_planner.py,
    test_generator.py, test_checks.py, test_render.py, test_scorm.py, test_cli.py
  evals/
    docs/                       ← 3–5 real test documents you're allowed to use
    questions.json              ← retrieval questions with the expected section ids
    run_evals.py
    results/
```

---

## 6. Core schemas (draft; refine while building)

```python
# models/document.py
class Table(BaseModel):
    id: str
    caption: str | None
    columns: list[str]
    rows: list[list[str]]

class Image(BaseModel):
    id: str
    path: str                 # extracted file under work/<course>/images/
    caption: str | None

class Section(BaseModel):
    id: str                   # stable, e.g. "s-003"
    heading: str
    level: int                # 1 = top heading
    text: str
    page: int | None
    tables: list[Table] = []
    images: list[Image] = []

class Document(BaseModel):
    source_file: str
    title: str
    sections: list[Section]

# models/chunk.py
class Chunk(BaseModel):
    id: str                   # hash of source file + section id + index
    section_id: str
    source_file: str
    heading_path: list[str]   # e.g. ["Safety", "Ladders"]
    text: str
    token_estimate: int

# models/outline.py
class LessonPlan(BaseModel):
    id: str
    title: str
    objectives: list[str]     # 2–4 "the learner can..." lines
    source_section_ids: list[str]

class Module(BaseModel):
    id: str
    title: str
    lessons: list[LessonPlan]

class CourseOutline(BaseModel):
    title: str
    audience: Literal["beginner", "intermediate", "expert"]
    modules: list[Module]

# models/lesson.py — blocks are a discriminated union on "type"
class BlockBase(BaseModel):
    source_ids: list[str]     # section ids; must not be empty

class TextBlock(BlockBase):      type: Literal["text"];      heading: str | None; body: str
class CarouselBlock(BlockBase):  type: Literal["carousel"];  slides: list[Slide]          # 3–6 slides
class FlipCardsBlock(BlockBase): type: Literal["flipcards"]; cards: list[FlipCard]        # front/back
class TimelineBlock(BlockBase):  type: Literal["timeline"];  events: list[TimelineEvent]  # ordered steps or dates
class ChartBlock(BlockBase):     type: Literal["chart"];     kind: Literal["bar","line","pie"]; table_id: str; title: str
class KeyTermsBlock(BlockBase):  type: Literal["keyterms"];  terms: list[Term]
class ImageBlock(BlockBase):     type: Literal["image"];     image_id: str; caption: str
class QuizBlock(BlockBase):      type: Literal["quiz"];      questions: list[QuizQuestion]

class QuizQuestion(BaseModel):
    prompt: str
    options: list[str]        # 3–4 options
    correct_index: int
    explanation: str

class Lesson(BaseModel):
    id: str
    title: str
    blocks: list[Block]       # Annotated[Union[...], Field(discriminator="type")]
```

**Important:** a `ChartBlock` points to a real `table_id` from the source. The renderer draws the chart from the table's numbers, so the LLM can never invent chart data.

---

## 7. Milestones

Each milestone ends with: tests passing, a README line updated, and a commit with a clear `feat:` message.

### M0: Project setup
- `uv init`, add the dependencies, ruff, pytest; `.env.example`; `config.py`.
- `scormsmith --help` works. `scormsmith doctor` checks that Ollama is running and the models are pulled, and prints what's missing.
- **Done when:** `uv run scormsmith doctor` reports status; `uv run pytest` passes (1–2 smoke tests).

### M1: Parse documents
- `Parser` interface + `DoclingParser`. Convert PDF, DOCX and PPTX into the `Document` schema: sections by heading, tables as rows, images saved to disk.
- PPTX: each slide becomes a section (slide title = heading).
- CLI: `scormsmith parse input.pdf --course demo` writes `work/demo/document.json`.
- **Tests:** tiny fixture files you make yourself (a 2-page PDF with one table, a DOCX with 3 headings, a PPTX with 3 slides). Check the section count, headings and table rows.
- **Done when:** all 3 formats produce sensible `document.json` files.

### M2: Chunk
- Heading-aware chunking: never cross a top-level section. Split long sections at paragraph breaks, with a size cap (about 600 tokens) and a small overlap (about 60 tokens).
- Tables become their own chunk (as markdown), so they're searchable.
- Stable chunk ids (a hash), so rerunning gives the same ids.
- CLI: `scormsmith chunk --course demo`.
- **Tests:** a long section splits; a short one doesn't; ids are stable across runs; no chunk is empty.

### M3: LLM client + structured output
- Reuse the TrailSense pattern: `LLMClient` interface, `OllamaClient`, `FakeLLM`.
- `structured.py`: `ask_json(prompt, schema)` sends the Pydantic JSON schema as Ollama's `format`, validates the answer, retries once with the validation error, and raises a clear error if it fails twice.
- Set `num_ctx` from settings.
- **Tests:** valid JSON passes; invalid then valid passes on the retry; invalid twice raises.

### M4: Knowledge store (LightRAG spike, then the real thing)
- **Spike first (a half-day, in `scripts/`):** insert one fixture document into LightRAG with Ollama and answer these questions in a `docs/lightrag-notes.md`:
  1. What's the exact init code for the current LightRAG version? (Async init, the storage init call, the Ollama LLM and embedding functions, `num_ctx`.)
  2. Can we insert each chunk or section with our own id and file path, and get those back with query results? (This is how lessons cite their sources.)
  3. Where is the GraphML file saved, and does NetworkX load it?
  4. How long does indexing take with the 9B model compared with the 30B-A3B model?
- **Then:** a `KnowledgeStore` interface with `index(chunks)`, `retrieve(query, k) -> list[RetrievedChunk]` (text + section ids) and `graph() -> networkx.Graph`. Implement `LightRAGStore` from the spike notes. Pin the LightRAG version in `pyproject.toml`.
- **Fallback:** if LightRAG can't return our ids, keep LightRAG for the graph and add a tiny `SimpleVectorStore` (Ollama embeddings + cosine similarity in numpy) for id-safe retrieval. The interface makes this a small change.
- CLI: `scormsmith index --course demo`, `scormsmith ask --course demo "What is X?"` (prints the chunks and their ids), `scormsmith graph --course demo` (prints the top 20 entities).
- **Tests:** use `FakeKnowledgeStore` everywhere except one optional test marked `@pytest.mark.live`.

### M5: Plan the course
- Input: section headings + short summaries + graph facts (the most connected entities, and which entities connect to which).
- Use the graph to suggest the order: topics that others depend on come first (a simple ranking: high degree plus a "mentioned before it's used" order from the document).
- The LLM returns a `CourseOutline` (3–6 modules, 2–4 lessons each, objectives, `source_section_ids`).
- **Checks:** every `source_section_id` exists; every section is used at least once (warn, don't fail); no empty modules.
- CLI: `scormsmith plan --course demo --audience beginner`. It writes `outline.json` and prints it as a tree. **You can edit outline.json by hand before the next step.** This is the "human review" step, and the web page will reuse it later.
- **Tests:** FakeLLM outline passes; a bad section id is rejected.

### M6: Generate lessons
- For each lesson: retrieve chunks for the lesson title + objectives (plus its `source_section_ids`), then ask the LLM for a `Lesson`.
- The prompt gives simple rules for choosing block types: steps or dates → timeline; a set of 3–6 parallel points → carousel; terms and definitions → flipcards or keyterms; a source table with numbers → chart; and always end each lesson with a quiz of 2–3 questions.
- `checks.py` (runs after every lesson):
  - every block has `source_ids`, and they exist;
  - **no invented numbers:** every number in a block's text must appear in its cited sources (TrailSense's check, reused);
  - quiz: 3–4 options, exactly one `correct_index` in range, no duplicate options, and an explanation present;
  - chart: `table_id` exists and has numeric columns;
  - image: `image_id` exists.
- If the checks fail, retry once with the list of problems. If they fail again, keep the lesson but drop the bad blocks and log a warning.
- CLI: `scormsmith generate --course demo`.
- Build this first as a plain Python loop in `generator.py`, so the flow is easy to follow.
- **Tests:** each check, with good and bad examples; a full lesson from FakeLLM.

### M6b: Move lesson generation to LangGraph
- Rebuild the M6 loop as a LangGraph `StateGraph` in `course/lesson_graph.py`. The checks in `checks.py` stay exactly the same; only the flow moves.
- **State:** `lesson_plan`, `retrieved_chunks`, `draft` (a Lesson or None), `problems` (a list of check failures), `attempts` (int).
- **Nodes:**
  1. `retrieve` gets the chunks for the lesson.
  2. `write` asks the LLM for a Lesson (with the `problems` list added to the prompt on a retry).
  3. `check` runs `checks.py` and fills in `problems`.
  4. `save` writes the lesson JSON.
  5. `salvage` drops the bad blocks, logs a warning and saves.
- **Edges:** `retrieve → write → check`. From `check`: no problems → `save`; problems and `attempts < 2` → back to `write`; problems and `attempts >= 2` → `salvage`.
- Keep the `LLMClient` and `KnowledgeStore` interfaces; the graph's nodes call them, so `FakeLLM` and `FakeKnowledgeStore` still work in tests.
- Add `--trace` to `scormsmith generate`, which prints each node as it runs (node name, attempt number and the problems found), so you can see the loop working.
- Save a picture of the graph for the README (LangGraph can draw it as a Mermaid diagram).
- **Tests:** same results as the plain M6 loop for the same FakeLLM script; a draft that fails once and then passes goes `write → check → write → check → save`; a draft that fails twice ends in `salvage`.
- **Done when:** the plain loop is removed (or kept as a `--no-graph` fallback), all M6 tests pass, and the README explains why LangGraph is used here and not for retrieval.

### M7: Render the course
- Jinja2 templates: one `course.html` (a single page app: sidebar with modules and lessons, next/back buttons, progress bar) and one template per block type.
- `course.js`: the carousel, flip cards, timeline, quiz checking with feedback, and Chart.js charts drawn from the table JSON.
- Accessible: keyboard navigation, alt text from captions, good colour contrast. Works on phones.
- All vendor files are local (download `chart.umd.js` and `cytoscape.min.js` into `static/vendor/`; check their licenses, both are MIT).
- CLI: `scormsmith render --course demo` and `scormsmith preview --course demo` (starts a local server and opens the browser).
- **Tests:** the HTML contains every lesson; each block type renders; no external `http` links in the output.

### M8: SCORM 1.2 package
- `manifest.py` builds `imsmanifest.xml`: SCORM 1.2 schema version, one organization, one SCO (`adlcp:scormtype="sco"`) pointing to `index.html`, and **every file in the package listed** as a resource file.
- `scorm.js` (write it yourself, about 60 lines):
  - find the API: walk up `window.parent` and then `window.opener`, looking for `window.API`;
  - `LMSInitialize("")` on load;
  - save progress in `cmi.suspend_data` (which lessons were viewed) and restore it on the next launch;
  - set `cmi.core.lesson_status` to `completed` when every lesson has been viewed;
  - set `cmi.core.score.raw` (0–100), `score.min` and `score.max` from the quizzes;
  - `LMSCommit("")` after each change and `LMSFinish("")` on unload;
  - if no API is found (opened outside an LMS), run normally and just skip tracking.
- `packager.py`: zip the site with `imsmanifest.xml` at the root of the zip.
- CLI: `scormsmith package --course demo -o out/demo.zip`.
- **Test it in a real LMS:** upload to SCORM Cloud (free trial account) or run Moodle locally in Docker. Check that it launches, that completion reports, that the score reports, and that resume works.
- **Tests:** the manifest is valid XML; every file in the zip is listed in the manifest; every manifest file exists in the zip; the manifest is at the zip root.

### M9: Concept map
- From the NetworkX graph, keep the top 30–50 entities (by degree) and their links.
- Add a "Concept map" page to the course: an interactive Cytoscape.js graph. Click a node to see its description and which lessons cover it.
- Save the subgraph as JSON in the site (no server needed).
- **Tests:** the subgraph has at most N nodes; every node links to at least one lesson or is dropped.

### M10: Evals (real model)
- `evals/docs/`: 3–5 documents you're allowed to use (for example, Government of Canada guides under the Open Government Licence, or your own notes). **Never use documents you don't have the rights to.**
- `evals/questions.json`: 10–20 questions per document, each with the section ids that should come back.
- `run_evals.py` measures:
  - **retrieval hit rate:** how often the expected section is in the top 5;
  - **grounding pass rate:** the share of blocks that pass every check on the first try;
  - **quiz validity:** the share of quiz questions that pass;
  - **coverage:** the share of source sections used by the outline;
  - time per stage.
- Save results to `evals/results/<model>.json` and add a table to the README (one row per run, like TrailSense).
- Compare `qwen3.5:9b` with `qwen3:30b-a3b`.

### M11: End to end + polish
- `scormsmith build input1.pdf input2.docx --title "..." --audience beginner -o course.zip` runs every stage, shows progress, and stops at `plan` if you pass `--review` (so you can edit the outline and then run `scormsmith build --resume`).
- Clear error messages: Ollama not running, model missing, unsupported file, empty document.
- README: what it does, a GIF or screenshots of a real course, how to run it, the eval table, the architecture diagram, and limitations.
- Publish one demo course built from a public document.

---

## 8. Risks and how we handle them

| Risk | Plan |
|---|---|
| A small model builds a weak graph | Start with the 9B model; compare with 30B-A3B in evals; keep the graph optional for planning |
| LightRAG indexing is slow | Cache: skip indexing if `chunks.json` hasn't changed; use small documents in development |
| LightRAG's API changes between versions | Pin the version; keep all LightRAG code in `lightrag_store.py` only |
| Can't map LightRAG results back to our ids | Fallback `SimpleVectorStore` for retrieval (M4) |
| The LLM invents facts | Required `source_ids`, the number check, and charts drawn only from real tables |
| Bad quiz questions | Quiz rules in `checks.py`, plus the evals |
| The LMS rejects the package | Every file listed in the manifest, no external links, and a test in SCORM Cloud or Moodle |
| Scanned PDFs (images of text) | Docling OCR can handle them, but it's slow; leave them out of version 1 and show a clear message |

---

## 9. Conventions

- Commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`; one milestone can be several commits.
- No secrets in the repo; `.env` is in `.gitignore`.
- Every stage logs what it did and how long it took.
- Simple English in the README and code comments.
- Before each Claude Code session: "Read build.md. We're on milestone Mx. Don't start the next milestone."

---

## 10. Later (version 2)

- **Web upload page:** FastAPI + React (Vite). The flow is upload → live progress → review and edit the outline → concept map → preview in an iframe → download the zip. Jobs run in the background (FastAPI BackgroundTasks first, then Redis + RQ).
- **Claude as a swap-in** `LLMClient`, plus evals comparing it with the local models.
- **Image understanding** with a local vision model, to write captions for source images.
- **SCORM 2004 / cmi5** output options.
- **Several languages**, reusing the translation workflow idea from dominKnow.

---

## 11. Resume line (once M8 is done)

> **ScormSmith** | Python, Docling, LightRAG, LangGraph, NetworkX, Ollama, Pydantic, Jinja2, Chart.js
> RAG pipeline that turns PDFs, Word files and slide decks into interactive SCORM courses: it parses and chunks documents, builds a knowledge graph, plans lessons, and generates grounded content in a LangGraph generate-check-retry loop where every block cites its source. Charts come only from real source tables, and quizzes are checked by code. Tested in a real LMS.
