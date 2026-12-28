from backend.answers import normalize, present, render_generated, table_for


def test_flattened_answer():
    old = "| Category | Libraries / Tools | |----------|-------------------| | UI framework | React – frontend/package.json【5†L13-L19】 | | Build | Vite【5†L13-L15】 |"
    cleaned = normalize(old, [{}] * 5)
    assert len(cleaned.splitlines()) == 4
    assert cleaned.count("[5]") == 2 and "†" not in cleaned
    assert normalize(cleaned, [{}] * 5) == cleaned


def test_invalid_numbers_and_code():
    code = "\n\n```js\nconst arr = [33];\n// 【9†L8】\n```"
    text = "Use `x[32]`, arr[0] and [1] [99]【7†L9】." + code
    assert normalize(text, [{}]) == "Use `x[32]`, arr[0] and [1]." + code


def test_legacy_read_does_not_write_back():
    t = {
        "mode": "Groq",
        "answer": "React【1†L10-L15】",
        "sources": [{"start": 3, "end": 7}],
    }
    history = {"turns": [t]}
    assert present(history)["turns"][0]["answer"] == "React [1]"
    assert "†" in t["answer"]


def test_deterministic_stack_table():
    report = "I found\n\n- **Frontend** — React [1]\n- **Backend** — Express [2]"
    table = table_for("Which technologies is used in this project", report)
    result = render_generated("The UI uses React [1].", [{}, {}], table)
    assert "| Frontend | React [1] |" in result
    assert "| Backend | Express [2] |" in result
    assert result.count("| Category") == 1
    assert render_generated("wrong | table |\n| duplicate |", [{}, {}], table) == table
    assert table_for("Explain why React is used in detail", report) is None


def test_multiline_and_inline_code():
    text = "| One | Two |\n| --- | --- |\n| A | `value[3]` |"
    assert normalize(text, [{}]) == text
    assert (
        normalize("Link [8](https://example.org) and #12 [2†L99].", [{}, {}])
        == "Link [8](https://example.org) and #12 [2]."
    )
