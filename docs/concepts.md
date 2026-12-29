# TenderNest concepts: the team's study guide

This guide explains every idea TenderNest uses, in plain English. Each section has the same three parts: what it is, where we use it (click the links), and a short piece of our real code.

Start with [the README](../README.md) to run the project and [spec.md](../spec.md) for the full design.

---

## 1. Calling an AI model (LLM) with ChatOpenAI

**What it is.** An LLM (large language model) is a program you send text to and get text back from. `ChatOpenAI` is LangChain's way of talking to any AI service that speaks the "OpenAI format". Capgemini's service speaks that format too, so the same code works everywhere and only the `.env` file changes (key, URL, model name). Think of it as a universal plug: one plug shape, many power sockets.

**The Gemini exception.** On the Mac we use Google Gemini. Its OpenAI-style door drops a hidden value called a "thought signature" that Gemini needs when the chat assistant uses tools. Without it the chat breaks. So when the URL points at Google, we use LangChain's own Gemini client instead. Everything else in the project does not notice.

**Where we use it.** [`get_chat_model`](../app/services/ai_client.py) is the only place that creates models. Everyone else calls it, for example [`draft_answer`](../app/services/drafting_service.py).

```python
return ChatOpenAI(
    model=model_name,
    base_url=settings.base_url,
    api_key=settings.ai_key,
    temperature=0,  # same question should give the same answer
    max_retries=3,
    timeout=60,
    callbacks=[UsageLogger(model_name)],
)
```

`temperature=0` means "be as predictable as possible". A Gemini reply is a list of blocks, not plain text, which is why we read replies through [`read_reply_text`](../app/services/drafting_service.py).

---

## 2. Prompts in one file

**What it is.** A prompt is the instruction text you send with the question ("You are a classifier. Rules: ..."). Good prompts are most of the work in an AI app, so we keep them where they are easy to find and change.

**Where we use it.** [`app/prompts.py`](../app/prompts.py) holds every prompt as a plain text constant. The parser, classifier, drafter and chat all import from it.

```python
DRAFTING_PROMPT = """You write answers for ABC Technologies in a bid (RFP) response.
You get a question from a client and some approved content from earlier bids and company documents.

Rules:
- Use ONLY the approved content. Do not add facts, numbers or promises that are not in it.
...
- If the approved content does not answer the question, reply with exactly: INSUFFICIENT"""
```

---

## 3. Structured output (with_structured_output + Pydantic)

**What it is.** Normally a model answers in free text, which is hard for a program to read. Structured output forces the answer into a fixed shape, like a form with boxes. You describe the form with a Pydantic class (a Python class that lists fields and their types) and LangChain makes the model fill it in.

**Where we use it.** The classifier asks for a list of results in the shape of [`ClassificationList`](../app/schemas/classification.py). See [`classify_batch_with_llm`](../app/services/classifier_service.py). The parser does the same in [`extract_questions_from_chunk`](../app/services/parser_service.py).

```python
model = get_chat_model().with_structured_output(ClassificationList, method="function_calling")
...
result = model.invoke([SystemMessage(content=CLASSIFICATION_PROMPT), HumanMessage(content=user_text)])
if result is None:  # some providers return nothing when function calling fails
    return []
return result.results
```

Two rules we learned: always use `method="function_calling"` (it works on the Capgemini endpoint), and avoid `Optional` fields in the shape (Gemini rejects them).

---

## 4. Embeddings

**What it is.** An embedding turns a piece of text into a long list of numbers that captures its *meaning*. Texts with similar meaning get similar numbers. Imagine a giant map where every sentence is a pin: "How often do you back up data?" lands right next to "What is your backup schedule?", far from "Describe your office canteen".

**Where we use it.** [`get_embeddings`](../app/services/ai_client.py) creates the embedding model. [`search_many`](../app/services/retrieval_service.py) embeds all questions of an RFP in one call (cheaper than one call each).

```python
return OpenAIEmbeddings(
    model=settings.embedding_model,
    base_url=settings.embedding_base_url,
    api_key=settings.embedding_key,
    # Non-OpenAI providers reject the token arrays the SDK sends by default.
    check_embedding_ctx_length=False,
    ...
```

Different embedding models make different maps, so the knowledge base must be rebuilt on each machine.

