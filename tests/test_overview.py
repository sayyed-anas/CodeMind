from backend.overview import overview


def test_exact_question():
    files = {
        "client/src/ProjectDetailForm.jsx": "export const ProjectDetailForm = () => <div/>",
        "client/src/data.js": """const description = "Developed a machine learning tool using TensorFlow." """,
        "client/package.json": '{\n "dependencies": {\n "react":"18",\n "tailwindcss":"4"\n },\n "devDependencies":{"vite":"6"}\n}',
        "api/package.json": '{"dependencies":{"express":"4","mongoose":"8","jsonwebtoken":"9"}}',
        "api/index.js": "const app = require('express')()",
    }
    answer, sources = overview("Which Technology is used in this project", files)
    for term in (
        "React",
        "Tailwind CSS",
        "Vite",
        "Express",
        "Mongoose (MongoDB)",
        "JSON Web Tokens",
    ):
        assert term in answer
    assert "TensorFlow" not in answer and "ProjectDetailForm" not in answer
    assert {s["path"] for s in sources if s["path"].endswith("json")} == {
        "client/package.json",
        "api/package.json",
    }
    for src in sources:
        assert src["body"] == "\n".join(
            files[src["path"]].splitlines()[src["start"] - 1 : src["end"]]
        )


def test_import_detection_and_scope():
    files = {
        "src/App.jsx": "import React from 'react'\nimport axios from 'axios'",
        "api.py": "from fastapi import FastAPI\nimport sqlite3",
    }
    text, _ = overview("what tech stack was used?", files)
    assert all(x in text for x in ("React", "FastAPI", "SQLite", "Axios"))
    text, sources = overview("Which database is used?", files, "src/App.jsx")
    assert not sources and "SQLite" not in text
    text, sources = overview("Which database is used?", files)
    assert "SQLite" in text and "React" not in text


def test_no_framework_guess_from_jsx():
    text, _ = overview(
        "Which technologies are used?",
        {"A.jsx": "const App=()=>null", "package.json": "broken"},
    )
    assert "JavaScript (JSX)" in text and "React" not in text


def test_intent_and_project_summary():
    assert overview("How does checkout work?", {"app.ts": "get()"}) is None
    text, _ = overview(
        "What is this project about?",
        {
            "README.md": "# Demo\nA sample checkout flow for testing payment handling.",
            "requirements.txt": "fastapi==0.115.0",
        },
    )
    assert "checkout" in text and "FastAPI" in text
