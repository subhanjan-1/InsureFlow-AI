---
title: ClaimDesk AI Project Guide
subtitle: A plain-language guide to the current application
date: 18 December 2026
---

## Purpose and quick summary

ClaimDesk AI is a local learning application for motor-insurance claim support. It brings document search, claim tools, a multi-agent assessment graph, and human review into one small Python project. Its main promise is assistance: it gathers source material and prepares preliminary findings, but it does not settle a claim.

The project has two user-facing work areas:

- **Chat Bot:** ask questions about policy and procedure documents, or ask a claim assistant to use deterministic claim tools.
- **Claim Officer and Claim Reviewer:** prepare a report from a sample claim, submit the report for review, and record a reviewer outcome.

The data pack contains 19 catalogued PDFs: six policies, five SOPs, and eight historical claim summaries. It also contains 10 synthetic claim records and supporting policy, coverage, rate-card, and evaluation data. The records are training examples, not real insurance records.

## Problem and solution

### Problem

Claim officers need to locate policy wording and operating procedures, check structured claim and policy facts, identify evidence gaps, and estimate repair costs. These tasks are split across documents and data files. Manual searching can make an early assessment slow and inconsistent.

### Project solution

ClaimDesk AI combines retrieval with ordinary Python business rules. Document questions use retrieved passages and citations. Claim assessment loads a sample claim, checks coverage with deterministic code, gathers policy and SOP passages, calculates an indicative estimate, and asks two specialists to explain the relevant evidence. LangGraph assembles a report and pauses for a human reviewer. Human approval, rejection, or a request for more evidence is stored as an audit event.

### Decision boundary

Gemini may interpret retrieved text, route analysis, and explain a response. Python tools remain the source for claim lookup, coverage rules, and repair estimates. The final claim decision belongs to a human reviewer; the application does not pay, settle, or autonomously decide claims.

## Actors and features

| Actor | Main tasks in the current application |
| --- | --- |
| Claims officer | Ask document questions, use claim tools, look up a claim, generate a preliminary report, submit a saved report for review, and track workflow progress. |
| Claims reviewer | Open the review queue, inspect a report and any available evidence files, then approve, reject, or request more evidence with remarks. |
| Maintainer / learner | Ingest the PDF collection, configure Gemini and retrieval, run the local API and Streamlit app, and run the tool evaluation. |

Current features:

- PDF page loading with document, source-type, and page metadata.
- Configurable overlapping text chunks, Gemini embeddings, and persistent Chroma storage.
- BM25, dense, and reciprocal-rank-fused hybrid retrieval, with optional metadata filters.
- A RAG answer flow that requests structured output and checks cited chunk IDs against retrieved chunks.
- A claim assistant that can call claim lookup, deterministic coverage lookup, and repair-estimate tools.
- A LangGraph claim assessment with a Gemini-assisted supervisor, policy specialist, and evidence specialist.
- A structured preliminary assessment, SQLite checkpointing, workflow events, generated-report queue, and human-review decisions.
- FastAPI endpoints, a Streamlit interface, a small interactive launcher, and a tool-selection evaluation script.

## Technology stack

| Area | Project technology | Role |
| --- | --- | --- |
| Language | Python 3.10 or newer | Application code and scripts. |
| API | FastAPI and Uvicorn | Local HTTP endpoints and the OpenAPI page. |
| User interface | Streamlit | Chat Bot, Claim Officer, and Claim Reviewer screens. |
| Workflow | LangGraph | Claim assessment nodes, routing, checkpointing, and human-review interrupt. |
| LLM and embeddings | Gemini through LangChain integrations | Structured supervisor/specialist output, RAG answers, tool selection, and document embeddings. |
| Retrieval | BM25, dense vector search, reciprocal-rank fusion | Keyword, semantic, or combined retrieval. |
| Vector storage | Chroma | Persistent embedding index in `storage/basic_rag/`. |
| Review persistence | SQLite | Review runs, event audit records, applications, and graph checkpoints in `storage/reviews.sqlite`. |
| Input validation | Pydantic | Request and tool argument validation. |
| PDF ingestion | pypdf and LangChain text splitters | Read PDF pages and create retrievable chunks. |
| HTTP client | requests and httpx | Streamlit-to-API requests and provider transport support. |

Redis, authentication middleware, an external message queue, and a production deployment stack are not present in this implementation.

## System architecture

![ClaimDesk AI system architecture blueprint](diagrams/system_architecture.png){width=6.2in}

The Streamlit UI calls FastAPI over HTTP. API routes delegate to services, workflow nodes, retrieval code, or deterministic tools. Gemini is used for language-model tasks and embeddings. Source PDFs and synthetic JSON records remain local. Chroma stores the retrieval index; SQLite stores report, review, and workflow history.

### Main code boundaries

