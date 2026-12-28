"""Answer repository-wide questions using file evidence, even on older indexes."""

import json
import re
import tomllib
from pathlib import PurePosixPath

LANGUAGES = {
    "py": "Python",
    "js": "JavaScript",
    "jsx": "JavaScript (JSX)",
    "mjs": "JavaScript",
    "ts": "TypeScript",
    "tsx": "TypeScript (TSX)",
    "java": "Java",
    "go": "Go",
    "rb": "Ruby",
    "rs": "Rust",
    "cs": "C#",
    "php": "PHP",
    "kt": "Kotlin",
    "c": "C",
    "cpp": "C++",
    "dart": "Dart",
    "swift": "Swift",
    "vue": "Vue components",
    "svelte": "Svelte components",
    "html": "HTML",
    "css": "CSS",
    "scss": "SCSS",
    "sql": "SQL",
}
PACKAGES = {
    "Frontend": {
        "react": "React",
        "react-dom": "React DOM",
        "react-router-dom": "React Router",
        "react-native": "React Native",
        "next": "Next.js",
        "vue": "Vue",
        "nuxt": "Nuxt",
        "@angular/core": "Angular",
        "svelte": "Svelte",
        "@reduxjs/toolkit": "Redux Toolkit",
        "tailwindcss": "Tailwind CSS",
        "@tailwindcss/vite": "Tailwind CSS",
        "@mui/material": "Material UI",
        "bootstrap": "Bootstrap",
        "axios": "Axios",
        "zustand": "Zustand",
        "framer-motion": "Framer Motion",
        "motion": "Motion",
    },
    "Backend": {
        "express": "Express",
        "fastify": "Fastify",
        "@nestjs/core": "NestJS",
        "koa": "Koa",
        "fastapi": "FastAPI",
        "flask": "Flask",
        "django": "Django",
        "uvicorn": "Uvicorn",
        "node": "Node.js",
        "node:http": "Node.js HTTP",
    },
    "Database libraries": {
        "mongodb": "MongoDB driver",
        "mongoose": "Mongoose (MongoDB)",
        "pg": "PostgreSQL driver",
        "mysql2": "MySQL driver",
        "sqlite3": "SQLite",
        "better-sqlite3": "SQLite",
        "psycopg": "PostgreSQL driver",
        "psycopg2": "PostgreSQL driver",
        "sqlalchemy": "SQLAlchemy",
        "@prisma/client": "Prisma",
        "prisma": "Prisma",
        "redis": "Redis client",
        "qdrant-client": "Qdrant client",
        "pymongo": "MongoDB driver",
        "mysql": "MySQL driver",
        "firebase": "Firebase SDK",
        "@supabase/supabase-js": "Supabase SDK",
    },
    "Authentication": {
        "jsonwebtoken": "JSON Web Tokens",
        "bcrypt": "bcrypt",
        "bcryptjs": "bcryptjs",
        "pyjwt": "PyJWT",
        "passport": "Passport",
        "next-auth": "NextAuth",
        "@clerk/nextjs": "Clerk",
        "@clerk/clerk-react": "Clerk",
    },
    "AI and data": {
        "groq": "Groq SDK",
        "groq-sdk": "Groq SDK",
        "openai": "OpenAI SDK",
        "langchain": "LangChain",
        "langgraph": "LangGraph",
        "torch": "PyTorch",
        "tensorflow": "TensorFlow",
        "scikit-learn": "scikit-learn",
        "sklearn": "scikit-learn",
        "numpy": "NumPy",
        "pandas": "pandas",
        "transformers": "Transformers",
        "sentence-transformers": "Sentence Transformers",
        "onnxruntime": "ONNX Runtime",
        "mcp": "MCP SDK",
        "@google/generative-ai": "Google Generative AI SDK",
    },
    "Tools": {
        "vite": "Vite",
        "webpack": "webpack",
        "eslint": "ESLint",
        "jest": "Jest",
        "pytest": "pytest",
        "vitest": "Vitest",
        "typescript": "TypeScript compiler",
        "tsx": "tsx",
        "nodemon": "nodemon",
        "docker": "Docker",
        "ts-node": "ts-node",
    },
    "Other libraries": {
        "cloudinary": "Cloudinary",
        "multer": "Multer",
        "jspdf": "jsPDF",
        "html2canvas": "html2canvas",
        "html2pdf.js": "html2pdf.js",
        "nodemailer": "Nodemailer",
        "stripe": "Stripe SDK",
        "socket.io": "Socket.IO",
    },
}
LOOKUP = {
    k: (group, label)
    for group, mapping in PACKAGES.items()
    for k, label in mapping.items()
}
STACK = re.compile(
    r"\b(technolog(?:y|ies)|techs?|tech[ -]?stacks?|technology stack|frameworks?|programming languages?|languages? used|libraries|dependencies|built (?:using|with|in)|written in|stack used)\b",
    re.I,
)
SUMMARY = re.compile(
    r"\b(?:project|repo(?:sitory)?|app(?:lication)?|codebase) (?:about|overview|summary|purpose)\b|\b(?:explain|describe|summari[sz]e|overview of|tell me about|what is|what does|purpose of) (?:this |the |my )?(?:project|repo(?:sitory)?|app(?:lication)?|codebase)\b",
    re.I,
)
DATABASE = re.compile(
    r"\b(?:which|what) (?:type of )?(?:database|db)\b|\b(?:database|db) (?:is )?(?:used|stack)\b",
    re.I,
)
JS_IMPORT = re.compile(
    r"""^\s*(?:import\s+(?:[^'";]*?\s+from\s+)?|export\s+[^'";]*?\s+from\s+|(?:const|var|let)\s+[^=]+?=\s*require\(\s*)['"]([^'"]+)['"]"""
)
PY_IMPORT = re.compile(r"^\s*(?:from|import)\s+([a-zA-Z_][\w]*)")
PACKAGE = re.compile(r"^([\w.-]+)")


