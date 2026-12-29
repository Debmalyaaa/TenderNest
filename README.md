<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner.svg" alt="TenderNest: RFP answers grounded in what you have already approved. A person decides every price, promise and legal term." width="100%">
</picture>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-000000?logo=nextdotjs&logoColor=white">
</p>

TenderNest reads an **RFP** (a client's list of questions), finds every question in it, and drafts answers **only from your library of approved past answers**, showing where each one came from. Pricing, legal, security and unclear questions are never answered by the AI. They go to a person, who reviews them in a chat workspace and exports a clean Word or Excel response.

[Open the free browser edition](https://debmalyaaa.github.io/TenderNest/) to import PDF or Word (.docx) text and match questions by keyword, review answers and export approved rows as CSV. No key is needed. The public edition keeps work in memory only. Export before refreshing or closing the tab.

## Live deployment (free tier)

- **Frontend (Vercel):** [https://tender-nest.vercel.app/](https://tender-nest.vercel.app/)
- **Backend API (Render):** [https://tendernest-api.onrender.com](https://tendernest-api.onrender.com) ([health check](https://tendernest-api.onrender.com/health))
- **Render Blueprint:** [render.yaml](render.yaml) (uses `$PORT`, configures CORS via `CORS_ORIGINS` / `CORS_ORIGIN_REGEX`, and recreates local `data/` folders automatically on restart)

> **Free-tier note:** Render sleeps after ~15 minutes of inactivity (the first request after a break wakes it up in ~30–60 seconds) and wipes local files (`data/` SQLite, Chroma, uploads) on restart/redeploy.

The public dashboard uses the local header, theme switch and review preview. Its data stays in the browser. AI, database storage and chat run only in the full app. To refresh the browser bundle after UI changes, run `npm run build` followed by `node scripts/build-browser.mjs` inside `frontend`.

Browser imports use bundled PDF.js 6.5.438 and fflate 0.8.4. See [third-party licenses](docs/vendor/). Review extracted lines before matching. Scans need OCR first.

TenderNest is a permitted adaptation of software by Amandeep (@AmanTechWiz). The original copyright and third-party notices remain in [LICENSE](LICENSE).

## Windows quick start

Run these commands from the project folder with Python 3.12 and Node.js installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.\Start-TenderNest.cmd
```

On later runs double-click Start-TenderNest.cmd. Open [the local workspace](http://127.0.0.1:3000/workspace.html) for keyword matching with browser storage. Use Clear workspace on shared computers. Document processing and AI chat require the provider settings below. Restart after changing .env.

## Why

Most RFP questions have been answered before, but the answers live in old files, often outdated or still naming the previous client. TenderNest does the reuse and leaves the judgment to people:

- **Near-identical question?** The approved answer is reused as it is.
- **Related question?** The AI adapts approved content, and never invents facts.
- **Pricing, legal, security, a new commitment, or no good match?** A person decides.

## Features

- Upload a **PDF or Word** RFP. Questions are found even inside tables.
- **Classification** with keyword rules first, then an LLM.
- **RAG retrieval** from a Chroma library of past bids and company documents.
- **One LangGraph per question** that reuses, drafts, or pauses for a human. Paused questions survive a restart.
- **Approval cards** built with OpenUI: pick a past answer, edit it, write your own, or reject.
- **Chat assistant** that explains flags, searches the library and rewrites answers.
- **Export** to Word or Excel, with a plain-language check of anything left to fix.
- **Knowledge base page**: upload past bids and company documents, and TenderNest builds the answer library from them.
- **Learning loop**: final approved answers are added back to the library.
- **Answer history**: every change is a new version; nothing is overwritten.

## How it works

```mermaid
flowchart LR
    U([User]) --> FE["Next.js<br/>OpenUI cards"]
    FE <-->|"REST · stream"| API["FastAPI<br/>+ LangGraph"]
    API <--> ST[("SQLite<br/>+ Chroma")]
    API -.-> AI{{"LLM +<br/>embeddings"}}
```

```mermaid
flowchart LR
    A[Upload] --> B[Parse] --> C[Classify] --> D[Retrieve] --> R{Route}
    R -->|"strong match"| RU[Reuse]
    R -->|"related match"| DR[AI draft]
    R -->|"sensitive · no match"| H[["Human review"]]
    DR -->|"not enough · names a client"| H
    RU --> X[Export]
    DR --> X
    H --> X
    X --> L[("Learn: final answers → Chroma")]
```

- **Parse, Classify, Retrieve** run once per RFP, in batches. **Route** runs in one LangGraph per question.
- **Human review** pauses that question with `interrupt()`. The pause is saved in SQLite, and the reviewer's decision resumes it.
- The routing rules live in one small function: [app/services/routing_service.py](app/services/routing_service.py).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui |
| Generative UI | OpenUI (`@openuidev/react-lang`) |
| API | FastAPI, Pydantic |
| Agents | LangGraph (SQLite checkpointer), LangChain |
| Vector store | Chroma |
| Database | SQLite, SQLAlchemy |
| Files | PyMuPDF, python-docx, openpyxl |
| Models | Any OpenAI-compatible chat and embedding endpoint |

## Getting started

You need **Python 3.12**, **Node.js 20+** and an API key for an OpenAI-compatible model provider.

**1. Backend**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`. The essentials:

```
AI_KEY=<your API key>
BASE_URL=<your provider's OpenAI-compatible URL>
AI_MODEL=<chat model>
EMBEDDING_MODEL=<embedding model>
```

Every other setting is optional and explained in [.env.example](.env.example). Then:

```bash
python scripts/smoke_test_ai.py   # check the keys work
python main.py                    # API on http://127.0.0.1:8000
```

**2. Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**.

**3. Build the answer library**

Click **Knowledge base** on the dashboard and upload your past bid responses and company documents (PDF or Word). TenderNest reads each one, picks out the entries and adds them to the library. The library is empty until you do this, so new RFPs would have nothing to reuse.

## Try it

1. Open **Knowledge base** and upload your past bids and company documents, or the sample PDFs in `sample_data/knowledge_base/` (see `sample_data/TESTING_GUIDE.md`). Wait for the "all documents are in the answer library" notification.
2. Back on the dashboard, click **Upload RFP** and choose `sample_data/rfps/hsbc_rfp.pdf`.
3. Watch the questions get parsed, classified and answered.
4. Open the RFP and review the questions that need you.
5. Ask the chat: *"Why was question 5.2 flagged?"*
6. Click **Export** to download Word or Excel.

## Tests

```bash
pytest                                        # backend, no API key needed
cd frontend && npm run lint && npm run build  # frontend
```

## Project structure

```
app/
  routers/     API endpoints
  services/    the logic: parser, classifier, retrieval, drafting, review, export, chat
  graphs/      the LangGraph question graph
  models/      database tables
  schemas/     request and response shapes
  prompts.py   all AI prompts
frontend/      Next.js app
scripts/       smoke test, sample data
sample_data/   sample documents and RFPs
tests/         backend tests
docs/          study guide (concepts.md)
```

## Learn more

- [spec.md](spec.md): the full specification
- [docs/concepts.md](docs/concepts.md): every LangChain, LangGraph and RAG idea used here, linked to the code
- http://127.0.0.1:8000/docs: interactive API docs

## Troubleshooting

- **Rate limit errors**: lower `AI_MAX_CONCURRENCY` in `.env`.
- **A document shows Failed**: the message says why (for example a scanned PDF with no text). Delete it and upload a text-based copy.
- **Odd or missing matches**: tune `MIN_MATCH_SCORE` for your embedding model, then restart.
- **Changed embedding model**: delete your documents on the Knowledge base page and upload them again.
- **`.env` changes ignored**: restart `python main.py`.

## Credits

- Animated counter and AI status line from [Rare UI](https://rareui.com) by Swami Malode (MIT + Commons Clause + Attribution), copied into `frontend/src/components/ui/`.
- Fonts: Instrument Sans, Bricolage Grotesque and Geist Mono, from Google Fonts (SIL Open Font License).


## License

**All rights reserved.** TenderNest is not open source. You may not use, copy, modify, deploy or distribute any part of it without written permission from the owner. To ask, contact [@AmanTechWiz](https://github.com/AmanTechWiz). See [LICENSE](LICENSE). Third-party components keep their own licences (see Credits).