- **Frontend:** `src/claimdesk_ai/frontend/app.py` contains the Streamlit screens and calls the API.
- **API:** `src/claimdesk_ai/api/main.py` creates FastAPI and includes the knowledge, claims, and reviews routes.
- **Services:** `rag_service.py`, `claim_assistant.py`, `evaluation.py`, and `review_service.py` coordinate larger operations.
- **Workflow:** `workflows/claim_graph.py` declares the graph; `nodes.py` implements each step; `state.py` defines graph state.
- **Agents:** `agents/supervisor.py`, `policy_specialist.py`, and `evidence_specialist.py` implement the supervisor and two specialists.
- **Tools:** `tools/claims.py`, `policy.py`, `estimates.py`, and `knowledge.py` expose local data and deterministic operations to the application.
- **Ingestion and retrieval:** `ingestion/` prepares PDFs and `retrieval/` ranks document chunks.

## Folder structure

```text
ClaimDesk AI/
├── data/
│   ├── raw/                 # Policy, SOP, and historical-claim PDFs
│   ├── metadata/            # Document catalog and dataset manifest
│   ├── synthetic_db/        # Claims, policies, coverage rules, and repair rates
│   ├── evaluation/          # Golden questions and tool test cases
│   └── agent_scenarios/     # Claim workflow scenarios (data fixtures)
├── docs/                    # Project guide and diagrams
├── notebooks/               # Incremental RAG, claims, and evaluation examples
├── scripts/                 # Launcher, ingestion, tool evaluation, diagram generator
├── src/claimdesk_ai/
│   ├── agents/              # Supervisor and policy/evidence specialists
│   ├── api/routes/          # Knowledge, claim, and review HTTP endpoints
│   ├── config/              # Environment and model settings
│   ├── frontend/            # Streamlit application
│   ├── ingestion/           # PDF loading, chunking, and Chroma indexing
│   ├── observability/       # Tool-call tracing
│   ├── retrieval/           # BM25, dense, hybrid, and metadata filters
│   ├── schemas/             # Validated tool input models
│   ├── services/            # RAG, claim assistant, evaluation, and review services
│   ├── tools/               # Deterministic claim, policy, estimate, and search tools
│   └── workflows/           # LangGraph state, nodes, and graph construction
└── storage/                 # Generated Chroma index, SQLite state, and evidence files
```

## How each agent works

The claim workflow uses a graph supervisor, two parallel specialist analyses, a deterministic coordinator, and a human-review node. These are application roles implemented in code; they are not separate deployed services.

### Supervisor

`agents/supervisor.py` asks Gemini for a structured specialist-routing response. If the model is unavailable, it falls back to selecting both specialists. The graph independently enforces the same safety floor: it filters routes to known specialists and always runs both the policy and evidence specialists. Therefore model output cannot skip either required analysis.

### Policy specialist

`agents/policy_specialist.py` receives the claim facts, deterministic coverage result, and retrieved policy chunks. Gemini returns a structured summary, findings, and chunk IDs. The code retains only citations that match supplied policy chunk IDs. Missing excerpts, a provider error, or invalid citations yield a `needs_review` result rather than a decision.

### Evidence specialist

`agents/evidence_specialist.py` receives the claim, the recorded evidence-present/evidence-missing lists, and retrieved SOP chunks. The prompt says those evidence facts are authoritative and the specialist must not change them. Citation IDs are checked against the supplied SOP chunks. Failures fall back to a manual-review message.

### Coordinator

The coordinator is the deterministic `coordinator()` node in `workflows/nodes.py`, not a fourth LLM agent. It groups both specialist findings with the estimate and marks human review as required. `prepare_assessment()` then sets the preliminary recommendation using policy-active status, coverage result, and the claim's missing-evidence list.

### Human reviewer

The `human_review()` node pauses with a LangGraph interrupt. After the officer submits the saved report, the reviewer can approve, reject, or request more information. The API validates the request, resumes the checkpoint, and records the outcome and remarks. “Approve” means progression to another internal step; it is not settlement.

## Overall agent workflow

![Claim agent workflow showing deterministic steps, Gemini agents, officer handoff, and human review](diagrams/agent_workflow.png){width=5.3in}

Current claim workflow, in order:

1. Load the claim by ID from an existing application or the synthetic claims file.
2. Calculate coverage using policy schedule data and deterministic Python rules.
3. Retrieve policy clauses and SOP passages for evidence/inspection.
4. Calculate an indicative estimate from the local rate card.
5. Ask the supervisor to route analysis; the graph always launches both specialists.
6. Run policy and evidence specialist analyses in parallel.
7. Combine findings and prepare the preliminary report.
8. Save the report; the Claim Officer selects it and submits it for review.
9. Resume the checkpoint to the human-review interrupt.
10. Record the reviewer's decision, reason, and updated status in SQLite.

