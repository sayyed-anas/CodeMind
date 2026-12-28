# CodeMind — AI Codebase Intelligence Platform

Ask a question about a repository and follow the answer back to the code. CodeMind combines semantic search, keyword matching and optional Groq explanations in a React workspace. Each account has its own repositories, indexes and conversations.

[Quick start](#quick-start) · [Demo](#try-orbit-store) · [Architecture](#how-it-works) · [Sidebar v2](#sidebar-v2) · [Configuration](#configuration) · [Deployment](#deploy-on-vercel-with-neon) · [API](#api-reference) · [Tests](#tests-and-evaluation)

> **Can checkout save an order after a payment fails?**
>
> In the included Orbit Store example, [checkout()](sample/src/api/checkout.ts) waits for [processPayment()](sample/src/services/payment.ts) before calling [saveOrder()](sample/src/db/orders.ts). A declined payment throws an error, so execution stops before the save. The [checkout test](sample/tests/checkout.test.ts) shows how to reproduce the failure.

## Features

| Task | How to do it |
| --- | --- |
| Explore an unfamiliar project | Import a public GitHub repository or a source ZIP. Browse files and inspect the detected languages. |
| Find an implementation | Search by symbol, error message or plain-English description. Open a result and choose **Ask about file** to narrow the scope. |
| Identify the technology stack | Ask which technologies the project uses. Follow the sources to dependency manifests and imports. |
| Trace dependencies | Open **Architecture** to inspect incoming and outgoing imports. Local search can also trace direct function calls. |
| Verify an AI answer | Select a numbered citation to inspect the file, line range and indexed source excerpt. |
| Continue work | Switch between repositories, reopen saved chats and export conversations or repository documentation as Markdown. |
| Reindex changes | Choose **Settings → Refresh index**. CodeMind reuses embeddings for unchanged files. |

## Quick start

Use **Python 3.12** and **Git**. A fresh source checkout also needs Node.js and npm to build the frontend. Node.js 22 is a suitable choice. The local setup uses SQLite and the bundled CPU embedding model. You can try it without a Groq API key, a GPU or a separate vector database.

### 1. Get the project

```bash
git clone https://github.com/sayyed-anas/CodeMind.git
cd CodeMind
```

If you already have the project, open the folder containing `run.py`, `requirements.txt`, `backend/` and `web/`.

### 2. Build the frontend

```bash
cd web
npm ci
npm run build
cd ..
```

You can skip this step if your copy already includes an up-to-date `web/dist/index.html` and its assets. Repeat it after editing the frontend. The Python launcher serves the compiled files in `web/dist/`.

### 3. Start FastAPI

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and select **Create account**. Choose a username of 3–32 characters and a password of 12–256 characters. Enter an invitation code if the host requires one.

Use **Ctrl+C** to stop the server. On subsequent runs, repeat only the command that launches `run.py`.

<details>
<summary>Other ways to run CodeMind</summary>

- **Windows launcher** · After building the frontend, double-click [start.cmd](start.cmd) to set up the Python environment and start the app.
- **Frontend development** · Leave FastAPI on port 8000. In a second terminal, run `cd web` and `npm run dev`. Open the URL printed by Vite. Its development proxy forwards `/api` requests to FastAPI.
- **Docker Compose** · Build the frontend first, then run `docker compose up --build` at the repository root. The [Compose configuration](compose.yaml) publishes port 8000 on localhost and stores SQLite data in the named volume `index`. Use `docker compose down` to stop it. To use PostgreSQL in Docker, also pass `DATABASE_URL` through the service environment.

</details>

## Try Orbit Store

Every new account includes **orbit-store**, a small TypeScript project with three example conversations. Start a **New chat** to run your own query.

| Question | Evidence to inspect |
| --- | --- |
| How does checkout work? | [Checkout sequence](sample/src/api/checkout.ts) |
| Where does the app reject an empty cart? | [Cart validation](sample/src/services/cart.ts) |
| Which token makes a payment succeed? | [Payment simulation](sample/src/services/payment.ts) |
| Which test covers a declined payment? | [Checkout tests](sample/tests/checkout.test.ts) |

Use **Ctrl+K** or **Cmd+K** for code search and **Ctrl+J** or **Cmd+J** for a new chat.

### Import your own repository

1. Choose **Import repository** from the sidebar.
2. Enter a public repository URL such as `https://github.com/owner/repository`. Leave the branch blank to use the default branch. For private code, upload a reviewed ZIP containing only files you have permission to share.
3. Select **Import and index**. When indexing finishes, ask *Which technologies are used in this project?* Check the cited manifests and imports.
4. After changing the source, use **Settings → Refresh index**. A GitHub refresh reads the original branch. A ZIP refresh needs a new archive. Earlier replies retain the excerpts used to answer them.

## How it works

CodeMind uses retrieval-augmented generation (RAG) for Groq answers. It first retrieves evidence from the selected repository. You can inspect that evidence even when you use local search.

```mermaid
flowchart TD
    A["GitHub or ZIP"] --> B["Filter files and parse symbols"]
    B --> C["Create chunks and MiniLM embeddings"]
    C --> D[("SQLite or PostgreSQL")]
    D --> E["Load the account's repository revision"]
    F["Question and optional file scope"] --> E
    E --> G{"Question type"}
    G -->|Code| H["Rank excerpts by meaning, keywords and identifiers"]
    G -->|Overview| I["Inspect manifests, imports and project files"]
    H --> J{"Answer mode"}
    I --> J
    J -->|Local| K["Excerpts, project report or call trace"]
    J -->|Groq| L["Generate an explanation from evidence"]
    K --> M["Answer with clickable sources"]
    L --> M
```

### Technology stack

| Layer | Technologies | Role |
| --- | --- | --- |
| Interface | React, Vite, Tailwind CSS, Lucide, React Markdown, remark-gfm | Chat, tables, citations, file explorer and dependency views |
| API | Python, FastAPI, Uvicorn, Pydantic, HTTPX | Sessions, imports, validation and Groq requests |
| Code analysis | Tree-sitter | Syntax-aware chunks for Python, Java, JavaScript, JSX, TypeScript and TSX |
| Embeddings | all-MiniLM-L6-v2, ONNX Runtime, Tokenizers, NumPy | Normalized 384-dimensional vectors computed on the CPU |
| Retrieval | In-memory Qdrant, BM25, identifier matching | Rank code by semantic similarity, matching terms, symbols and filenames |
| Persistence | SQLAlchemy, SQLite or PostgreSQL via Psycopg | Accounts, sessions, compressed source snapshots, embeddings, overviews and chats |
| Hosting | Vercel Services and Neon PostgreSQL | One public domain with separate frontend and backend builds |

### Indexing and retrieval

- **Parsing** · The importer reads source as data and skips common dependency and build directories. Supported files without a syntax parser use line windows. Each chunk retains its path and line range.
- **Embedding** · The encoder processes the path, symbol and source text together, with a 256-token input limit. The database stores the resulting vectors alongside the snapshot.
- **Ranking** · CodeMind rebuilds an in-memory Qdrant index on demand. It combines cosine similarity with keyword and identifier scores. A repeated-file penalty helps surface related files.
- **Project overview** · Stack questions use a separate analysis of manifests, imports and file types. For supported stack questions in Groq mode, CodeMind builds the table from detected evidence and asks Groq for a short introduction.

Static analysis can miss dynamic imports and runtime branches. Check the cited lines and run the project’s own tests before relying on an explanation.

## Sidebar v2

Open **Settings** and look for **CodeMind · Sidebar v2** to verify the frontend version.

| When you switch | What CodeMind does |
| --- | --- |
| After the first workspace opens | Preloads up to two other repositories in the background. Hovering or focusing a menu item can also start a request. |
| A cached entry is under 30 seconds old | Displays it without another repository request. |
| A cached entry is 30 seconds to under 10 minutes old | Displays the cached view and checks for updates in the background. Changes from another device may briefly appear stale. |
| The entry is missing or expired | Requests a compact overview with the newest conversation and titles of older chats. |
| You switch again before loading finishes | Cancels or ignores the earlier selection so the last click wins. |

The signed-in tab keeps up to six recent workspaces in memory. Reloading or signing out clears that cache. The server stores repository overviews separately in `cm_repo_views`, so an ordinary switch can skip loading the full source and embeddings. Opening a repository created before this update builds its overview once.

Long conversations initially show the latest three exchanges. **Show earlier messages** reveals up to ten more at a time. Markdown export includes the complete conversation. For repositories with more than 120 files, top-level folders start collapsed.

## Configuration

For local development, copy [.env.example](.env.example) to `.env` beside `run.py` if you do not already have one. Restart the server after changing it. Keep secrets out of Git and frontend variables.

```dotenv
GROQ_API_KEY=
GROQ_MODEL=
DATABASE_URL=
REGISTRATION_CODE=
PUBLIC_ORIGIN=
COOKIE_SECURE=0
```

| Variable | Behavior |
| --- | --- |
| `GROQ_API_KEY` | Server-side key from the [Groq Console](https://console.groq.com/keys). |
| `GROQ_MODEL` | A chat model ID enabled for your Groq account. When both Groq values are set, new chats default to Groq. |
| `DATABASE_URL` | Leave blank for local SQLite at `data/codemind.db`. The Vercel entry point requires PostgreSQL. |
| `REGISTRATION_CODE` | Optional invitation code for new users. Registration is open when empty. Set a private code before sharing a hosted instance. |
| `PUBLIC_ORIGIN` | Optional exact browser origin, including scheme and port if applicable. Leave blank for the standard same-origin setup. |
| `COOKIE_SECURE` | Leave at `0` for local HTTP. The Vercel entry point enables secure cookies automatically. |
| `HOST`, `PORT` | Set in the shell before running `run.py` to override `127.0.0.1` and `8000`. |

### Local search, Groq and privacy

**Local search** runs on the machine hosting CodeMind. It returns matching excerpts, project reports or static call traces without sending a generation request to Groq. On a hosted instance, the application server still receives and stores uploaded code.

**Groq** receives the question, up to three earlier exchanges and relevant evidence. A typical code question includes up to five retrieved excerpts. For a project overview, the server can send the detected stack and source locations. A later Groq request can include earlier local replies in the same chat. Use a separate local-only conversation for sensitive work.

CodeMind scopes repositories, chats, jobs and cached indexes to each signed-in account. Passwords use salted scrypt hashes. Sessions use a 12-hour HttpOnly cookie and a session-specific request header. The database and configured Groq quota are shared across accounts. Anyone with direct database access can read stored source and conversations.

Review archives for credentials before uploading. To check isolation, import a project as one account, then sign in with a second account in a private browser window. The second account should see only its own repositories and chats.

## Deploy on Vercel with Neon

The root [vercel.json](vercel.json) defines two services in one project. The browser requests relative `/api/...` URLs on the same domain. This layout needs no private service binding.

| Service | Root | Public route | Build or entry point |
| --- | --- | --- | --- |
| `app` | `.` | `/api/(.*)` | [app.py](app.py) exports FastAPI. The Python function excludes `web/**`. |
| `web` | `web` | `/(.*)` after the API rule | Vite runs `npm run build -- --outDir dist-vercel` and serves `web/dist-vercel/`. |

1. In the [Neon Console](https://console.neon.tech/), select the intended project, branch, database and role. Copy the full PostgreSQL URI from **Connect**, including its TLS parameters.
2. Import the GitHub repository into Vercel from the repository root. Keep the service configuration in `vercel.json`. The API rewrite must precede the frontend catch-all.
3. Set `DATABASE_URL` for the FastAPI service. Add `REGISTRATION_CODE` to restrict signup and both Groq values to enable AI answers. Use separate database credentials for previews if previews should not access production data.
4. Deploy the commit containing the backend, model files, sample project, frontend source and lockfile. Let Vite generate its deployment assets. Keep `.env`, local databases, `node_modules/` and generated build directories out of new commits.
5. Open `/api/health` on the deployed domain. Expect `{"ok":true,"database":"postgresql"}`. Sign in, check **Settings** for Sidebar v2, import a small ZIP and confirm the saved chat is still available after signing back in.

The backend accepts `postgresql://` and `postgresql+psycopg://` URIs. It creates missing tables and indexes at startup, so the database role needs permission to create them. To check connectivity locally, put the URI in your ignored `.env` file and run `python check_database.py` from the activated environment. The script runs a read-only query. Changing the URI does not migrate existing SQLite accounts or repositories.

See [Vercel Services](https://vercel.com/docs/services) and [Neon connection examples](https://neon.com/docs/connect/connect-from-any-app) for provider setup.

## API reference

The [local OpenAPI schema](http://127.0.0.1:8000/openapi.json) describes request and response types. The browser handles authentication automatically. For a custom client, keep the `cm_session` cookie and send the current session’s `csrf` value in the `X-CM-Session` header on protected requests, including reads.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check database connectivity and SQL dialect. |
| GET | `/api/auth/session` | Check the current user and invitation requirement. |
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Create an account, start a session or sign out. |
| GET | `/api/repos` | List the account’s repositories, Groq availability and upload limit. |
| POST | `/api/import` | Send multipart `url` and optional `branch`, or an `archive` file. Add `target` to refresh an existing repository. |
| GET | `/api/jobs/{job}` | Poll a local import job. Vercel imports finish in the original request. |
| GET | `/api/repos/{repo}?compact=true` | Load the overview, latest chat and older titles. Omit the query parameter for the full history. |
| GET | `/api/repos/{repo}/chats/{cid}` | Load one complete conversation. |
| GET | `/api/repos/{repo}/file?path=...` | Read one indexed source file. |
| POST | `/api/repos/{repo}/search` | Return up to 12 ranked source chunks. |
| POST | `/api/repos/{repo}/ask` | Ask a question and return the updated chat. |
| DELETE | `/api/repos/{repo}/chats/{cid}` | Delete one conversation. |
| DELETE | `/api/repos/{repo}` | Remove an imported repository and its conversations. |

For example, send this body to `POST /api/repos/demo/ask` after signing in.

```json
{
  "question": "Where are payments declined?",
  "scope": "src/services/payment.ts",
  "mode": "local"
}
```

Read the latest entry in `turns` for the answer and sources. For a follow-up, pass the returned conversation ID as `chat`. Omit `scope` to search the whole repository. Questions can contain up to 1,600 characters.

## Tests and evaluation

Activate the Python environment, then run the following commands from the project root.

```bash
python -m pip install pytest
python -m pytest -q
python evaluate.py
```

| Check | Observed result | What it measures |
| --- | --- | --- |
| [Automated tests](tests/) | 32 passed | Imports, account isolation, repository refresh, compact responses, retrieval, citations and mocked Groq behavior |
| [Top-1 retrieval](evaluate.py) | 12/12 | The first result came from the expected file. |
| [Top-3 retrieval](evaluate.py) | 12/12 | The expected file appeared among the first three results. |

The retrieval evaluation uses the bundled encoder and 12 fixed questions about Orbit Store. It measures file selection on this small sample. Generated-answer quality and performance on other repositories need separate evaluation.

**Sidebar performance check.** In a local Chromium test with 300 additional files and a 35-exchange conversation per repository, the median repeat switch took about 23 ms with Sidebar v2 and 104 ms with the earlier build. The test measured the time from clicking a repository to the requested content appearing in the page. It used the final four of six alternating switches after visiting both repositories. The earlier build issued six requests during those switches. Sidebar v2 issued zero during switching after two background requests. These local observations vary with the device, workload and cache state.

To check your own instance, open the browser’s Network panel and filter for `compact=true`. Visit two repositories, let both load, then switch back and forth within 30 seconds. A fresh cache hit should display the workspace without another overview request.

## Limits and troubleshooting

| Import constraint | Limit |
| --- | --- |
| Direct ZIP upload | 4 MiB on Vercel, 15 MiB locally |
| GitHub archive fetched by the server | 15 MiB |
| Archive entries | 10,000 |
| Accepted source | 350 files and 2 MiB total |
| Individual file | Files larger than 128 KiB are skipped |
| Indexed chunks | 2,000 per repository |

For large projects, import a smaller module with its manifests and tests. Local imports run in a background job held by one Python process. Vercel completes indexing during the upload request. If a request times out, check the repository list before retrying with fewer files.

| Symptom | What to check |
| --- | --- |
| Old sidebar or missing homepage locally | Rebuild with `npm ci` and `npm run build` inside `web/`. Restart FastAPI and hard-refresh the browser. |
| Vercel reports a missing CSS file under `web/dist` | Check that the Vite service builds to `dist-vercel`, its output directory matches and the Python function excludes `web/**`. |
| Slow first visit | The server or database may be waking up. Older repositories also need a one-time overview. Use the Network panel to distinguish a slow request from a slow render. |
| `No module named 'psycopg'` | Install `requirements.txt` with the same virtual environment’s Python executable that starts CodeMind. The driver is included. |
| Groq is unavailable | Check the server’s API key, model ID, network and quota. Restart or redeploy after editing environment variables. |
| Sign-in returns an origin error | Check the exact scheme, hostname and port in `PUBLIC_ORIGIN`. Use one hostname consistently throughout the session. |
| An answer misses dependencies | Clear any file scope, include the relevant manifests and refresh the index. |

## Source guide

| Files | Responsibility |
| --- | --- |
| [main.py](backend/main.py) · [auth.py](backend/auth.py) | API routes, import jobs, sessions and access checks |
| [ingest.py](backend/ingest.py) · [search.py](backend/search.py) | File filtering, parsing, embeddings, hybrid ranking and call tracing |
| [overview.py](backend/overview.py) · [answers.py](backend/answers.py) | Stack detection, answer formatting and source references |
| [store.py](backend/store.py) | SQL persistence, compact repository views and cached indexes |
| [app.jsx](web/src/app.jsx) · [Access.jsx](web/src/Access.jsx) · [Answer.jsx](web/src/Answer.jsx) | Sidebar, workspace, authentication, Markdown and clickable citations |
| [test_repository_switch.py](tests/test_repository_switch.py) | Overview compatibility, refresh behavior and account isolation |

For older shared databases, review the [upgrade guide](UPGRADE.md) before assigning legacy repositories. The bundled encoder has its own [model attribution](model/README.md) and [Apache 2.0 license](model/LICENSE.txt). See the [frontend notices](web/THIRD_PARTY_NOTICES.txt) for third-party dependencies.