---

## 5. Vector store (Chroma)

**What it is.** A vector store is a database made for those number lists. You add texts with extra labels (metadata); later you give it a question's numbers and it returns the closest texts. "Closeness" is measured with *cosine distance*: 0 means identical, bigger means less similar. We show users the *similarity* score instead: `1 - distance`, so 1.0 is a perfect match.

**Where we use it.**
- Add: [`import_kb_document`](../app/services/kb_import_service.py) (uploaded documents) and [`add_approved_answer`](../app/services/knowledge_base_service.py) (the learning loop).
- Search with a metadata filter: [`search_many`](../app/services/retrieval_service.py). The filter `superseded: False` hides answers that a newer one replaced.
- Score: [`distance_to_similarity`](../app/services/retrieval_service.py).

```python
found = vector_store.similarity_search_by_vector_with_relevance_scores(
    vector, k=top_k, filter={"superseded": False}
)
```

```python
def distance_to_similarity(distance: float) -> float:
    """Chroma gives a cosine DISTANCE (0 = identical). Users see similarity (1 = identical)."""
    return round(max(0.0, 1.0 - distance), 2)
```

We embed only the *question* of each past answer, not the answer, because matching question to question gives much better scores.

**How a document becomes library entries.** The bid manager uploads a PDF or Word file on the Knowledge Base page. [`import_kb_document`](../app/services/kb_import_service.py) reads it the same way the RFP parser does, cuts the text into chunks and asks the fast model (structured output again) to list the entries in each chunk: a question and the approved answer for a past bid, a heading and its text for a company document. The answer is copied word for word. A few plain rules then clean the list (no empty answers, no repeated questions, prices always client-specific), and the entries go into Chroma with the labels above. Deleting the document removes its entries again.

---

## 6. RAG (retrieval-augmented generation)

**What it is.** RAG means: first **retrieve** the relevant facts from your own library, then **generate** an answer using only those facts. It is like an open-book exam: the model may only copy from the book we hand it, not from memory. This is how we stop the AI from inventing answers.

**Where we use it.** Retrieve in [`retrieve_step`](../app/services/pipeline_service.py); generate in [`draft_answer`](../app/services/drafting_service.py). The prompt says "use ONLY the approved content", and if the content is not enough the model must reply `INSUFFICIENT`, which sends the question to a person.

```python
source_blocks = []
for number, match in enumerate(usable_matches[:MAX_SOURCES], start=1):
    source_blocks.append(f"Source {number}:\n{match['answer_text']}")
user_text = (
    f"Client: {client_name}\n\n"
    f"Question: {question_text}\n\n"
    "Approved content:\n" + "\n\n".join(source_blocks)
)
```

```python
if draft_text == "" or draft_text.upper().startswith(INSUFFICIENT_MARKER):
    return INSUFFICIENT_MARKER
```

---

## 7. The routing rules (golden rules in code)

**What it is.** Before any AI writes anything, plain Python decides what happens to a question. No AI is involved in the decision, so it is predictable and fully unit-tested. The first rule that fits wins.

**Where we use it.** [`decide_route`](../app/services/routing_service.py), called from the graph's [`decide_route_node`](../app/graphs/question_graph.py). Tests are in [`tests/test_routing.py`](../tests/test_routing.py).

```python
# Rule 1: sensitive topics always go to a person.
if category in SENSITIVE_CATEGORIES:
    return ROUTE_REVIEW, f"Tagged: {category}"

# Rule 2: we are not sure what kind of question this is.
if confidence < confidence_threshold:
    return ROUTE_REVIEW, "Unsure how to classify this question"
```

The rest: no good match means review; a near-identical match means reuse as is; anything else means draft one answer. Pricing, legal and security questions never reach the drafter at all.

---

## 8. LangGraph StateGraph: state, nodes, conditional edges

**What it is.** LangGraph lets you draw your process as a flowchart in code. The **state** is a shared notebook that every step can read and write. A **node** is one step (a Python function). An **edge** is an arrow to the next step. A **conditional edge** is a fork: a small function looks at the state and picks which arrow to follow.