The generated-report stage and the reviewer queue are separate: generating a report does not submit it automatically.

## User flow

![ClaimDesk AI shared RAG and role-specific claim workflow](diagrams/user_flow.png){width=6.2in}

### Document question flow

The user asks in the Streamlit Chat Bot. FastAPI applies filters, retrieves chunks using BM25/dense/hybrid mode, and the RAG service asks Gemini for a grounded answer with citations or abstention. Follow-up questions may be rewritten using recent conversation context before retrieval.

### Claim assistant flow

The Claim Agent sends the conversation to Gemini with three Python tools: claim lookup, coverage lookup, and repair estimate. Tool execution and validation happen in Python; the assistant can explain the returned facts but should not replace the deterministic results.

![Claim Agent tool-calling workflow with deterministic Python tools](diagrams/claim_agent_tool_flow.png){width=6.2in}

### Officer and reviewer flow

Both the claims officer and claims reviewer can use the shared Chat Bot for RAG questions, cited source passages, and findings from the project corpus. The ClaimDesk AI claim workflow then presents role-specific workspaces: officers look up claims, prepare preliminary reports, submit them for review, and track progress; reviewers inspect submitted reports and evidence, record a decision with remarks, and track the audit history. The roles share the `/reviews/cases` backend for workflow status and completed graph nodes. The diagram shows these shared and role-specific paths; local navigation is a demo, not an authentication boundary.

## Data flow

### PDF ingestion to search

![ClaimDesk AI RAG pipeline workflow](diagrams/rag_pipeline_workflow.png)

1. `ingestion/loaders.py` reads `data/metadata/document_metadata.json` and loads the referenced PDFs from `data/raw/`.
2. PDF page text and page/document metadata are retained.
3. `ingestion/chunking.py` creates overlapping chunks using configured size and overlap.
4. `ingestion/indexer.py` embeds the chunks with Gemini and syncs them into persistent Chroma.
5. Retrieval filters and ranks the stored chunks. If mode is BM25 and no vector index is supplied, `retrieval/local_pages.py` loads local PDF chunks for keyword ranking instead.

![ClaimDesk AI PDF ingestion workflow](diagrams/ingestion_workflow.png){width=6.2in}

### Claim report and review

The API creates a review run and idempotency key. The review service streams LangGraph updates, stores each step as a timestamped SQLite event, and stores the graph checkpoint. The report is exposed in Generated Reports. On officer submission, the same graph thread resumes into the review interrupt. On a review decision, it resumes again, records completion, and updates the application's claim status when one exists.

### Evaluation flow

The evaluation runner has separate RAG golden-question, tool-selection, and agent-scenario paths. RAG answer quality is evaluated with RAGAS against retrieved context; retrieval metrics are evaluated separately. Tool evaluation measures whether Gemini chooses and correctly calls the expected deterministic tool.

![Portrait RAG and tool evaluation flow](diagrams/evaluation_flow.png){width=5.3in}

## Setup and run

Run these commands from the project root, the directory containing `requirements.txt`.

### Windows PowerShell

**Step 1 - Create the environment and install dependencies**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**Step 2 - Configure Gemini**

Put a Gemini API key in `.env` for Gemini chat and embedding features. Do not add the key to source control.

**Step 3 - Build or refresh the index when dense/hybrid retrieval is needed**

```powershell
python scripts/ingest_all.py
```

**Step 4 - Start the API in one terminal**

```powershell
python -m uvicorn claimdesk_ai.api.main:app --app-dir src --reload
```

**Step 5 - Start the Streamlit interface in another terminal**

```powershell
python -m streamlit run src/claimdesk_ai/frontend/app.py
```

Open `http://localhost:8501`. API documentation is at `http://127.0.0.1:8000/docs`.

Alternatively, `python scripts/main.py` opens a small menu for ingestion, tool evaluation, API startup, and Streamlit startup.

BM25 search can read and chunk local PDFs without a vector index, but interactive answer generation still requires a Gemini key. Dense and hybrid search require an indexed Chroma store and Gemini embeddings.

### Main API routes

| Route | Purpose |
| --- | --- |
| `POST /knowledge/query` or `POST /conversation` | Search retrieved passages and generate an answer. |
| `POST /claims/assistant` | Run the tool-calling claim assistant. |
| `GET /claims/{claim_id}` | Look up claim details. |
| `POST /claims/{claim_id}/preliminary-assessment` | Generate and save a preliminary report. |
| `GET /reviews/generated-reports` | List generated reports. |
| `POST /reviews/{review_id}/submit` | Send a saved report to the reviewer queue. |
| `GET /reviews/pending`, `GET /reviews/cases` | List pending reviews or workflow records. |
| `POST /reviews/{review_id}/decision` | Record approve, reject, or request-more-information with remarks. |

