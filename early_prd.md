# PRD: RFP / RFI Response Assistant

Dec 14, 2026 · @Aman

This PRD is the build brief for Project 2 of the Agentic AI course: an assistant that drafts answers to client RFPs and RFIs from approved content and sends sensitive questions to a person. Team: Amandeep, Ashish Kumar, Debmalya Debnath, Adithya Saha.

## Problem and users

Clients send long RFPs and RFIs, often 100 or more questions, and sales teams answer each one by hand even though most were answered in earlier bids. This is slow, the answers drift from ABC's approved content, and sensitive answers can go out without the right person checking them.

| User | What they do |
| --- | --- |
| Sales rep | Uploads the client's RFP or RFI |
| Bid manager | Reviews pending RFPs, approves or edits answers, exports the final response |
| Pricing, legal and security owners | Own the answers to sensitive questions; the bid manager reaches them from the review screen |

The course material (sir's Agentic AI Project Ideas deck, Project 2) calls this the "Sales assistant for RFP and RFI responses" for sales reps and bid managers answering client tenders.

## Scope

Marks: 65 for must-have items, 15 for explanation and UX, 20 for good-to-have items. Build every must-have first and cleanly; the good-to-haves are where the remaining marks come from.

**Must have**

- Upload an RFP or RFI (PDF or Word) and split it into questions
- Draft an answer to each question from the approved answer library, with sources
- Route pricing, legal and security questions, and any new commitment, to a person
- Clean Python project: `main.py`, `.venv`, `requirements.txt`

**Good to have**

- Compliance matrix exported to Word or Excel
- Bid manager reviews and approves each draft
- Questions with no good match are flagged, not guessed
- Chat assistant in the review workspace, answer history, and approved answers added back to the knowledge base

**Out of scope**

- Deployment (everything runs on localhost; no AWS or Vercel)
- Sending anything to the client; the assistant only exports a file
- Real ABC data; the knowledge base uses sample documents the team creates
- Authentication and multi-user permissions

## User workflow

1. **Dashboard.** The bid manager sees every pending RFP and RFI as a card with its progress, for example 40 of 100 questions done.
2. **Upload.** A sales rep uploads an RFP or RFI as a PDF or Word file. The parser extracts every question.
3. **Classify and draft.** Each question is tagged by category. Routine questions are drafted from the knowledge base with a source and a match score.
4. **Chat workspace.** Clicking a card opens a chat window listing each question as "Done by AI" or "Needs review", with the source behind each answer visible.
5. **Human review.** Each question needing a person appears in the chat as an OpenUI approval card. The bid manager picks a suggested answer, edits it, writes their own, approves or rejects.
6. **Confirmation.** When every question is resolved, the agent replies that everything is checked and asks if anything else is needed. The bid manager can keep chatting, for example to rewrite an answer or query the knowledge base.
7. **Export.** An Export button at the top right of the workspace exports all answers as Word, Excel or both. Sources are shown during review and hidden in the exported file.

## Tech stack and constraints

Everything runs on localhost. Do not add cloud services, hosted databases or deployment config.

| Layer | Choice | Notes |
| --- | --- | --- |
| Frontend | Next.js | Dashboard and chat workspace |
| Generative UI | OpenUI (generative UI library) | Renders the approval cards inside the Next.js chat |
| Backend | FastAPI (Python) | Upload, API, workflow control |
| Pipeline orchestration | LangGraph | One branch per question; interrupt for human review |
| Chat agent and RAG | LangChain | `create_agent` with a retriever tool; Chroma integration |
| LLM | Capgemini LLM endpoints | Classification, drafting and chat |
| Embeddings | Capgemini embedding endpoint | For Chroma DB |
| Vector store | Chroma DB | Approved answer library, local persistent directory |
| Database | SQLite via SQLAlchemy | Workflow state, approvals, versions, chat history; must stay swappable for PostgreSQL |
| Checkpointing | LangGraph SQLite checkpointer | Lets a paused question resume after a restart |
| Parsing and export | PyMuPDF, python-docx, openpyxl | Suggested; the team has not confirmed these |

Constraints:

- Python project with `main.py` as the entry point, a `.venv`, and `requirements.txt`.
- Keep all LLM and embedding calls behind one small client module, so the Capgemini endpoint details live in one place.
- Sample ABC knowledge base only; no real client data.

## LangGraph workflow

The RFP pipeline is a LangGraph state graph. After parsing, the question list fans out into one branch per question, so routine questions finish while sensitive ones wait for a person. The chat assistant is separate: a LangChain agent, not a node in this graph.

| Node | Uses LLM | Does | Next |
| --- | --- | --- | --- |
| Parser | Light | Reads PDF or Word and returns a clean list of questions | One branch per question |
| Classifier | Yes | Tags the question: general, pricing, legal, security, new commitment. Returns a confidence score | Human review if sensitive or low confidence; else Retriever |
| Retriever | Embeddings only | Searches Chroma DB for the closest approved answers | Human review if no match above the threshold; else Drafter |
| Drafter | Yes | Writes the answer from retrieved content and attaches sources | Marks the question "Done by AI" |
| Human review | No | Interrupts that branch and waits for the bid manager's decision | Resumes with the approved or edited answer |
| Export | No | Builds the Word or Excel file with sources hidden | End |

**Routing rules**

- A question goes to Human review if it is tagged pricing, legal, security or new commitment.
- It goes to Human review if classifier confidence is below the threshold. Unclear defaults to a person.
- It goes to Human review, flagged "no good match", if retrieval finds nothing above the similarity threshold. The agent does not guess.
- For pricing, legal and security questions, the drafter does not write a suggested answer. Show references only.

**State per question:** question text, category, confidence, retrieved snippets with scores and sources, draft answer, status, and reviewer decision. Persist it through the SQLite checkpointer so a paused review survives a restart.

**Chat assistant:** a LangChain `create_agent` with a retriever tool over Chroma. It answers the bid manager's questions, rewrites a chosen answer on request, and explains why a question was flagged.

## Data model

SQLite holds workflow state. Chroma DB holds only the knowledge base. Uploaded and exported files sit in local folders, with their paths stored in SQLite.

| Table | Key columns |
| --- | --- |
| `rfps` | id, client\_name, file\_name, file\_path, version, status, created\_at |
| `questions` | id, rfp\_id, order\_no, text, category, classifier\_confidence, needs\_human, status |
| `answers` | id, question\_id, version, text, source\_refs, match\_score, origin (ai, option, custom), approved\_by, created\_at |
| `reviews` | id, question\_id, decision (approved, edited, rejected), chosen\_option, reviewer, created\_at |
| `chat_messages` | id, rfp\_id, role, content, created\_at |

**Question status values:** `done_by_ai`, `needs_review`, `approved`, `edited_and_approved`, `rejected`.

**Versioning.** Every edit or approval inserts a new row in `answers` with a higher version, and nothing is overwritten. A revised RFP is uploaded as a new version of the same RFP, and approved answers for unchanged questions carry over.

**Chroma collection `approved_answers`.** One document per approved answer. Metadata: client, date, category, approver, version, `superseded` flag, and `client_specific` flag.

## FastAPI endpoints

These are proposed, not fixed. Keep the shapes simple and rename freely.

| Method and path | Purpose |
| --- | --- |
| `POST /rfps` | Upload an RFP or RFI file; parse it, start the graph, return the RFP id |
| `POST /rfps/{id}/versions` | Upload a revised file as a new version |
| `GET /rfps` | Dashboard list with status and progress |
| `GET /rfps/{id}` | Questions with status, category, current answer and sources |
| `POST /questions/{id}/review` | Submit a decision: approve, edit, reject, or a custom answer; resumes the paused branch |
| `GET /sources/{ref}` | Return the source snippet and its surrounding context for the preview |
| `POST /rfps/{id}/chat` | Send a chat message; stream the agent's reply |
| `GET /rfps/{id}/export?format=docx\|xlsx\|both` | Build and download the final response |
| `POST /knowledge-base/documents` | Load sample documents into Chroma DB |

Review updates should stream or poll so the workspace shows questions turning from "Needs review" to approved without a reload.

## Frontend and OpenUI approval card

**Screens**

- **Dashboard:** one card per pending RFP or RFI with client name, version and progress. Clicking opens the workspace.
- **Workspace:** a chat window beside a question list. The list shows each question as "Done by AI" or "Needs review" with its source. An Export button sits at the top right.
- **Approval card:** rendered by OpenUI inside the chat for each question that needs a person.

**Approval card contents**

1. The question, and why it was flagged, for example "Tagged: pricing" or "No approved answer above the match threshold".
2. A short menu of suggested answers. Every option is built from a real approved answer and shows its source chip and match score, for example "Past bid: Globex 2025, section 4.2, 72% match".
3. A "Write my own" option, always last. For pricing and legal questions it is the default selection and the answer box starts empty.
4. Approve, edit and reject controls.
5. Clicking a source chip opens a side preview with the original snippet highlighted and a little context, so the manager checks it without leaving the card.

**Rules**

- Never invent an option. If retrieval returns nothing usable, show "Write my own" only.
- Save which option was picked, or that a custom answer was written, in the answer history.
- After the last question is resolved, the agent posts: "Everything is checked. Do you want anything more?"

**Optional:** show a suggested owner, such as "Usually answered by: pricing desk". Build it only if time allows.

The team has not yet confirmed the exact OpenUI integration with Next.js. Check the library's current docs before coding the card.

## Knowledge base and export rules

**Seed data.** The team writes sample ABC past bids and company documents (backup and disaster recovery, delivery methodology, security fact sheet, standard SLA, and similar) and loads them into Chroma DB with metadata.

**Learning loop.** When a bid manager approves an answer, add it to Chroma DB so the knowledge base grows with each bid.

- Add only the final approved answer. Do not add intermediate edits or rejected drafts.
- If a newer approved answer covers the same question, mark the old one `superseded` so it is no longer suggested.
- Tag pricing and client-specific answers `client_specific`. Never suggest them as an answer to another client's question; show them as references at most.

**Export.**

- Formats: Word, Excel, or both, chosen at export time.
- The export contains each question and its final approved answer, in the order of the original RFP.
- Sources are hidden in the export. The client must not see internal documents or other clients' names.
- Export is available once every question needing a person is resolved.
- The assistant never sends the file to the client. The bid manager does.

## Build order, acceptance criteria and open questions

**Build order.** Finish each step end to end before starting the next.

1. Project skeleton: FastAPI `main.py`, `.venv`, `requirements.txt`, SQLite tables, one LLM and embedding client module.
2. Knowledge base: sample documents loaded into Chroma DB; a retrieval test that returns sensible matches.
3. Parser: PDF and Word to a clean question list.
4. LangGraph pipeline: classifier, retriever, drafter and the routing rules, without the UI.
5. Human review: the interrupt and the review endpoint.
6. Next.js dashboard and chat workspace, with the OpenUI approval card.
7. Export to Word and Excel with sources hidden.
8. Good-to-haves: chat assistant, no-match flag, answer versions, learning loop.

**Acceptance criteria**

- Uploading a sample RFP with at least 10 questions produces a question list with categories.
- Routine questions get a drafted answer with a source; no pricing, legal or security question gets an AI-written final answer.
- A question with no good match is flagged, not answered.
- A paused question resumes with the bid manager's decision, including after a server restart.
- The exported file contains the approved answers and no source references.
- The project starts from a clean checkout with `pip install -r requirements.txt` and `main.py`.

**Open questions**

- Capgemini endpoint details: base URL, authentication, model names and embedding dimensions.
- Exact OpenUI and Next.js integration approach.
- Does sir want an internal compliance matrix with sources, in addition to the client export?
- "Upload a version" was read as versioning of RFPs and answers. Confirm that is what was meant.
- Batch name and file naming convention for submission.