**Where we use it.** [`build_question_graph`](../app/graphs/question_graph.py) builds one graph per question; [`QuestionState`](../app/graphs/question_graph.py) is the notebook. The pipeline that runs the graphs is [`draft_step`](../app/services/pipeline_service.py).

```python
graph = StateGraph(QuestionState)
graph.add_node("decide_route", decide_route_node)
graph.add_node("reuse_answer", reuse_answer_node)
graph.add_node("draft_answer", draft_answer_node)
...
graph.add_edge(START, "decide_route")
graph.add_conditional_edges("decide_route", route_after_decide, ["reuse_answer", "draft_answer", "mark_for_review"])
```

```python
def route_after_decide(state: QuestionState) -> str:
    if state["route"] == routing_service.ROUTE_REUSE:
        return "reuse_answer"
    if state["route"] == routing_service.ROUTE_DRAFT:
        return "draft_answer"
    return "mark_for_review"
```

---

## 9. interrupt and Command(resume=...): a human in the loop

**What it is.** `interrupt(...)` freezes the graph at that exact line and hands a message to the outside world. Later, `Command(resume=...)` unfreezes it and the value you pass becomes the return value of `interrupt`. It is a bookmark in a book: you stop reading, someone else does their part, then you continue from the same page.

**Where we use it.** Pause in [`human_review_node`](../app/graphs/question_graph.py); resume in [`submit_review`](../app/services/review_flow_service.py), which the endpoint `POST /questions/{id}/review` in [`questions.py`](../app/routers/questions.py) calls.

```python
def human_review_node(state: QuestionState) -> dict:
    # Nothing else may happen here: the graph freezes at interrupt() until someone resumes it.
    decision = interrupt({"question_id": state["question_id"], "reason": state["review_reason"]})
    return {"decision": decision}
```

```python
graph = question_graph.get_question_graph()
graph.invoke(Command(resume=decision), question_graph.question_thread_config(question_id))
```

Gotcha: when resumed, LangGraph re-runs the paused node from its first line. That is why all database writes happen earlier, in [`mark_for_review_node`](../app/graphs/question_graph.py), and `human_review_node` does nothing but pause.

---

## 10. Checkpointer (SqliteSaver): why a pause survives a restart

**What it is.** A checkpointer saves the graph's state to disk after every step. While a question waits for a person, its frozen state sits in a SQLite file, not in the computer's memory. Stop the server, start it tomorrow, and the review still resumes. It is the "save game" of the graph.

**Where we use it.** [`get_checkpointer`](../app/graphs/checkpointer.py) creates a `SqliteSaver` on `data/checkpoints.db`; the graph is compiled with it in `build_question_graph`. A test in [`tests/test_question_graph.py`](../tests/test_question_graph.py) proves the restart case.

```python
connection = sqlite3.connect(str(db_path), check_same_thread=False, timeout=30)
connection.execute("PRAGMA journal_mode=WAL")
return SqliteSaver(connection)
```

---

## 11. Thread ids: one graph run per question

**What it is.** A thread id is the name of one saved conversation of the graph. Use the same id and LangGraph continues that run; use a new id and you start fresh. We give every question its own id, so question 7 waiting for a person never blocks question 8.

**Where we use it.** [`question_thread_config`](../app/graphs/question_graph.py).

```python
def question_thread_config(question_id: int) -> dict:
    return {"configurable": {"thread_id": f"question-{question_id}"}}
```

---

## 12. create_agent and tools: the chat assistant

**What it is.** A *tool* is a normal Python function the model is allowed to call (with a description it reads). An *agent* is a loop: the model reads the user's message, decides whether to call a tool, reads the result, and repeats until it can answer. `create_agent` builds that loop for you.

**Where we use it.** [`build_chat_tools`](../app/services/chat_service.py) defines `search_knowledge_base`, `get_question`, `explain_flag` and `apply_rewrite`; [`build_chat_agent`](../app/services/chat_service.py) creates the agent. The tools are defined inside a function so each one already knows the RFP id; the model cannot pick another RFP.

```python
@tool
def search_knowledge_base(query: str) -> str:
    """Search the approved answer library for content about a topic."""
```

```python
def build_chat_agent(rfp_id: int):
    return create_agent(model=get_chat_model(), tools=build_chat_tools(rfp_id), system_prompt=CHAT_SYSTEM_PROMPT)
```