## Configuration, storage, and data

| Setting | Current default / purpose |
| --- | --- |
| `GEMINI_API_KEY` | Required for Gemini calls; read from environment or `.env`. |
| `GEMINI_CHAT_MODEL` / `GEMINI_MODEL` | Chat model override and compatibility fallback. |
| `GEMINI_EMBEDDING_MODEL` | Embedding model. |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | PDF chunk parameters. |
| `TOP_K`, `RETRIEVAL_CANDIDATES`, `RRF_K` | Retrieval depth and hybrid fusion. |
| `SEARCH_MODE` | `dense`, `bm25`, or `hybrid`; default is `hybrid`. |

Persistent Chroma data is under `storage/basic_rag/`. `storage/reviews.sqlite` contains application/review records, events, and graph checkpoints. Uploaded evidence files are stored under `storage/claim_evidence/`. Storage is generated at runtime; it is not the source dataset.

## Limitations and assumptions

### Current code limitations

- The API and local reviewer endpoints have no authentication or role-based access control. The interface separates officer and reviewer screens but does not establish security boundaries.
- All sample data is synthetic; this is a learning/demo project, not an operational insurer system.
- Scanned PDFs are not OCR-processed. Extraction quality depends on PDF text availability.
- BM25 reads and chunks local PDFs when no vector index is provided, which can be slower than querying a built index.
- Dense and hybrid retrieval need a configured Gemini key and an indexed Chroma store.
- The “request more evidence” outcome records `needs_information`; the current code does not implement an automatic evidence-upload-to-reassessment loop.
- Specialist citations are validated against returned chunk IDs. The implementation does not validate exact quotations, page-level claims, or legal interpretation.
- Conversation follow-up history is held in API process memory, limited to six turns, and is lost when the API process restarts. Follow-up questions are rewritten before retrieval.
- Retry behavior is configured on Gemini clients / embedding requests; this does not make deterministic business errors retryable.
- Workflow scenario JSON exists in `data/agent_scenarios/`, but the simple main launcher exposes only tool evaluation; no agent-scenario CLI command is present in the current project.

### Assumptions to confirm

- The sample `coverage_rules.json` is treated as a training ruleset, not as real insurer policy.
- “Approve” means permission to continue within an internal process, because the code labels the resulting state `approved_for_progression`; it does not mean payment approval.
- The user-facing Streamlit role names are workflow labels, not authenticated user roles.

## Future scope

These are proposals, not current features:

1. Add an integration check for contextual query rewriting and grounded answers.
2. Add real authentication, authorization, and reviewer identity enforcement before exposing the API beyond a trusted local demo.
3. Add a case lifecycle for “Need more evidence”: request items, attach evidence, resume or regenerate assessment, and retain prior decisions.
4. Add a test suite for graph routing, reviewer interrupts, idempotency, and citation checks.
5. Add a reproducible agent evaluation command for the existing workflow scenarios.
6. Add audit retention, backup, and data deletion policies for SQLite, uploaded files, and vector indexes.
7. Consider Redis caching, reranking, or knowledge-graph expansion only after measurements show a need; these are not implemented now.

## Presentation outline

| Slide | Title | What to explain / show |
| --- | --- | --- |
| 1 | ClaimDesk AI in one minute | Internal motor-claims support prototype; preliminary assessment only. |
| 2 | The problem | Policy, SOP, claim, and estimate facts are spread across documents and structured records. |
| 3 | Users and scope | Officer and reviewer roles; explain that claimant access and automated settlement are out of scope. |
| 4 | Data behind the demo | Show the 19 PDFs, synthetic claim/policy/rate data, and evaluation fixtures. |
| 5 | System architecture | Walk from Streamlit through FastAPI, services, LangGraph/retrieval, Gemini, Chroma, SQLite, and local data. |
| 6 | Document Q&A | Demonstrate a question, retrieved passages, citations, abstention, and BM25 fallback. |
| 7 | Claim assessment agents | Explain deterministic pre-checks, supervisor, mandatory parallel specialists, and coordinator. |
| 8 | Human review and audit | Generate a report, submit it, show the review interrupt, decide with remarks, and inspect workflow history. |
| 9 | What is implemented vs. planned | Highlight no auth, synthetic data, no OCR, and no automatic evidence-request loop. |
| 10 | Demo and next steps | Start the API/UI, run one claim and one document question, then prioritize fixes and future work. |

## Reference and source notes

The reference discovery notebook was used only for its explanation order: problem, actors/data, scope, architecture, workflow, technology, limitations, and presentation planning. All implementation facts in this guide come from the current repository source, configuration, and data files. The notebook describes a broader blueprint in some places; proposed items from that blueprint are labeled as future scope here unless the current code implements them.
