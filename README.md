# CodeMind · Private workspaces

**Upgrading an existing installation?** Read [UPGRADE.md](UPGRADE.md) first. Previous shared data stays archived until the operator assigns a verified repository to a registered account.

Explore a small repository, search by meaning or identifier, follow import links, and check answers against highlighted source lines. The ZIP includes the React build and a quantized MiniLM model. You can run the local workspace with Python alone.

## Start on Windows

1. Install 64-bit Python 3.12 with the Windows Python launcher. Extract the entire ZIP.
2. Open the CodeMind folder and double-click **start.cmd**. The first run needs internet to install Python dependencies. Leave the terminal open.
3. Once Uvicorn reports that the application has started, open [http://127.0.0.1:8000](http://127.0.0.1:8000). Select **Create account** and choose a username and a password of at least 12 characters. Stop the server with Ctrl+C.

You can also use the VS Code PowerShell terminal inside the folder that contains run.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

If port 8000 is occupied, run `$env:PORT="8001"` in the same terminal before starting the server, then visit port 8001. If ONNX Runtime reports a missing DLL on Windows, check the Microsoft Visual C++ x64 runtime installation.

### macOS and Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

### Docker option

With Docker Compose installed, run `docker compose up --build` from the project root. Compose binds the service to 127.0.0.1 and keeps snapshots in a named volume. Run `docker compose down` to stop it.

## Try it in five minutes

1. Open the example checkout conversation. Click the Payment node or a file badge to inspect the exact lines. The three initial conversations are written walkthroughs of the bundled fictional store.
2. Select **New chat**, choose **Local search** in the composer and ask “How does the checkout flow work?” to generate a fresh static trace. Try “Where are payment tokens declined?” or “How are prices formatted?” to see actual ranked results.
3. Choose **Code search** or press Ctrl+K. Search for `validateCart`. Select a result, then **Ask about file** to scope a question to one file.
4. Open **Architecture**. Follow the incoming and outgoing local imports. Click the center file to inspect it. **Documentation** exports a Markdown inventory of files, symbols and imports.
5. Choose **Import repository**. Paste a public GitHub project URL such as `https://github.com/octocat/Spoon-Knife`, or upload a source ZIP. For a large project, ZIP a smaller source folder without dependencies. Use the sidebar repository selector to switch projects.
6. To update, use **Settings → Refresh index**. GitHub imports fetch the original branch. ZIP imports require a new ZIP of the same project. Unchanged files keep their embeddings. Previous answers retain their original excerpts. The download icon exports a chat as Markdown.

## Answer modes

**Local search** runs MiniLM on your CPU and merges semantic matches with BM25 and identifier overlap. It shows extractive evidence, including matching comments and declarations. Flow questions can show up to three direct calls from a matching symbol. The trace follows syntactic order and cannot prove runtime behavior. Short follow-ups containing pronouns also use the last question.

**Groq AI** enables generated explanations with retrieval-augmented generation. Create a file named `.env` beside run.py. You can copy `.env.example` first. Fill in both fields using your own API key and a chat model ID available in your Groq account.

```dotenv
GROQ_API_KEY=
GROQ_MODEL=
```

Restart the app. Groq is the default for every account when both fields are set. It receives the question, up to three prior exchanges from the current chat and up to five snippets or a project analysis with source paths. Check each answer against its sources. The generated citation numbers can be wrong. Switch back to local mode for private code. No key is included or required for local mode.

## Storage and limits

- Accounts have separate workspaces on a shared server. Run with one server process. Review the hosting, registration and privacy guidance in [UPGRADE.md](UPGRADE.md) before giving others access.
- SQLite stores source snapshots, vectors and chat history in `data/codemind.db`. The local Qdrant index is rebuilt from stored vectors on first search. To use a separate PostgreSQL database, install `psycopg[binary]` and set DATABASE_URL as shown in .env.example before starting. Tables initialize automatically. Switching databases does not migrate existing data.
- Import only code you can process. Review archives for secrets even when using the filename filters. The importer reads supported text files in memory and never runs project code. It skips dotfiles, common dependency directories, binaries, common secret filenames and files larger than 128 KiB.
- Per import, the limits are 15 MiB compressed, 10,000 ZIP entries, 350 supported files, 2 MiB of accepted source and 2,000 chunks. Public GitHub imports depend on network access and GitHub rate limits. If branch detection fails, supply the branch name or use a ZIP.
- Tree-sitter handles Python, Java, JS, JSX, TS and TSX. Other supported text formats use line windows. Import diagrams resolve common Python imports and relative JS/TS imports. Dynamic loading, aliases, re-exports and overloaded methods can be missed. Unusually long lines and 256-token embedding inputs may be truncated.
- The background queue runs inside the application. An interrupted job must be restarted. Refresh is manual. No external Redis or Celery process is required.

## Development

The bundled `web/dist` is ready to serve. After changing React files, use Node.js 22+ in a second terminal.

```bash
cd web
npm ci
npm run dev
```

The Vite development server proxies /api to port 8000. Run `npm run build` to replace the bundled build. FastAPI serves that build on the next startup. The API routes live in backend/main.py. Open /openapi.json for the schema.

| File | Responsibility |
| --- | --- |
| backend/auth.py | Account registration, login, password hashing and session checks |
| backend/overview.py | Evidence from package declarations and source imports |
| migrate_legacy.py | Offline assignment of previously unowned repositories |
| web/src/Access.jsx | Sign-in, registration, session changes and logout |
| backend/ingest.py | GitHub and ZIP reader, syntax parsing, source spans, import links |
| backend/search.py | MiniLM pooling, BM25, Qdrant, ranking, local traces |
| backend/store.py | SQL snapshots, conversations and in-memory cache |
| backend/main.py | HTTP endpoints, background import jobs and optional Groq calls |
| backend/demo.py | Guided example conversations linked to the sample files |
| web/src/app.jsx | React views, file explorer, Markdown, source viewer and export |
| web/src/styles.css | Responsive layout and component styling |
| evaluate.py | Repeatable retrieval benchmark |
| tests/test_app.py | API, ingestion and retrieval regression tests |

## Verify your work

Use the Python interpreter in your virtual environment. On Windows, replace `python` below with `.\.venv\Scripts\python.exe` if you have not activated it.

```bash
python -m pip install pytest
python -m pytest -q
python evaluate.py
```

The tests use a temporary database. The Groq response is mocked. The benchmark uses only the 13-file example and a real local model. Each question has one expected path. A hit means that path appears in the first k returned chunks. See docs/benchmark.txt for measured results and docs/WALKTHROUGH.md for interview preparation.

The model attribution and Apache 2.0 license are in model/. Third-party frontend notices are in web/THIRD_PARTY_NOTICES.txt. Keep these files with redistributed copies.