`apply_rewrite` refuses pricing, legal, security and commitment questions, so even the chat cannot break the golden rules.

---

## 13. Streaming (Server-Sent Events)

**What it is.** Instead of waiting for the whole reply, the server sends it in small pieces as the model writes, like a live subtitle. Server-Sent Events (SSE) is a simple way to do that over normal HTTP: the server keeps the connection open and writes lines starting with `data:`.

**Where we use it.** [`stream_chat_reply`](../app/services/chat_service.py) yields events: `token` for each piece of text, and `status` (for example "Searching the answer library…") when the agent starts a tool. The endpoint in [`chat.py`](../app/routers/chat.py) sends each one as an SSE line; [`sendChatMessage`](../frontend/src/lib/api.ts) reads them in the browser, which shows the status lines in the "thinking" indicator.

```python
def make_event(event: dict) -> str:
    """One Server-Sent Event: a "data:" line followed by a blank line."""
    return f"data: {json.dumps(event)}\n\n"
```

```python
return StreamingResponse(generate_events(), media_type="text/event-stream")
```

---

## 14. The LLM cache and token tracking

**What it is.** The *cache* remembers the answer to every prompt. Ask the identical prompt again and you get the saved answer instantly, for free. That matters with a $4 budget. *Token tracking* counts how much text went in and out of each call (tokens are roughly word pieces); providers charge per token, so counting tokens lets us estimate the bill.

**Where we use it.** [`setup_llm_cache`](../app/services/ai_client.py) turns the cache on at startup. [`UsageLogger`](../app/services/ai_client.py) is a LangChain *callback*: a function LangChain calls after every model call. It writes a row to the [`ai_usage`](../app/models/ai_usage.py) table. Cached answers are skipped so they are not counted as spend. [`get_usage_summary`](../app/services/usage_service.py) adds it up and the price table in [`config.py`](../app/config.py) turns tokens into dollars (an estimate). The result is served by `GET /usage` ([`usage.py`](../app/routers/usage.py)).

```python
LLM_CACHE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
set_llm_cache(SQLiteCache(database_path=str(LLM_CACHE_DB_PATH)))
```

```python
def on_llm_end(self, response: LLMResult, **kwargs) -> None:
    try:
        ...
        db.add(AiUsage(model=self.model_name, input_tokens=input_tokens, output_tokens=output_tokens))
        db.commit()
    except Exception:
        # Tracking must never break an AI call.
        logger.exception("Could not save AI usage")
```

---

## 15. FastAPI: routers, services, schemas

**What it is.** FastAPI turns Python functions into web endpoints. We split the code in three layers so each file has one job:
- **Router** (`app/routers/`): receives the HTTP request and returns the reply. No business logic.
- **Service** (`app/services/`): the real logic.
- **Schema** (`app/schemas/`): Pydantic classes that describe what goes in and out, so bad data is rejected automatically.

**Where we use it.** The smallest full example is the usage feature: [router](../app/routers/usage.py), [service](../app/services/usage_service.py), [schema](../app/schemas/usage.py). Errors are plain `HTTPException`s, e.g. in [`sources.py`](../app/routers/sources.py).

```python
@router.get("", response_model=UsageSummary)
def get_usage(db: Session = Depends(get_db)) -> dict:
    return get_usage_summary(db)
```

`Depends(get_db)` hands the function a database session and closes it afterwards ([`get_db`](../app/database.py)).

---

## 16. SQLAlchemy models

**What it is.** SQLAlchemy lets you describe a database table as a Python class. One class = one table, one attribute = one column, one object = one row. You work with objects; SQLAlchemy writes the SQL.

**Where we use it.** One file per table in [`app/models/`](../app/models/), for example [`rfp.py`](../app/models/rfp.py). Sessions come from [`database.py`](../app/database.py); every background thread opens and closes its own session.

```python
class Rfp(Base):
    __tablename__ = "rfps"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_name: Mapped[str] = mapped_column()
    client_industry: Mapped[str] = mapped_column()
    status: Mapped[str] = mapped_column(default=RFP_STATUS_UPLOADED)
```

---

## 17. OpenUI Renderer: the approval card

