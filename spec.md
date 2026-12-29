# TenderNest — Build Specification

This is the single source of truth for building TenderNest. Every phase below is built, tested, committed and pushed before the next one starts. `early_prd.md` is the original brief; where the two differ, this file wins.

**Status legend:** ⬜ not started · 🟨 in progress · ✅ done

| Phase | Name | Status |
| --- | --- | --- |
| 0 | Foundation: repo, config, database, health check | ✅ |
| 1 | AI client, knowledge base, retrieval | ✅ (live check needs keys) |
| 2 | Parser and sample RFPs | ✅ (live check needs keys) |
| 3 | Classification and the RFP pipeline | ✅ (live check needs keys) |
| 4 | Human review: pause, resume, approval options | ✅ |
| 5 | Frontend: dashboard, workspace, approval card | ✅ |
| 6 | Chat assistant | ✅ |
| 7 | Export to Word and Excel | ✅ |
| 8 | Learning loop, answer history, RFP versions | ✅ |
| 9 | Polish: cost tracker, README, demo run | ✅ |
| 10 | Knowledge base upload | ✅ (live check needs keys) |

---

## 1. What we are building

Clients send RFPs and RFIs with many questions. TenderNest reads the file, finds every question, answers routine ones from ABC's library of approved past answers (with sources), and sends sensitive or unclear ones to the bid manager. The bid manager reviews in a chat workspace and exports a clean Word or Excel response.

**Golden rules** (never break these):

