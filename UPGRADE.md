# Move from single-user CodeMind to private workspaces

## Upgrade an existing Windows installation

1. Stop CodeMind using Ctrl+C. Keep a private backup of your earlier CodeMind folder, including its database and .env. If you use PostgreSQL, back up the database separately.
2. Extract this complete project to a new folder. To reuse an existing SQLite installation, copy your old **data** folder and your **.env** into this new folder beside run.py. For PostgreSQL use the existing DATABASE_URL and install the driver. Keep secrets and database files out of Git.
3. Double-click **start.cmd**. The first run installs Python packages. Visit [http://127.0.0.1:8000](http://127.0.0.1:8000). Refresh with Ctrl+F5 if your browser still shows the old app.
4. Click **Create account**. Use a unique username and a password of 12–256 characters. Store the password in a password manager. There is no email verification or self-service password reset.
5. Each new account starts with its own Orbit Store demo. Use **Import repository** to add a project, or follow the recovery steps below. Sign out using the arrow next to your username in the sidebar.

## Recover an earlier import

Old records have no verified owner. They remain in the database’s old tables. The application does not grant them to any account automatically. Only the database operator should run this command.

Stop the server, open PowerShell in the new folder and list projects that have not been assigned.

```powershell
.\.venv\Scripts\python.exe migrate_legacy.py
```

Verify the recipient's account with them independently before transferring anything. Use a listed project ID and a registered username in place of the example values.

```powershell
.\.venv\Scripts\python.exe migrate_legacy.py --repo REPO_ID --user USERNAME
```

The tool copies a single project with a new ID, leaves the original intact and records the transfer. It skips earlier chats by default. **Only if every earlier chat in that project belongs to the same recipient**, append `--include-chats` to the transfer command before running it the first time. A project can be assigned once. Conversations attached to the old shared demo remain archived. Restart the app and select the copied project in the sidebar.

For mixed or uncertain ownership, have each person reimport their own files. Do not expose the previous server or archived database to other users.

## What isolation covers

- Each request obtains its account from a server-side session. Account names are case-insensitive. Passwords use per-user salts and scrypt. A 12-hour HttpOnly cookie and a session-bound request header protect workspace requests.
- SQL keys include the owner. Repository metadata, source files, conversation rows, cached indexes, uploads, job status and retrieved context are scoped to that owner. Imported source is read as data. No repository code is executed.
- This is application-level separation on a shared server. Administrators with database or filesystem access can read stored content. A public GitHub repository stays public on GitHub. CodeMind does not provide separate virtual machines or encrypted per-user vaults.
- A configured Groq key is shared by all accounts. Groq receives the user's question, retrieved evidence and up to three previous exchanges from that conversation. Select Local search before sending sensitive questions. New chats default to Groq whenever configured.
- For two accounts on one computer, use different browser profiles or a normal and a private window. Tabs in one profile share a login. Sign out on shared machines. Downloaded Markdown files remain on disk.

## Before sharing a server

Set REGISTRATION_CODE in .env to a strong random value to limit new registrations. Without a code anyone who can reach the site can register and use the shared Groq quota. Use HTTPS with COOKIE_SECURE=1 and PUBLIC_ORIGIN set to the exact external origin. Keep one Uvicorn worker, restrict trusted proxy headers to your actual proxy, configure request limits at the proxy, and restrict server and database administration. Use a persistent database and private backups. The app includes basic in-process login throttling but no per-user model billing limits, email verification or password recovery. Review the deployment before exposing it publicly.

To check the separation, create account A, upload a ZIP and ask a question. Open a private browser window, create account B and confirm the imported repository is missing. Sign back in as A to verify the repository and chat remain available.