def evidence(files):
    """Pick one actual declaration or import per recognized technology."""
    found = {}

    def add(group, label, path, line=1, priority=1):
        prev = found.get((group, label))
        if prev is None or priority < prev[0]:
            found[(group, label)] = (priority, path, line)

    def package(name, path, line, priority):
        key = name.lower().replace("_", "-")
        if key in LOOKUP:
            add(*LOOKUP[key], path, line, priority)

    for path, body in sorted(files.items(), key=lambda kv: (kv[0].count("/"), kv[0])):
        name = PurePosixPath(path).name.lower()
        ext = name.rsplit(".", 1)[-1]
        if name == "dockerfile":
            add("Tools", "Docker", path)
        if ext in LANGUAGES and not re.search(r"\.config\.[^.]+$|\.d\.ts$", name):
            add("Languages", LANGUAGES[ext], path)
        if name == "package.json":
            try:
                obj = json.loads(body)
            except (ValueError, RecursionError):
                continue
            if not isinstance(obj, dict):
                continue
            for section in [
                "dependencies",
                "devDependencies",
                "peerDependencies",
                "optionalDependencies",
                "engines",
            ]:
                group = obj.get(section)
                if not isinstance(group, dict):
                    continue
                for key in group:
                    if key.lower() not in LOOKUP:
                        continue
                    pos = re.search(r'"' + re.escape(key) + r'"\s*:', body)
                    if pos:
                        package(key, path, body.count("\n", 0, pos.start()) + 1, 0)
            continue
        if name == "pyproject.toml":
            try:
                config = tomllib.loads(body)
            except (ValueError, RecursionError):
                continue
            project = config.get("project", {})
            deps = project.get("dependencies", []) if isinstance(project, dict) else []
            if isinstance(deps, list):
                for dep in deps:
                    m = PACKAGE.match(dep) if isinstance(dep, str) else None
                    if m and m[1] in body:
                        package(
                            m[1], path, body.count("\n", 0, body.index(m[1])) + 1, 0
                        )
            continue
        if name.startswith("requirements") and ext == "txt":
            for i, line in enumerate(body.splitlines(), 1):
                m = PACKAGE.match(line.strip())
                if m:
                    package(m[1], path, i, 0)
        elif ext in {"js", "ts", "jsx", "tsx", "mjs", "cjs", "py", "vue", "svelte"}:
            for i, line in enumerate(body.splitlines(), 1):
                if ext == "py":
                    m = PY_IMPORT.match(line)
                    if m:
                        package(m[1], path, i, 1)
                else:
                    m = JS_IMPORT.match(line)
                    if m:
                        parts = m[1].split("/")
                        package(
                            "/".join(parts[:2]) if m[1].startswith("@") else parts[0],
                            path,
                            i,
                            1,
                        )
        elif ext == "css":
            for i, line in enumerate(body.splitlines(), 1):
                if re.match(
                    r"""^\s*@(?:tailwind\s+|import\s+["']tailwindcss["'])""", line
                ):
                    package("tailwindcss", path, i, 1)
    return found