1. Never invent an answer. No good match → flag it for a person.
2. Pricing, legal and security questions never get an AI-written answer. Show references only.
3. Client-specific answers (for example ICICI's price) are never suggested for another client. They can appear as references.
4. Answers never mention another client's name.
5. The export never shows sources, match scores or internal notes.
6. Nothing is overwritten: every edit or approval is a new answer version.
7. No secrets in code or Git. Everything model-related comes from `.env`.

---

## 2. Coding standards

Code is written so a beginner can read every line.

- Plain functions, loops and `if` statements. No metaprogramming, no clever one-liners, no custom decorators.
- Descriptive names: `best_match_score`, not `bms`.
- Type hints on function signatures.
- One job per file. Routers only handle HTTP; logic lives in `services/`.
- Short comments that explain *why*, not *what*.
- Clear error messages in API responses (`HTTPException(404, "RFP 7 not found")`).
- Frontend: simple functional components, `useState` / `useEffect`, plain `fetch` in one `lib/api.ts` file.

---

## 3. Architecture

### 3.1 Big picture

```
Upload PDF/Word
   │
   ▼
RFP PIPELINE  (plain Python function run_rfp_pipeline(rfp_id), one run per RFP)
   1. parse       → fast model, one call per ~3,000-character chunk
   2. classify    → keyword rules + smart model in batches of 20
   3. retrieve    → one batch embedding call + Chroma search per question
   4. start one QUESTION GRAPH per question (thread pool, AI_MAX_CONCURRENCY at a time)
                                   │
                                   ▼
QUESTION GRAPH (LangGraph, thread id "question-<id>", SQLite checkpointer)
   decide_route ──► reuse_answer ─────────────────────────┐
        │      ──► draft_answer ──► check_names ──────────┼──► save_ai_answer → "done_by_ai"
        │                              │ (name found /     │
        │                              │  INSUFFICIENT)    │
        └──────────► mark_for_review ◄─┘                   │
                     (writes status "needs_review", reason, matches to app.db)
                          │
                          ▼
                     human_review  (only: decision = interrupt(card payload))
                          │ resumed by POST /questions/{id}/review
                          ▼
                     save_review → "approved" / "edited_and_approved" / "rejected"
```

Why this shape: batch work (classify, embed) is cheaper done for all questions at once, and a plain function is the easiest thing to read. Pausing must happen per question, so question 7 waiting for a person never blocks question 8 — that is where LangGraph earns its place. Every database write happens in its own node **before** `human_review`, because LangGraph re-runs the interrupted node from the top when it resumes.

### 3.2 Folder layout

```
TenderNest/
├── main.py                  # entry point: python main.py → starts the API on :8000
├── requirements.txt
├── .env.example
├── spec.md / early_prd.md / README.md
├── app/
│   ├── config.py            # reads .env into one Settings object
│   ├── database.py          # SQLAlchemy engine, session, create_tables()
│   ├── models/              # SQLAlchemy tables, one file per table
│   ├── schemas/             # Pydantic request/response models
│   ├── routers/             # FastAPI routers: health, rfps, questions, sources, chat, export, knowledge_base
│   ├── services/            # business logic (ai_client, parser, classifier, retrieval, drafting, pipeline, review, export, chat, knowledge_base, client_names)
│   ├── graphs/              # question_graph.py, checkpointer.py
│   └── prompts.py           # every LLM prompt in one place
├── scripts/                 # make_sample_rfps.py, smoke_test_ai.py
├── sample_data/
│   ├── knowledge_base/      # fake ABC past bids + company docs (JSON)
│   └── rfps/                # sample client RFPs (PDF + Word)
├── data/                    # created at runtime, gitignored: app.db, checkpoints.db, chroma/, uploads/, exports/, llm_cache.db
├── tests/                   # pytest, runs with NO API keys (fake models)
└── frontend/                # Next.js app
```

### 3.3 Storage

| Store | Holds | Notes |
| --- | --- | --- |
| `data/app.db` (SQLite, SQLAlchemy) | RFPs, questions, answers, reviews, chat messages, AI usage | Our "notebook". `DATABASE_URL` env var keeps it swappable for PostgreSQL. |
| `data/checkpoints.db` (SQLite, LangGraph `SqliteSaver`) | Frozen state of paused question graphs | LangGraph's "bookmark". Our code never reads it directly. |
| `data/chroma/` (Chroma) | Knowledge base, collection `approved_answers` | Built per machine from uploaded documents on the Knowledge Base page (embedding sizes differ per machine). |
| `data/uploads/`, `data/exports/` | Original files and generated exports | Paths stored in `app.db`. |
| `data/llm_cache.db` | LangChain LLM cache | Same prompt twice → second one is free. Turned off with `ENABLE_LLM_CACHE=false`. |

**SQLite concurrency:** both `app.db` and `checkpoints.db` use WAL mode and a 30-second busy timeout, so the background pipeline and the 2-second UI polling never hit "database is locked". Every worker thread opens and closes its own `SessionLocal()`; sessions are never shared between threads.

### 3.4 Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Pipeline | LangGraph (`StateGraph`, `interrupt`, `Command(resume=...)`, `SqliteSaver`) |
| LLM + RAG | LangChain: `ChatOpenAI`, `OpenAIEmbeddings`, `langchain-chroma`, `create_agent` |
| Database | SQLite via SQLAlchemy 2.x |
| Parsing / export | PyMuPDF, python-docx, openpyxl |
| Frontend | Next.js (App Router, TypeScript), Tailwind, shadcn/ui, OpenUI (`@openuidev/*`) for the approval card |

### 3.5 Environment variables

All providers are called through the **OpenAI-compatible** API format, so the code is identical everywhere and only `.env` changes.

| Variable | Required | Meaning | Mac (Gemini) example | Capgemini example |
| --- | --- | --- | --- | --- |
| `AI_KEY` | yes | Chat model API key | Gemini key | Capgemini key |
| `BASE_URL` | yes | Chat API base URL | `https://generativelanguage.googleapis.com/v1beta/openai/` | `https://openai.generative.engine.capgemini.com/v1` |
| `AI_MODEL` | yes | Smart model: classify, draft, chat | `gemini-2.5-flash` | `claude-haiku-5-5` (switch to `claude-sonnet-5-5` for the demo) |
| `AI_MODEL_FAST` | no | Fast model: parser. Empty → `AI_MODEL` | `gemini-2.5-flash-lite` | `claude-haiku-5-5` |
| `EMBEDDING_MODEL` | yes | Embedding model | `gemini-embedding-001` | `amazon.titan-embed-text-v2:0` |
| `EMBEDDING_BASE_URL` | no | Empty → `BASE_URL` | (empty) | (empty) |
| `EMBEDDING_KEY` | no | Empty → `AI_KEY` | (empty) | (empty) |
| `DATABASE_URL` | no | Default `sqlite:///data/app.db` | | |
| `AI_MAX_CONCURRENCY` | no | Parallel LLM calls while drafting. Default 3 | `2` (free tier limits) | `5` |
| `EMBEDDING_BATCH_SIZE` | no | Texts per embedding request. Default 20 | | |
| `ENABLE_LLM_CACHE` | no | Reuse answers to identical prompts. Default `true` | | |
| `CLASSIFIER_CONFIDENCE_THRESHOLD` | no | Below → human review. Default 0.7 | | |
| `MIN_MATCH_SCORE` | no | Below → "no good match". Default 0.60 | | |
| `REUSE_MATCH_SCORE` | no | At or above → reuse approved answer as is. Default 0.90 | | |
| `NEXT_PUBLIC_API_URL` | frontend | Default `http://localhost:8000` | | |

Thresholds are env vars because similarity scores differ between embedding models; tune them per machine with the sample RFP.

### 3.6 AI client rules (`app/services/ai_client.py`)

The only file that creates models. Everything else calls these three functions.

- `get_chat_model(fast: bool = False) -> ChatOpenAI` — temperature 0, `max_retries=3`, timeout 60 s.
- `get_embeddings() -> OpenAIEmbeddings` — **must** pass `check_embedding_ctx_length=False` (otherwise non-OpenAI providers reject token arrays), `model_kwargs={"encoding_format": "float"}` (some providers reject the SDK's default base64), and `chunk_size=EMBEDDING_BATCH_SIZE`.
- `setup_llm_cache()` — if `ENABLE_LLM_CACHE`, `set_llm_cache(SQLiteCache("data/llm_cache.db"))`, called once at startup.
- **Gemini exception:** when `BASE_URL` points at `generativelanguage.googleapis.com`, `get_chat_model` returns `ChatGoogleGenerativeAI` instead of `ChatOpenAI`. Gemini requires a "thought signature" on tool calls that its OpenAI-compatible endpoint drops, which breaks the chat agent. Replies from this client are lists of content blocks, so always read text with `message.text` (or `read_reply_text`), never `str(message.content)`.
- Structured output always uses `with_structured_output(Schema, method="function_calling")`. Tool calling is confirmed on the Capgemini endpoint; JSON-schema mode is not.
- Structured-output schemas use **no `Optional` / union fields** (Gemini's compatible endpoint rejects `anyOf`); use `""` or `0` defaults instead. List results are wrapped in one object, e.g. `class QuestionList(BaseModel): questions: list[ParsedQuestion]`.

### 3.7 Data model (`app.db`)

| Table | Columns |
| --- | --- |
| `rfps` | id, client_name, client_industry, file_name, file_path, version (int, default 1), parent_rfp_id (nullable, for versions), status, error_message, created_at |
| `questions` | id, rfp_id, order_no (1, 2, 3… position in the file), question_number (string, the client's own numbering such as "2.1", may be ""), section (may be ""), text, category, classifier_confidence, needs_human (bool), review_reason (text, e.g. "Tagged: pricing"), status, retrieved_matches (JSON list), created_at |
| `answers` | id, question_id, version, text, source_refs (JSON list), match_score, origin, approved_by, created_at |
| `reviews` | id, question_id, decision, chosen_option, reviewer, mark_client_specific (bool), created_at |
| `chat_messages` | id, rfp_id, role (`user` / `assistant`), content, message_type (`text` / `welcome` / `completion`), created_at |

Approval cards are **not** stored as chat messages. The frontend builds them from the live question list (every question with status `needs_review`), so a card disappears the moment its question is resolved and can never go stale.
| `ai_usage` (phase 9) | id, rfp_id (nullable), model, purpose, input_tokens, output_tokens, created_at |

**RFP status:** `uploaded` → `parsing` → `classifying` → `retrieving` → `drafting` → `in_review` (some questions wait for a person) → `completed` (all resolved). `failed` on error, with `error_message`.

**Question status:** `pending` → `done_by_ai` or `needs_review` → `approved` / `edited_and_approved` / `rejected`.

**Answer origin:** `library` (approved answer reused as is), `ai` (drafted), `option` (bid manager picked a suggested option), `custom` (bid manager wrote it), `chat` (rewritten through the chat assistant), `carried_over` (from the previous RFP version).

**Retrieved match** (stored in `questions.retrieved_matches` and `answers.source_refs`):
```json
{"ref_id": "chroma-doc-id", "title": "Past bid: ICICI 2025", "section": "4.2", "client": "ICICI Bank",
 "category": "security", "client_specific": false, "score": 0.83, "answer_text": "...", "snippet": "..."}
```

### 3.8 Knowledge base (Chroma collection `approved_answers`)

- Cosine distance (`collection_metadata={"hnsw:space": "cosine"}`). Similarity shown to users = `max(0, 1 - distance)`, rounded to 2 decimals.
- **What gets embedded:** for past-bid and in-app approved answers, `page_content` is **the question only** (an RFP question is matched against past questions, which gives far better scores than matching against question + answer). The answer is stored in metadata `answer_text`. For company-document sections, `page_content = heading + "\n" + text` and `answer_text` is the section text.
- Metadata (no `None` values — Chroma rejects them; use `""`): `source_type` (`past_bid` / `company_doc` / `approved_in_app`), `title`, `section`, `client`, `industry`, `category`, `date`, `approver`, `version`, `superseded` (bool), `client_specific` (bool), `answer_text`, `normalized_question` (lowercase, punctuation and extra spaces removed; `""` for company docs).
- **Batch search:** `embeddings.embed_documents(all_question_texts)` once, then `vector_store.similarity_search_by_vector_with_relevance_scores(vector, k=5, filter={"superseded": False})` per question (public API, no extra embedding calls). Convert the returned distance to similarity ourselves as above.
- **Search rules:** filter out `superseded = true`. Return top 5. Results with `client_specific = true` from a *different* client are kept but marked reference-only — never used to draft and never selectable as an option. When two results score within 0.02, prefer the one whose `industry` matches the RFP's industry.

### 3.9 Client-name check (`app/services/client_names.py`)

- Each past-bid file lists `client_aliases`, e.g. `["ICICI Bank", "ICICI"]`.
- `find_other_client_names(text, current_client) -> list[str]` — case-insensitive, whole-word regex (`\bICICI\b`) for every alias of every **other** known client. The current RFP's client and its aliases are excluded. Aliases shorter than 3 characters and generic words (`Bank`, `Ltd`, `Retail`…) are never used alone.

### 3.10 Routing rules (pure function `decide_route`, fully unit-tested)

In order, first match wins:

1. Category is `pricing`, `legal`, `security` or `new_commitment` → **review**, reason `"Tagged: <category>"`.
2. Classifier confidence < threshold → **review**, reason `"Unsure how to classify this question"`.
3. No usable match, or best usable score < `MIN_MATCH_SCORE` → **review**, reason `"No approved answer above the match threshold"`.
4. Best usable score ≥ `REUSE_MATCH_SCORE` and its text mentions no other client's name → **reuse** (copy the approved answer, origin `library`, no LLM call).
5. Otherwise → **draft** (one LLM call). If the draft still mentions another client's name → **review**, reason `"Draft mentions another client"`.

"Usable" = not superseded and not client-specific to another client.

### 3.11 Review options and decisions (exact contract)

- **Sensitive questions** (`pricing`, `legal`, `security`, `new_commitment`): `draft_answer` is never called. Selectable options = usable library matches (a human picks a real approved answer; nothing AI-written). Default selection = "Write my own". Pricing answers are always `client_specific`, so they show up as reference-only and are never selectable.
- **Other review questions:** selectable options = the AI draft (if one exists, `option_id = "ai_draft"`) followed by usable matches.
- `option_id` = the match's `ref_id`, `"ai_draft"`, or `"custom"` ("Write my own").
- `POST /questions/{id}/review` body: `{action, option_id, text, mark_client_specific}`:
  - `approve` + `option_id` (a `ref_id` or `"ai_draft"`) → answer text copied from that option → status `approved`.
  - `edit` + `text` (non-empty) + `option_id` (the option it started from, or `"custom"`) → status `edited_and_approved`. "Write my own" always submits `edit` with `option_id = "custom"`.
  - `reject` → status `rejected` (exported as "To be discussed with the client.").
  - `"ai_draft"` is refused for sensitive questions (400).
- **Double-submit safety:** the graph is resumed only when `status == "needs_review"` **and** `graph.get_state(config).next` is not empty. A question already resolved accepts only `edit` (creates a new answer version, applied directly by `review_service.apply_decision`); `approve` / `reject` on it return 409.

---

## 4. Phases

### Phase 0 — Foundation ✅

**Objective:** a clean, runnable skeleton anyone can start from a fresh checkout.

**Build:**
- `.gitignore` (Python, Node, `.env`, `.venv`, `data/`, `.DS_Store`, `frontend/node_modules`, `.next`).
- `.env.example` with every variable from §3.5, empty values, one comment line each.
- `requirements.txt` with pinned versions that install on Python 3.12.
- `main.py` → runs `uvicorn app.main_app:app` on port 8000 with reload. `app/main_app.py` builds the FastAPI app: CORS for `http://localhost:3000`, includes routers, creates `data/` folders and tables on startup.
- `app/config.py` — reads `.env` with `python-dotenv` into a simple `Settings` dataclass, applies defaults and fallbacks (`AI_MODEL_FAST` → `AI_MODEL`, etc.). Missing required AI variables must **not** crash startup; AI calls raise a clear error ("AI_KEY is not set in .env") when used.
- `app/database.py` + all `app/models/*.py` tables from §3.7 (except `ai_usage`).
- `GET /health` → `{"status": "ok", "ai_configured": bool, "embeddings_configured": bool}`.
- `tests/` with pytest config; tests use a temporary SQLite database.

**Tests:** `pytest` passes; `python main.py` starts; `/health` returns 200 with no `.env`.

**Done when:** fresh clone + `pip install -r requirements.txt` + `python main.py` works.

### Phase 1 — AI client, knowledge base, retrieval ✅

**Objective:** the "library" exists and search returns sensible matches.

**Build:**
- `app/services/ai_client.py` per §3.6.
- *(Replaced in Phase 10: these JSON files are now unit-test fixtures in `tests/fixtures/knowledge_base/`.)* `sample_data/knowledge_base/`:
  - `past_bids/icici_bank_2025.json`, `past_bids/axis_bank_2024.json` (banking), `past_bids/globex_retail_2025.json` (retail). Each: `{client, industry, date, approver, items: [{section, question, answer, category, client_specific}]}`, 15–20 items, covering security, backup/DR, SLA, support, methodology, team, compliance, pricing (client_specific), legal. Some ICICI answers deliberately mention "ICICI" in the text.
  - `company_docs/*.json`: security fact sheet, backup & disaster recovery, standard SLA, delivery methodology, company profile. Each: `{title, category, date, sections: [{heading, text}]}`.
  - One older answer superseded by a newer one (e.g. 2024 "ISO 27001" vs 2025 "ISO 27001 and SOC 2 Type II").
- `app/services/knowledge_base_service.py`: `load_sample_documents(reset: bool)`, `get_known_client_names()`.
- `app/services/retrieval_service.py`: `search_approved_answers(question_text, rfp_client, rfp_industry)` and `search_many(questions, ...)` (one batch embedding call) applying §3.8 rules.
- `GET /knowledge-base/stats`. *(The load script and `POST /knowledge-base/load` were removed in Phase 10.)*
- `scripts/smoke_test_ai.py`: one chat call, one structured-output call, one embedding call; prints OK/FAIL for each. Run by the user with real keys.

**Tests (no keys):** use `langchain_core.embeddings.DeterministicFakeEmbedding` with a temporary Chroma directory: loading counts, superseded filtered out, other-client client-specific marked reference-only, industry tie-break.

**Manual (with keys):** `python scripts/smoke_test_ai.py`; load the KB; search "How often do you back up data?" returns the backup answers on top.

### Phase 2 — Parser and sample RFPs ✅

**Objective:** a PDF or Word file becomes a clean, ordered list of questions.

**Build:**
- `scripts/make_sample_rfps.py` generates `sample_data/rfps/hsbc_rfp.docx` and `hsbc_rfp.pdf` (same 18 questions, numbered sections, a table of questions in the Word file) and a smaller `small_test_rfp.docx` (10 questions). The HSBC mix: ~5 near-identical to past answers, ~5 similar-but-different, ~4 sensitive (pricing, liability, data residency/security, a new commitment such as "Will you commit to 99.99% uptime?"), ~3 with no match at all, plus intro text and instructions that are **not** questions.
- `app/services/parser_service.py`:
  - `extract_pages(file_path) -> list[str]` — PyMuPDF for `.pdf`; python-docx for `.docx` (paragraphs **and** table cells, in document order). Unsupported or empty files → clear error.
  - `extract_questions(pages) -> list[ParsedQuestion]` — fast model, one structured-output call per page, each page sent with the last ~500 characters of the previous page so questions split across pages are not lost; drops duplicates from the overlap. `ParsedQuestion = {number, section, text}`.
- Prompt in `app/prompts.py`: extract only requirements/questions the client wants answered; keep the client's numbering; ignore instructions, headings and boilerplate.

**Tests (no keys):** text extraction from the generated PDF and DOCX (including table text); overlap de-duplication with a fake extractor.

**Manual (with keys):** parse both HSBC files → 18 questions each, in order.

### Phase 3 — Classification and the RFP pipeline ✅

**Objective:** upload → every question classified, matched, and either answered or waiting for a person. No UI yet.

**Build:**
- `app/services/classifier_service.py`:
  - `keyword_category(text) -> str | None` — plain keyword lists for pricing, legal, security, new_commitment.
  - `classify_questions(questions) -> list[Classification]` — questions without a keyword hit go to the smart model in batches of 20; result `{question_number, category, confidence}`. Missing results are re-asked once, then default to `general` with confidence 0.0 (→ human).
- `app/services/drafting_service.py`: `draft_answer(question, usable_matches) -> str` with the "only use the provided content; never mention other client names; if content is insufficient say INSUFFICIENT" prompt. `INSUFFICIENT` → review.
- `app/graphs/rfp_graph.py`: linear `parse_document → classify_questions → retrieve_answers → start_question_workflows`; each node updates `rfps.status`.
- `app/graphs/question_graph.py` + `app/graphs/checkpointer.py` (`SqliteSaver` on `data/checkpoints.db`, `check_same_thread=False`). Thread id = `question-<id>`. Nodes per §3.1. `decide_route` per §3.9. Question workflows run with `graph.batch(..., max_concurrency=AI_MAX_CONCURRENCY)`.
- `POST /rfps` (multipart: `file`, `client_name`, `client_industry`) → saves file, creates the RFP, runs the RFP graph in a FastAPI background task, returns `{rfp_id}`.
- `GET /rfps` (dashboard list with counts: total, done_by_ai, needs_review, resolved) and `GET /rfps/{id}` (questions with status, category, reason, current answer, sources).
- On startup, RFPs stuck in a processing status are marked `failed` ("Server restarted during processing").

**Tests (no keys):** `decide_route` (every rule), keyword rules, batch classification with a fake model, a full pipeline run with monkeypatched parser/classifier/drafter + fake embeddings → correct statuses, sensitive questions have no AI answer.

**Manual (with keys):** upload HSBC → statuses match the intended mix.

### Phase 4 — Human review ✅

**Objective:** paused questions get the bid manager's decision and resume — even after a server restart.

**Build:**
- `human_review` node calls `interrupt({...card payload...})`. Anything before `interrupt()` in that node must be safe to run twice (LangGraph re-runs the node on resume).
- `app/services/review_service.py`:
  - `build_review_options(question)` — options only from real usable matches (plus the AI draft if one exists), each with source chip text (`"Past bid: ICICI 2025, section 4.2"`) and score. Reference-only matches listed separately. "Write my own" always last; default selection is "Write my own" for pricing/legal/security/new_commitment.
  - `apply_decision(question_id, decision)` — writes a new `answers` row (next version) and a `reviews` row; updates status.
- `POST /questions/{id}/review` body: `{action: "approve" | "edit" | "reject", option_id?: str, text?: str, mark_client_specific?: bool}`. If the question's graph is paused → resume with `Command(resume=decision)`; otherwise (e.g. editing a `done_by_ai` answer) → call `apply_decision` directly.
  - approve → `approved`; edit/custom text → `edited_and_approved`; reject → `rejected` (exported as "To be discussed with the client.").
  - Validation: `approve` needs `option_id`; `edit` needs non-empty `text`; sensitive questions cannot be approved with an AI-drafted option.
- `GET /questions/{id}` (detail with options, reference-only matches, answer history), `GET /sources/{ref_id}` (snippet + context from Chroma).
- When the last open question is resolved: RFP status → `completed`.

**Tests (no keys):** interrupt → resume per action; validation errors; **restart test** (new checkpointer + graph object on the same `checkpoints.db` resumes correctly); option list never contains another client's client-specific answer.

### Phase 5 — Frontend ✅

**Objective:** the bid manager can do the whole flow in the browser.

**Build (`frontend/`):** Next.js App Router + TypeScript + Tailwind + shadcn/ui.
- `lib/api.ts` — every backend call in one place; `lib/types.ts` — shared types.
- **Dashboard `/`:** RFP cards (client, version, status badge, progress bar "12 of 18 resolved"), "Upload RFP" dialog (file, client name, industry).
- **Workspace `/rfps/[id]`:** left: question list with status badges ("Done by AI", "Needs review", "Approved"…) and live counters; right: chat panel. Export button top right (enabled when no question needs review).
- Processing view: animated step indicator (Parsing → Classifying → Searching → Drafting) + counters updating via polling every 2 s while the RFP is processing.
- **Approval card** in the chat for each `needs_review` question: question, reason, option radio list with source chips + match %, reference-only list, "Write my own" textarea, Approve / Edit / Reject, "client-specific" checkbox.
- **OpenUI decision (researched and build-verified on Next 16 / React 19 / Tailwind 4):**
  - Install only `@openuidev/react-lang` (+ `zod`). Do **not** install `@openuidev/react-ui` or `@openuidev/react-headless`.
  - `components/approval/openui-library.tsx` (`"use client"`): `defineAction` `SubmitReviewDecision` (params: `questionId`, `decision`), `defineComponent` `ApprovalCard` (props via `zod/v4`: questionId, questionText, flagReason, category, options[], referenceOnly[], defaultOptionId, approveAction / editAction / rejectAction as `action()`), rendered with shadcn parts. `createLibrary({ root: "ApprovalCard", components: [...], actions: [...] })` at **module scope**.
  - `lib/approval-card-spec.ts`: `buildApprovalCardSpec(question) -> string` turns question JSON into an OpenUI Lang string, using `JSON.stringify` for every value (no hand-written quoting). No LLM.
  - `<Renderer library={...} response={spec} isStreaming={false} onAction={...} />`. `onAction` reads `event.params` and `event.formState` (selected option, text, checkbox, synced with `useSetFieldValue`) and calls `POST /questions/{id}/review`.
  - **Gotcha:** buttons must call `triggerAction(label, formName, props.approveAction)` with the action object parsed from the spec. A hand-built `{type, params}` for a registered action is silently ignored.
  - A small test (or build-time check) parses a sample spec with `createParser(library.toJSONSchema(), library.root)` and expects no errors.
- Source preview: clicking a chip opens a centred modal with the match score, the snippet highlighted and nearby sections (`GET /sources/{ref_id}`).

**Tests:** `npm run build` and `npm run lint` pass; manual end-to-end in the browser with the backend.

### Phase 6 — Chat assistant ✅

**Objective:** the bid manager can ask questions, get rewrites, and understand flags.

**Build:**
- Welcome message posted when processing finishes — built from data, **no LLM call**: client, industry, similar past clients from the KB (same industry), question count, how many done / need review.
- Completion message when the last question resolves: "Everything is checked. Do you want anything more?"
- `app/services/chat_service.py`: LangChain `create_agent` with tools `search_knowledge_base(query)`, `get_question(question_number)`, `explain_flag(question_number)`, `apply_rewrite(question_number, new_text)` (refuses pricing/legal/security/new_commitment; creates an answer with origin `chat`).
- `GET /rfps/{id}/chat` history; `POST /rfps/{id}/chat` streams the reply (Server-Sent Events). Messages saved in `chat_messages`.

**Tests (no keys):** tool functions directly; `apply_rewrite` refuses sensitive questions; history endpoint.

### Phase 7 — Export ✅

**Build:** `app/services/export_service.py` + `GET /rfps/{id}/export?format=docx|xlsx|both` (`both` → zip). Questions in original order with the latest approved answer; rejected → "To be discussed with the client."; `done_by_ai` included. **No** sources, scores, statuses or client names from other bids. Returns 409 while questions still need review.

**Tests:** generated files contain every answer and none of: `ref_id`s, "Past bid", other clients' names, scores.

### Phase 8 — Learning loop, answer history, RFP versions ✅

**Build:**
- On approval (`approved` / `edited_and_approved`): add the final answer to Chroma (`source_type=approved_in_app`, client, industry, category, `client_specific` = pricing category or reviewer's checkbox). Existing non-superseded entries from the same client with the same `normalized_question` are marked `superseded` (exact match on normalized text, not a similarity threshold — see the review note in the change log). Rejected and intermediate edits are never added.
- Answer history panel per question in the workspace (all versions, origin, who, when).
- `POST /rfps/{id}/versions`: upload a revised file → new RFP row (`parent_rfp_id`, version+1); questions whose normalized text equals an approved question of the previous version get that answer with origin `carried_over`; the rest go through the normal pipeline.

**Tests:** learning-loop add/supersede rules; carry-over by text match.

### Phase 9 — Polish ✅

**Build:** `ai_usage` table filled by a LangChain callback in `ai_client.py`; `GET /usage` + small spend indicator in the UI (estimated cost from a price table in config). README with setup steps for Mac and the Capgemini laptop. `docs/concepts.md`: every LangChain / LangGraph / RAG concept the project uses, in plain words, each linked to the file that uses it — the team's study guide. A 100-question sample RFP for a final timing/cost check. Final end-to-end demo run.

---

### Phase 10 — Knowledge base upload ✅

**Objective:** the bid manager builds the answer library in the browser by uploading PDF or Word documents. The app no longer reads any JSON knowledge-base file.

**Build:**
- Table `kb_documents` (`app/models/kb_document.py`): file, `doc_type` (`past_bid` or `company_doc`), title, client name, aliases, industry, date, `status` (`processing` → `ready` or `failed`), plain error message, `entry_count`.
- `app/services/kb_import_service.py`, run as a background task like the RFP pipeline: read the file with the parser's `read_document_blocks` and `split_into_chunks`, one fast-model structured-output call per chunk (the tail of the previous chunk is passed along; at most `AI_MAX_CONCURRENCY` calls at once) returning `{section, question, answer, category, client_specific}`, then clean up and add to Chroma with the same metadata as before plus `kb_document_id`. A past bid gives one entry per question and answer; a company document gives one entry per section. Answers are copied word for word.
- Clean-up rules: entries with an empty answer are dropped; a repeated question in one document is kept once (the longer answer wins); pricing is always client-specific; company documents are never client-specific and have no client.
- `get_known_clients()` now reads the database: one entry per past-bid client (case-insensitive), with the user's other names plus an automatic short name ("ICICI Bank" → "ICICI") when 3 or more characters remain after removing generic words.
- Endpoints: `GET` and `POST /knowledge-base/documents`, `GET /knowledge-base/documents/{id}/entries`, `DELETE /knowledge-base/documents/{id}` (removes the entries, the file and the row; refused while processing), `GET /knowledge-base/stats`. Documents stuck in `processing` at startup are marked `failed`.
- Removed: `load_sample_documents`, `POST /knowledge-base/load`, `scripts/load_knowledge_base.py`, `scripts/seed_demo_data.py`.
- Frontend: `/knowledge-base` page (upload dialog for both types, document list with live status polling, "View entries", delete with confirmation, entry totals, empty state). The dashboard shows a notice when the library is empty.

**Tests (no keys):** import of a past bid and a company document with a fake extractor (metadata keys, ids, pricing forced client-specific, duplicates and empty answers dropped), plain failure messages, known clients from database rows including the automatic alias, delete removes the Chroma entries, endpoint validation. The old JSON files and their builder live in `tests/fixtures/knowledge_base/` and `tests/kb_fixture.py`, for retrieval and pipeline tests only.

**Manual (with keys):** upload a small document and check "View entries".

---

## 5. Definition of Done (every phase)

1. Code follows §2.
2. `pytest` passes with no API keys; frontend phases also pass `npm run build` and `npm run lint`.
3. Manual checks that need real keys are listed in the phase report, marked "needs keys" if not run.
4. This file's status table and the phase section are updated.
5. One or more commits pushed to GitHub with clear messages. No AI attribution in commits.

## 6. Open questions

- Does sir want an internal compliance matrix with sources in addition to the client export? (Phase 7 can add it as an extra sheet.)
- Confirm that "upload a version" means RFP versions (Phase 8).
- Submission naming convention.

## 7. Change log

- 2026-12-14 — Spec created.
- 2026-12-14 — Independent review (Gemini Hydrogen) applied: RFP-level LangGraph replaced by a plain `run_rfp_pipeline()`; `mark_for_review` node writes to the database before the interrupt; thread pool instead of `graph.batch`; SQLite WAL + 30 s timeout; ~3,000-character parse chunks; past-bid entries embed the question only; client-name aliases with whole-word matching; exact review-option contract (§3.11); approval cards built from live question state; `question_number` column; `reload_dirs=["app"]`. Kept the LLM cache (budget) behind `ENABLE_LLM_CACHE`.
- 2026-12-14 — Phase 0 done. Python 3.12, pinned: fastapi 0.168.0, langchain 1.6.0, langgraph 1.3.3, langgraph-checkpoint-sqlite 3.2.0, chromadb 1.5.9, langchain-chroma 1.2.0, langchain-openai 1.8.10, sqlalchemy 2.1.10. Use `import pymupdf` (not `fitz`).
- 2026-12-14 — OpenUI decision recorded in Phase 5 (Hydrogen research, build-verified): `@openuidev/react-lang` only, card spec built in the frontend.
- 2026-12-14 — Phase 1 done: 3 past bids (ICICI, Axis, Globex; 17 items each), 5 company docs, retrieval with batch embedding, client-name check. 22 tests pass without keys. Live smoke test and KB load still need a `.env`.
- 2026-12-14 — Phase 2 done: HSBC RFP (18 questions, PDF + Word with a question table, one question split across a PDF page) and a 10-question small test RFP with `expected_questions.json`; parser reads blocks in order, chunks to ~3,000 characters, extracts with the fast model, removes overlap duplicates. 33 tests pass. Live extraction still needs keys.
- 2026-12-14 — Phase 3 done: keyword + batched LLM classification, routing rules, question graph with interrupt/resume (restart-tested), pipeline with thread pool, upload/list/detail endpoints, basic `apply_decision`. Independent review (Hydrogen) found 9 defects, all fixed: safe reply-text parsing and INSUFFICIENT detection, classifier failures fall back to human review, reference-only matches and `ai_draft` on sensitive questions can never be approved, thread-safe graph init, RFP status refreshed in the same transaction, unique answer versions, empty-file and long-name upload checks. 78 tests pass.
- 2026-12-14 — Phase 4 done: review options (§3.11), `POST /questions/{id}/review` validates before resuming (a bad decision never consumes the pause), double-submit → 409, edits on resolved questions add a version, `GET /questions/{id}` with history, `GET /sources/{ref_id}` with sibling sections. `GET /rfps/{id}` includes `review_options` for `needs_review` questions. 93 tests pass.
- 2026-12-14 — Phase 7 done (built in parallel with Phase 5): Word response + Excel compliance matrix (No., Section, Question, Response, Status) + zip; 409 until every question is resolved; export refuses answers that mention another client. 101 tests pass.
- 2026-12-15 — Phase 5 done: Next 16 / React 19 / Tailwind 4 / shadcn frontend — dashboard with upload and live progress, workspace with question list, processing steps, OpenUI approval cards (`npm run check:openui` parses generated specs with zero errors), source preview sheet, edit dialog, export menu. `scripts/seed_demo_data.py` creates demo RFPs for testing without API keys. Lint and build pass; approve flow verified in a browser.
- 2026-12-15 — Live AI verified on the Mac with Gemini (`gemini-3.5-flash-lite` / `gemini-3.1-flash-lite`, `gemini-embedding-2`): the 10-question RFP runs in ~18 s and every question takes its intended route after tuning the classifier prompt.
- 2026-12-15 — Phase 6 done: welcome message (no LLM) with similar past clients and counts, completion message, `create_agent` chat with `search_knowledge_base`, `get_question`, `explain_flag`, `apply_rewrite` (refuses sensitive questions and other client names; resumes paused graphs), SSE streaming with tool chunks filtered out, chat panel with suggestions. Live-tested on Gemini after adding the native Gemini client (thought-signature issue). 111 tests pass.
- 2026-12-15 — Phase 8 done: approved answers are added to Chroma after the database commit (failures never block a review), same-client same-question entries are superseded, answer history panel, `POST /rfps/{id}/versions` with carry-over of approved answers, dashboard shows only the latest version. Live-checked: one approval added `approved_in_app:20:v1`. 118 tests pass.
- 2026-12-15 — Phase 9 done: `ai_usage` table filled by a callback on every chat model (cached replays not counted), `GET /usage` with estimated cost and a dashboard indicator, 100-question `large_test_rfp.docx`, README for Mac and Capgemini setup, `docs/concepts.md` study guide (17 concepts, reading order, Q&A). 124 tests pass.
- 2026-12-15 — Claude-style UI: dashboard cards with monograms, workspace as a centred chat with a toggleable question sidebar (Cmd/Ctrl+B), light/dark theme, `motion` animations, markdown replies. Clicking a question sends "Let's review question X" through the normal chat; its card appears under the reply. Source preview is a centred modal. The chat stream adds a `status` event when the agent starts a tool.
- 2026-12-15 — Phase 10 done: the answer library is built from documents uploaded on a Knowledge Base page (the fast model extracts and tags the entries) instead of JSON files. 142 backend tests pass; the JSON files became test fixtures.
