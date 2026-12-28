# Deploy CodeMind on Vercel with Neon

This edition uses one Vercel project for FastAPI and the prebuilt React interface. PostgreSQL runs on Neon. Groq is optional. No Render service, Docker image, or paid persistent disk is required. Check each provider's usage limits before sharing the site.

## 1. Prepare a clean copy

Extract the archive. Open the inner **CodeMind** directory containing `app.py`, `requirements.txt`, `model`, and `web`. This is a complete copy of the app. Keep your old working directory intact and review any custom changes you made there before switching versions. This project contains no user database or live keys.

## 2. Check Neon

Open the [Neon Console](https://console.neon.tech/), choose your project and click **Connect**. Select the intended branch, database and role. Copy the complete connection string, including the TLS options. A pooled connection is suitable. Use the URI alone, without a shell command or surrounding quotes. The code accepts both `postgresql://` and `postgresql+psycopg://`.

If Neon SQL Editor showed a connection error, you can test the URI independently in PowerShell. Store it in an ignored `.env` file beside `app.py` as `DATABASE_URL=your_full_connection_string`. Do not upload this file.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_database.py
```

Expect **PostgreSQL connection OK.** This runs a read-only query. If the test fails, check your credentials, branch and network. Vercel connects from a different network, so also verify the deployed health endpoint. The database role must be allowed to create tables. Pointing at another database will not copy earlier SQLite data.

## 3. Push to GitHub

Create a new empty private repository in your personal GitHub account. Keep the original repo for comparison. From the extracted CodeMind directory, run the following commands. Substitute the repository URL.

```powershell
git init
git add .
git status --short
git ls-files app.py requirements.txt model/model_quantized.onnx web/dist/index.html
```

All four requested files should appear. Check that the staged files exclude `.env`, `.venv`, and user data. The blank `.env.example` is safe to commit.

```powershell
git commit -m "Prepare CodeMind for Vercel and Neon"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/CodeMind-Vercel.git
git push -u origin main
```

## 4. Import the project

Open [Vercel New Project](https://vercel.com/new), import the repository, and select the **FastAPI** preset. Use the directory containing `app.py` as the project root. Leave build, install and output settings on the framework defaults. The server uses `web/dist` directly. You do not need a Vite deployment or an API rewrite.

Under **Environment Variables**, add values for Production before deploying.

| Name | Value |
| --- | --- |
| `DATABASE_URL` | Required. Paste the Neon connection URI as a secret. |
| `REGISTRATION_CODE` | Recommended before you share the link. Choose a long random private code for signup. Without this code registration is open to anyone with access. |
| `GROQ_API_KEY` | Optional secret for Groq chat. |
| `GROQ_MODEL` | Your working model ID. Both Groq values must be set for Groq to become the default. |

Keep secrets out of client variables and Git. Use a separate database branch and separate credentials if enabling Preview deployments. The Vercel entry point uses secure cookies and checks the browser origin against the HTTPS host. Leave `PUBLIC_ORIGIN` unset unless you want to restrict access to one exact origin.

Click **Deploy**. If you later change variables, redeploy. A first launch may take longer while dependencies load and Neon wakes up.

## 5. Verify the result

1. Visit `/api/health` on the deployed domain. Expect `{"ok":true,"database":"postgresql"}`.
2. Visit the homepage, create an account with the registration code, and ask a question in the Orbit Store sample.
3. Import a small source ZIP. Stay on the page until indexing finishes. Ask a question, sign out, sign back in, and verify the saved chat.
4. Use a private browser window and a second account to check that the first account's import stays private. After a redeploy, verify the saved data again.

## Limits and debugging

- This is a small-project demo. Indexing runs during the import request. Use ZIPs up to 4 MiB and at most 350 accepted files, 2 MiB of source and 2,000 chunks. If a request times out, check the repository list and try a smaller folder. There is no durable job queue.
- Very long histories can reach function response limits. Avoid simultaneous edits to the same chat. In-memory login throttling is per instance. Use registration restrictions and platform request limits before sharing.
- If the homepage returns 404, check the root directory, framework preset and tracked `web/dist/index.html`. After changing frontend code, run `npm ci` and `npm run build` inside `web`, then commit the rebuilt `web/dist`.
- If the function fails, check Vercel logs. Confirm that the correct environment has a valid database URI, including TLS options, then redeploy. Avoid sharing logs containing passwords or keys.
- A missing Groq key or model leaves Local search available. Groq receives selected repository evidence and recent chat context when used. Keep sensitive work on a trusted host.

References — [FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi), [function limits](https://vercel.com/docs/functions/limitations), [environment variables](https://vercel.com/docs/environment-variables), [Neon connections](https://neon.com/docs/connect/connect-from-any-app).
