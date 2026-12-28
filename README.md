# CodeMind — AI Codebase Intelligence Platform

**[Deploy this edition to Vercel with Neon](DEPLOY.md)** · Includes the React build and a FastAPI entry point.

Ask a question about a repository, follow the answer to the source, and inspect the lines that support it. CodeMind combines semantic search, keyword matching, and optional AI explanations in a browser workspace. Each account has its own imported repositories and conversations.

[Quick start](#quick-start) · [Try the demo](#try-the-demo) · [How it works](#how-it-works) · [Configuration](#configuration) · [API](#api) · [Evaluation](#evaluation) · [Deployment](#deployment) · [Troubleshooting](#limits-and-troubleshooting)

> **Can a failed payment still create an order?**
>
> In the bundled Orbit Store example, [checkout](sample/src/api/checkout.ts) waits for [processPayment](sample/src/services/payment.ts) before calling [saveOrder](sample/src/db/orders.ts). A declined token makes the payment function throw, so checkout stops before saving the order. Open the linked files to verify the sequence.

## What you can do

| Task | How CodeMind helps |
| --- | --- |
| Explore an unfamiliar project | Import a public GitHub repository or a source ZIP, browse files, and inspect symbols. |
| Find a specific implementation | Search by function name, error message, or a plain-English description. Restrict a question to one file. |
| Understand a technology stack | Inspect dependency declarations and imports. Basic stack questions in Groq mode can produce a compact table with clickable citations. |
| Follow dependencies | Use **Architecture** to browse incoming and outgoing imports. Local flow questions can show up to three direct calls from a matched symbol. |
| Check an answer | Open numbered sources to inspect indexed excerpts. View code blocks and Markdown tables directly in chat. |
| Revisit work | Refresh the index, reuse embeddings from unchanged files, and export a chat or a repository inventory as Markdown. |

## Quick start

Use **64-bit Python 3.12**. The full project includes the compiled React app in `web/dist` and a quantized embedding model in `model/`. With both present, you can start without Node.js, an API key, a separate vector server, or a GPU. The first dependency installation needs internet access.

Run commands from the project root, the directory containing [run.py](run.py) and [requirements.txt](requirements.txt).

> **Upgrading?** Read [UPGRADE.md](UPGRADE.md) before moving an older shared database. If you downloaded only the answer-formatting patch, merge it into the full private-workspace project first.

### Windows

Double-click [start.cmd](start.cmd) to set up the virtual environment and start the server. For manual setup in PowerShell, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

### macOS or Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

### Docker Compose

With Docker and Compose installed, run this command from the same directory.

```bash
docker compose up --build
```

The included [Compose file](compose.yaml) publishes port 8000 on the loopback interface and mounts the named volume `index` at `/app/data`. Run `docker compose down` to stop the service while keeping that volume.

### Open the app

1. Visit [http://127.0.0.1:8000](http://127.0.0.1:8000).
2. Choose **Create account**. Use a username of 3–32 characters and a password of 12–256 characters. Enter the invitation code if the host requires one.
3. Open **orbit-store**, the example repository included with every new account.
4. Stop a manually started server with **Ctrl+C**. On later runs, use the last startup command for your operating system.

## Try the demo

The three existing example conversations are written walkthroughs. Select **New chat** and **Local search** to run a fresh query against the bundled TypeScript project.

| Try this question | What to inspect |
| --- | --- |
| How does the checkout flow work? | [checkout.ts](sample/src/api/checkout.ts) calls cart validation, payment processing, and order storage in sequence. |
| What rejects empty carts? | [cart.ts](sample/src/services/cart.ts) checks the item count before computing the total. |
| Where are payments declined? | [payment.ts](sample/src/services/payment.ts) accepts only the simulated token `demo-approved`. |
| Which test covers failed payments? | [checkout.test.ts](sample/tests/checkout.test.ts) contains the failure case. |

Press **Ctrl+K** or **Cmd+K** to open **Code search**. Search for `validateCart`, open the result, then select **Ask about file**. Remove the file filter before asking a repository-wide question. **Ctrl+J** or **Cmd+J** opens a new chat.

### Import your own code

1. Select **Import repository** and choose a public GitHub URL or a ZIP archive.
2. For GitHub, enter a repository root URL such as `https://github.com/owner/repository`. Leave the branch blank to use the default branch. For private code, review a source-only ZIP before uploading it.
3. Choose **Import and index**. Wait for indexing to finish, then select the repository in the sidebar.
4. Ask *Which technologies are used in this project?* Expand **Sources** and check the manifests that support the answer.
5. After changes, choose **Settings → Refresh index**. GitHub refreshes use the original branch. ZIP refreshes require an updated archive. Earlier answers keep their original source excerpts.

## How it works

CodeMind uses retrieval-augmented generation (RAG) for AI answers. The application first finds evidence in the selected repository. When Groq is enabled and selected, it sends that evidence with the question to a language model.

```mermaid
flowchart TD
    A["Public GitHub repository or ZIP"] --> B["Filter files and parse code"]
    B --> C["Create source chunks and MiniLM embeddings"]
    C --> D[("SQL repository snapshots")]
    D --> E["Load the signed-in user's repository"]
    F["Question and optional file filter"] --> E
    E --> G{"Question type"}
    G -->|Project overview| H["Inspect manifests, imports and README"]
    G -->|Code question| I["Rank chunks with Qdrant, BM25 and identifiers"]
    H --> J{"Answer mode"}
    I --> J
    J -->|Local| K["Excerpts, stack report or call trace"]
    J -->|Groq| L["Generate an explanation from evidence"]
    K --> M["Answer with inspectable sources"]
    L --> M
```

### Indexing and retrieval

1. **Read source as data.** The importer reads supported files in memory, skips common dependency and build directories, and rejects unsafe archive paths. It never executes the imported project.
2. **Preserve source locations.** Tree-sitter identifies syntax boundaries in Python, Java, JavaScript, JSX, TypeScript, and TSX. Other accepted text files use line windows. Each chunk carries its file path, inclusive line range, and a symbol name when available.
3. **Embed on the CPU.** The bundled `all-MiniLM-L6-v2` encoder processes the path, symbol, and code using ONNX Runtime. Masked mean pooling and normalization produce a 384-dimensional vector. Inputs longer than 256 tokens are truncated.
4. **Retrieve relevant code.** Qdrant ranks vectors by cosine similarity. BM25 rewards matching terms, and identifier matching favors names in symbols and paths. A repeated-file penalty helps surface relevant evidence from more than one file.
5. **Handle project-wide questions separately.** The overview module checks files such as `package.json`, `pyproject.toml`, and `requirements.txt` alongside imports and file extensions. This helps distinguish a declared dependency from evidence that it is actively used.

The SQL database persists source snapshots and embeddings. CodeMind rebuilds a local, in-memory Qdrant index from these vectors on demand. A refresh only embeds chunks from new or changed files.

### Choosing an answer mode

| | Local search | Groq AI |
| --- | --- | --- |
| Best for | Finding exact code, checking symbols, or inspecting sensitive files on a trusted server | Explaining behavior, comparing modules, or summarizing retrieved evidence |
| Output | Extracted code, related files, static call traces, or a project report | Generated Markdown with source references |
| External model request | None | Question, up to three prior exchanges, and up to five retrieved excerpts or a project analysis with source locations |
| Setup | Included | Requires both Groq settings below |

Local search runs on the **machine hosting CodeMind**. If you use someone else's deployment, that server receives and stores the code you upload. A later Groq question in the same conversation can include earlier local exchanges. Keep sensitive work in a separate local-only chat.

**Reading citations.** Select a numbered badge to inspect the indexed passage. For basic stack questions, the application builds the table from detected dependencies and lets Groq supply a short introduction. Valid source numbers link to known excerpts, but a model can still misinterpret the code. Static call traces show source order and cannot prove which branches run.

## Configuration

Copy [.env.example](.env.example) to `.env` beside `run.py` if you do not already have one. Keep it out of version control. Restart the server after editing it.

```dotenv
GROQ_API_KEY=
GROQ_MODEL=
REGISTRATION_CODE=
PUBLIC_ORIGIN=
COOKIE_SECURE=0
```

| Setting | What to enter |
| --- | --- |
| `GROQ_API_KEY` | A server-side key from the [Groq Console](https://console.groq.com/keys). Never expose it through a frontend variable. |
| `GROQ_MODEL` | A chat model ID available to your Groq account. When both Groq values are present, new chats default to Groq for all accounts. |
| `REGISTRATION_CODE` | A long, private invitation code for new accounts. Leaving it blank permits open registration. |
| `PUBLIC_ORIGIN` | For hosted use, the exact browser-facing origin, such as `https://code.example.com`, without a trailing slash. Leave blank for ordinary local use. |
| `COOKIE_SECURE` | Set to `1` for an HTTPS deployment. Leave at `0` for local HTTP. |
| `DATABASE_URL` | Optional SQLAlchemy connection URL. The default database is `data/codemind.db`. |
| `HOST` and `PORT` | The Python launcher defaults to `127.0.0.1` and `8000`. Set these in the shell or hosting platform before starting the process. |

### Optional PostgreSQL storage

For the Python setup, activate the virtual environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Then install the PostgreSQL driver.

```bash
python -m pip install "psycopg[binary]"
```

Add the connection URL to `.env` using the SQLAlchemy driver prefix below. Replace the placeholders with your database credentials and follow your provider's TLS requirements.

```dotenv
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME
```

CodeMind initializes its tables at startup. Switching databases does **not** copy existing users, repositories, or chats. The PostgreSQL driver is included in this edition. For Docker, pass `DATABASE_URL` through the Compose service environment. PostgreSQL stores the snapshots in this version. Vector retrieval still uses local Qdrant.

## Account isolation and privacy

- Usernames are case-insensitive. Passwords are salted and hashed with scrypt. Sessions use a 12-hour HttpOnly cookie and a session-specific request header.
- Repository queries, chats, import status, and cached indexes are scoped to the signed-in account. Two users can import the same public repository independently.
- The server and database are shared. Administrators with storage access can read the saved source and conversations. New accounts share the server's Groq quota.
- Before inviting others, enable HTTPS, restrict registration, configure request limits, and protect backups. There is no self-service password reset or per-user model spending limit.
- Inspect archives for credentials and proprietary content before upload. Filename filters can miss secrets embedded in ordinary source files.

**Check isolation yourself.** Import a repository as account A. In a private browser window, create account B and verify that A's import and chat are absent. Return to A and confirm they are still visible. Two tabs in the same browser profile share a login.

## API

With the app running, inspect the [OpenAPI schema](http://127.0.0.1:8000/openapi.json). The browser client handles session credentials automatically. A custom client must retain the `cm_session` cookie and send the current user's `csrf` value in the `X-CM-Session` header for protected workspace requests, including reads.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check database connectivity and the active SQL dialect. |
| GET | `/api/auth/session` | Read the current session and whether registration requires an invitation. |
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Create an account, sign in, or end the session. |
| GET | `/api/repos` | List the current account's repositories and Groq availability. |
| POST | `/api/import` | Submit multipart form data with `url` and optional `branch`, or an `archive` file. Add `target` for a refresh. |
| GET | `/api/jobs/{job}` | Local launcher only. Poll until the import returns a repository ID or an error. |
| GET | `/api/repos/{repo}` | Read repository metadata, symbols, import edges, and chats. |
| GET | `/api/repos/{repo}/file?path=...` | Read an indexed source file. |
| POST | `/api/repos/{repo}/search` | Return up to 12 ranked chunks. |
| POST | `/api/repos/{repo}/ask` | Ask a question and return the updated conversation. |
| DELETE | `/api/repos/{repo}/chats/{cid}` | Delete a conversation. |
| DELETE | `/api/repos/{repo}` | Remove an imported repository and its conversations. |

### Example request

After signing in, send this JSON body to `POST /api/repos/demo/ask` with the session credentials described above.

```json
{
  "question": "Where are payments declined?",
  "scope": "src/services/payment.ts",
  "mode": "local"
}
```

The response contains the chat ID and a `turns` array. Read the last turn's `answer` and `sources`. For a follow-up, send the returned ID in the optional `chat` field. Omit `scope` to search the entire repository. The maximum question length is 1,600 characters.

## Development

The backend uses FastAPI, Uvicorn, Pydantic, SQLAlchemy, and HTTPX. The frontend uses React, Vite, Tailwind CSS, Lucide, React Markdown, and the GitHub Flavored Markdown plugin.

Keep the Python server running on port 8000. In a second terminal, use Node.js 22 or later to work on the frontend.

```bash
cd web
npm ci
npm run dev
```

Open the URL printed by Vite. Its development proxy forwards `/api` requests to the Python server. Run `npm run build` from `web/` to regenerate `web/dist` and restart FastAPI to serve the updated build.

### Where to make changes

| File | Responsibility |
| --- | --- |
| [backend/main.py](backend/main.py) | HTTP routes, import jobs, question handling, and Groq calls |
| [backend/auth.py](backend/auth.py) | Registration, login, session validation, and throttling |
| [backend/ingest.py](backend/ingest.py) | GitHub downloads, ZIP filtering, syntax parsing, and import edges |
| [backend/search.py](backend/search.py) | Embeddings, hybrid ranking, local excerpts, and call traces |
| [backend/overview.py](backend/overview.py) | Language, dependency, and project overview evidence |
| [backend/answers.py](backend/answers.py) | Groq instructions, stack tables, and cleanup of older citation formats |
| [backend/store.py](backend/store.py) | Account-scoped SQL records, compressed snapshots, and index caching |
| [web/src/app.jsx](web/src/app.jsx) | Workspace, search, source viewer, architecture view, and exports |
| [web/src/Access.jsx](web/src/Access.jsx) | Sign-in, registration, and session changes |
| [web/src/Answer.jsx](web/src/Answer.jsx) | Markdown tables and clickable source references |

## Evaluation

Run these commands from the project root with the app’s virtual environment activated. If PowerShell blocks activation, replace `python` in each command with `.\.venv\Scripts\python.exe`.

```bash
python -m pip install pytest
python -m pytest -q
python evaluate.py
```

| Check | Result on the bundled version | Scope |
| --- | --- | --- |
| [Automated tests](tests/) | 29 passed | Includes workspace isolation, imports, refreshes, search, stack detection, citation cleanup, and mocked Groq responses |
| Top-1 file retrieval | 12 of 12 | The first returned chunk came from the expected file. |
| Top-3 file retrieval | 12 of 12 | At least one of the first three chunks came from the expected file. |

The [retrieval benchmark](evaluate.py) runs the real local encoder on the 13-file Orbit Store sample. Each of the 12 questions has one expected file. These results describe retrieval on that small example only. They do not measure generated-answer correctness, latency, or performance on unfamiliar repositories. See the [per-question output](docs/benchmark.txt) to inspect the returned paths.

To evaluate your own changes, keep a separate set of questions and expected files from another repository. Include questions with similar function names in different modules and questions whose answers are missing from the code.

## Deployment

### Local and Docker servers

For a local or Docker deployment, run one long-lived Python process. FastAPI serves both the built frontend and the API, so the browser can use one origin. The [Dockerfile](Dockerfile) launches `python run.py` on `0.0.0.0` and reads the hosting platform's `PORT` setting.

1. Include `web/dist/`, `model/`, and `sample/` in the build. Exclude `.env`, database files, and user uploads.
2. For SQLite, mount persistent storage writable by the container user at `/app/data`. Alternatively, configure [PostgreSQL](#optional-postgresql-storage).
3. Set the public HTTPS origin, secure cookies, registration code, and optional Groq secrets on the server.
4. Start a single instance with one Uvicorn worker. Import status lives in process memory. Restart any import interrupted by a shutdown.
5. Check registration, an import, a cited answer, and account separation. Restart the service and confirm that the imported repository and chat remain available.

### Vercel and Neon

Use the [Vercel setup guide](DEPLOY.md) for the single-project deployment. The root [app.py](app.py) exports the FastAPI application over HTTPS, serving the bundled React build and the API. This entry point requires PostgreSQL and automatically accepts Neon's standard connection URI. Local development with `python run.py` still supports SQLite.

On Vercel, the import endpoint processes a small repository during the request and returns a repository ID directly. The client does not poll a process-local job on another function instance. ZIP uploads are capped at 4 MiB to allow for request overhead. Prefer small repositories. Timeouts interrupt imports and the app does not retry them in the background. On the local launcher the original background job API and 15 MiB upload cap remain in place.

## Limits and troubleshooting

| Import limit | Maximum |
| --- | --- |
| Compressed ZIP | 4 MiB for direct Vercel uploads, 15 MiB for local uploads and server-fetched GitHub archives |
| Archive entries | 10,000 |
| Accepted source files | 350 |
| Total accepted source | 2 MiB |
| Single file | 128 KiB, larger files are skipped |
| Indexed chunks | 2,000 |

For larger repositories, upload one module at a time. Include relevant manifests, source files, and tests. Omit dependencies and generated assets. The architecture view resolves common local imports and can miss dynamic imports, aliases, and re-exports.

| Symptom | What to check |
| --- | --- |
| Port 8000 is busy | In PowerShell, set `$env:PORT="8001"` before running the Python launcher, then open port 8001. |
| The API responds but the homepage returns 404 | Confirm that `web/dist/index.html` exists. If missing, build the frontend and restart the server. |
| Groq is unavailable or returns an error | Check both Groq settings, model access, network connectivity, and quota. Restart after changing settings. Select Local search to continue without Groq. |
| Sign-in returns an origin error | Match `PUBLIC_ORIGIN` to the browser's exact scheme, hostname, and port. Avoid switching between `localhost` and `127.0.0.1` during a session. |
| GitHub import fails | Use a public repository root URL, check the branch, or upload a smaller ZIP. |
| A stack answer misses a dependency | Clear the file filter, include the relevant manifests and imports, then refresh the index. |
| The chat still shows raw table characters | Check that the updated backend and compiled frontend are both installed. Restart the server and hard-refresh the page. |

## Further reading and attribution

- [Project walkthrough](docs/WALKTHROUGH.md) explains the demo and engineering decisions.
- [Upgrade guide](UPGRADE.md) covers moving from the earlier shared workspace and assigning legacy repositories.
- [Model attribution](model/README.md) and the [Apache 2.0 model license](model/LICENSE.txt) cover the bundled MiniLM encoder.
- [Frontend dependency notices](web/THIRD_PARTY_NOTICES.txt) list third-party packages and their licenses. Keep these notices with redistributed copies.
