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

[**Open TenderNest**](https://tender-nest.vercel.app/) · [API health](https://tendernest-api.onrender.com/health) · [Sample RFP](sample_data/rfps/quick_test_rfp.pdf)

TenderNest helps proposal teams answer requests for proposals (RFPs). Upload a PDF or Word document, compare each question with approved answers, and review the cited sources before exporting to Word or Excel. Pricing, legal and security questions go to a human reviewer.

## Hosted demo

The Next.js dashboard runs on [Vercel](https://tender-nest.vercel.app/). The FastAPI backend runs on Render using [render.yaml](render.yaml).

Use fictional [sample documents](sample_data/knowledge_base/) in the public demo. The backend can take time to wake up, and restarts or redeployments can erase uploads, SQLite records and the Chroma index. Export your work before leaving.

Check [the live API status](https://tendernest-api.onrender.com/health) before testing. The flags report configuration, not successful model calls. If `embeddings_configured` is false, answer matching may be unavailable. The local setup below supports MiniLM for document search.

## Windows quick start

Run these commands from the project folder with Python 3.12 and Node.js installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env  # Fill in the model settings below and save before launching.
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.\Start-TenderNest.cmd
```

Open [the local dashboard](http://127.0.0.1:3000/). On later runs, double-click [Start-TenderNest.cmd](Start-TenderNest.cmd). Restart the backend after changing `.env`.

## Features

- Upload a **PDF or Word** RFP. Questions are found even inside tables.
- **Classification** with keyword rules first, then an LLM.
- **RAG retrieval** from a Chroma library of past bids and company documents.
- **One LangGraph per question** that reuses, drafts, or pauses for a human. SQLite stores the review checkpoint while the database is retained.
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
| Models | OpenAI-compatible chat, plus local MiniLM or a compatible embedding endpoint |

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
EMBEDDING_MODEL=local/minilm
```

MiniLM downloads its model on first use and computes embeddings locally. Chat and document analysis still use your model provider. For hosted embeddings, set `EMBEDDING_MODEL` to the provider model ID. See [.env.example](.env.example) for separate embedding credentials.

Keep API keys in the backend environment. For a hosted deployment, set `NEXT_PUBLIC_API_URL` in Vercel to the Render API origin and `CORS_ORIGINS` in Render to the Vercel origin. Never put credentials in a `NEXT_PUBLIC_` variable.

Start the local API with these commands.

```bash
python scripts/smoke_test_ai.py   # check the keys work
python main.py                    # API on http://127.0.0.1:8000
```

**2. Frontend**

```bash
cd frontend
npm ci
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

TenderNest is a permitted adaptation of software by Amandeep (@AmanTechWiz). The original copyright and third-party notices remain in [LICENSE](LICENSE).

- Animated counter and AI status line from [Rare UI](https://rareui.com) by Swami Malode (MIT + Commons Clause + Attribution), copied into `frontend/src/components/ui/`.
- Fonts: Overused Grotesk and Fragment Mono (SIL Open Font License).


## License

**All rights reserved.** TenderNest is not open source. You may not use, copy, modify, deploy or distribute any part of it without written permission from the owner. To ask, contact [@AmanTechWiz](https://github.com/AmanTechWiz). See [LICENSE](LICENSE). Third-party components keep their own licences (see Credits).