**What it is.** OpenUI lets you describe a piece of screen as text (a short spec) and a *library* of allowed components draws it. Our frontend builds that text from the question data (no AI involved) and the `Renderer` draws the card. When a button is pressed, OpenUI calls our `onAction` with the chosen option and typed text.

**Where we use it.**
- The allowed components and actions: [`openui-library.tsx`](../frontend/src/components/approval/openui-library.tsx).
- Question data to spec text: [`buildApprovalCardSpec`](../frontend/src/lib/approval-card-spec.ts).
- Drawing it and sending the decision to the API: [`ApprovalCardView.tsx`](../frontend/src/components/approval/ApprovalCardView.tsx).

```tsx
export const approvalLibrary = createLibrary({
  root: "ApprovalCard",
  components: [approvalCard],
  actions: [submitReviewDecision],
});
```

```tsx
<Renderer library={approvalLibrary} response={spec} isStreaming={false} onAction={handleAction} />
```

Every value goes through `JSON.stringify` when the spec is built, so quotes or line breaks in an answer can never break the card.

---

## Read the code in this order

1. [`app/services/ai_client.py`](../app/services/ai_client.py): how models are created.
2. [`app/prompts.py`](../app/prompts.py): what we tell the AI.
3. [`app/services/classifier_service.py`](../app/services/classifier_service.py): structured output in action.
4. [`app/services/retrieval_service.py`](../app/services/retrieval_service.py): embeddings and Chroma search.
5. [`app/services/routing_service.py`](../app/services/routing_service.py): the golden rules as plain code.
6. [`app/services/drafting_service.py`](../app/services/drafting_service.py): RAG and the INSUFFICIENT rule.
7. [`app/graphs/question_graph.py`](../app/graphs/question_graph.py): the LangGraph, interrupt and thread ids.
8. [`app/services/pipeline_service.py`](../app/services/pipeline_service.py): how one RFP flows through all steps.
9. [`app/services/chat_service.py`](../app/services/chat_service.py): agent, tools and streaming.
10. [`frontend/src/components/approval/ApprovalCardView.tsx`](../frontend/src/components/approval/ApprovalCardView.tsx): the screen where a person decides.

---

## Questions your sir may ask

**1. Why not one big graph for the whole RFP?**
Classifying and embedding are cheaper done for all questions at once, and a plain Python function ([`run_rfp_pipeline`](../app/services/pipeline_service.py)) is easier to read. But waiting for a person has to happen per question, so question 7 never blocks question 8. That is the one place LangGraph earns its keep, so each question gets its own small graph.

**2. How do you stop the AI from inventing answers?**
Four layers. Pricing, legal and security questions never reach the drafter. The drafter may only use approved content and must reply `INSUFFICIENT` if it cannot answer. No match above the threshold means a person decides. And a draft that mentions another client's name is thrown away.

**3. What happens if the server restarts during review?**
Nothing is lost. The paused graph is saved in `data/checkpoints.db` by the checkpointer, and the question's status is in `data/app.db`. After restart, the review button resumes the same graph. (RFPs that were still being *processed* at the restart are marked "failed" so they can be uploaded again.)

**4. How do you avoid leaking another client's data?**
Client-specific answers (like ICICI's price) from another client are marked "reference only": they can be shown to the bid manager but are never used to draft and never selectable. [`find_other_client_names`](../app/services/client_names.py) checks every draft and every export for other clients' names.

**5. Why embed only the question, not the answer?**
We compare a new question with old questions. Matching question to question scores far higher and more reliably than matching a question to a long answer.

**6. Why do you need a human at all?**
Some answers are promises, prices or legal terms. A wrong sentence there can cost real money, so the rule is that a person writes or picks the answer; the AI only shows references.

**7. How do you control the cost?**
Cheap keyword rules classify the obvious questions without an AI call. Questions are batched (20 per classification call, one embedding call per RFP). Near-identical answers are copied with no AI call. The LLM cache makes repeat prompts free, and the usage tracker ([`UsageLogger`](../app/services/ai_client.py), `GET /usage`) shows the estimated spend.

**8. How do you know the tests are reliable without an AI key?**
Tests use fake models and fake embeddings, so they run offline and always give the same result. They check our logic (routing, review rules, export, restart-resume). Whether the real AI behaves is checked separately by running the sample RFPs with real keys.