def overview(question, files, scope=None):
    """Return an answer and verifiable source ranges, or defer to hybrid RAG."""
    database = bool(DATABASE.search(question))
    stack = bool(STACK.search(question))
    summary = bool(SUMMARY.search(question)) and not (stack or database)
    if not (database or stack or summary):
        return None
    if scope:
        files = {scope: files[scope]}
    found = evidence(files)
    citations = {}

    def cite(path, line):
        if path not in citations:
            citations[path] = [line, line, len(citations) + 1]
        ref = citations[path]
        ref[0] = min(ref[0], line)
        ref[1] = max(ref[1], line)
        return ref[2]

    parts = []
    if summary:
        for path in sorted(files, key=lambda p: (p.count("/"), p)):
            if PurePosixPath(path).name.lower() != "readme.md":
                continue
            for i, line in enumerate(files[path].splitlines()[:35], 1):
                line = line.strip()
                if (
                    len(line) > 25
                    and line[0].isalnum()
                    and not line.startswith(("npm ", "pip ", "http"))
                ):
                    parts.append(
                        "The README describes the project this way ["
                        + str(cite(path, i))
                        + "]\n\n> "
                        + line[:360]
                    )
                    break
            if parts:
                break
        if not parts:
            parts.append(
                "I found "
                + str(len(files))
                + " indexed files. I couldn’t verify the project’s purpose from a README."
            )
    groups = ["Database libraries"] if database else ["Languages", *PACKAGES]
    if (
        stack
        and not database
        and re.search(r"\b(front[ -]?end|client side)\b", question, re.I)
        and not re.search(r"back[ -]?end", question, re.I)
    ):
        groups = ["Frontend"]
    if (
        stack
        and not database
        and re.search(r"\bback[ -]?end\b", question, re.I)
        and not re.search(r"front[ -]?end", question, re.I)
    ):
        groups = ["Backend", "Database libraries", "Authentication"]
    rows = []
    for group in groups:
        entries = [
            (label, path, line)
            for (g, label), (_, path, line) in found.items()
            if g == group
        ]
        if not entries:
            continue
        by_path = {}
        for label, path, line in entries:
            if len(citations) >= 12 and path not in citations:
                continue
            by_path.setdefault(cite(path, line), []).append(label)
        if by_path:
            values = ", ".join(
                ", ".join(names) + f" [{number}]" for number, names in by_path.items()
            )
            rows.append(f"- **{group}** — {values}")
    if rows:
        parts.append(
            (
                "The selected file shows"
                if scope
                else "I found the following in the indexed project"
            )
            + "\n\n"
            + "\n".join(rows)
        )
        if database:
            parts.append(
                "These libraries indicate database support. The active database depends on the runtime configuration."
            )
        elif not any(g not in {"Languages", "Tools"} for g, label in found):
            parts.append(
                "I couldn’t verify a framework from these files. Include the dependency manifests and source imports to identify more of the stack."
            )
    else:
        parts.append(
            "I couldn’t confirm "
            + ("a database" if database else "these technologies")
            + " from the indexed files. "
            + (
                "Remove the file filter to search the whole project."
                if scope
                else "Include package.json, requirements.txt or the relevant source imports and refresh the index."
            )
        )
    sources = []
    for path, (start, end, _) in citations.items():
        lines = files[path].splitlines()
        sources.append(
            dict(
                path=path,
                start=start,
                end=end,
                symbol="",
                body="\n".join(lines[start - 1 : end]),
            )
        )
    return "\n\n".join(parts), sources
