"""Load untrusted archives as data only. Never extract or execute their contents."""

import io
import re
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from tree_sitter import Language, Parser
import tree_sitter_java as java
import tree_sitter_javascript as js
import tree_sitter_python as py
import tree_sitter_typescript as ts

MAX_ZIP = 15 * 1024**2
MAX_BYTES = 2 * 1024**2
MAX_FILES = 350
EXTENSIONS = set(
    "py js ts tsx jsx mjs cjs java go rs rb cs sql css scss html vue svelte json yaml yml toml md txt kt c cpp h hpp php sh swift dart".split()
)
IGNORE = set(
    ".git .idea .vscode node_modules __pycache__ dist build target vendor coverage out .next venv .venv env .cache .aws .ssh".split()
)
SKIP = re.compile(
    r"(?:^\.|lock\.json$|\.min\.|\.lock$|secret|credential|private[_-]?key|service[_-]?account|yarn\.lock|pnpm-lock)",
    re.I,
)
LANGS = {
    k: Language(v())
    for k, v in {
        "py": py.language,
        "java": java.language,
        "js": js.language,
        "jsx": js.language,
        "ts": ts.language_typescript,
        "tsx": ts.language_tsx,
    }.items()
}
BLOCKS = {
    "function_definition",
    "class_definition",
    "function_declaration",
    "class_declaration",
    "method_definition",
    "method_declaration",
    "interface_declaration",
    "lexical_declaration",
    "type_alias_declaration",
    "constructor_declaration",
}


def accepted(path):
    parts = path.split("/")
    if any(not p or p.startswith(".") or p.lower() in IGNORE for p in parts):
        return False
    return not SKIP.search(parts[-1]) and (
        parts[-1].lower() in {"dockerfile", "makefile"}
        or PurePosixPath(path).suffix.lower()[1:] in EXTENSIONS
    )


def unpack(raw):
    if len(raw) > MAX_ZIP:
        raise ValueError("ZIP exceeds 15 MB.")
    files, total = {}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries = z.infolist()
            if len(entries) > 10000:
                raise ValueError("Archive has too many entries.")
            names = [i.filename.split("/")[0] for i in entries if not i.is_dir()]
            strip = len(set(names)) == 1 and all(
                "/" in i.filename for i in entries if not i.is_dir()
            )
            for i in entries:
                path = i.filename
                if (
                    re.search(r"[\\:\x00-\x1f]", path)
                    or path.startswith("/")
                    or ".." in path.split("/")
                ):
                    raise ValueError("Unsafe filename in ZIP.")
                if (
                    i.is_dir()
                    or i.file_size > 128 * 1024
                    or (i.external_attr >> 16) & 0o170000 == 0o120000
                ):
                    continue
                if strip:
                    path = path.split("/", 1)[1]
                if len(path) > 250 or not accepted(path):
                    continue
                total += i.file_size
                if total > MAX_BYTES or len(files) >= MAX_FILES:
                    raise ValueError(
                        "Import a smaller folder (up to 350 files and 2 MB of source)."
                    )
                content = z.read(i)
                if b"\x00" in content or not content.strip():
                    continue
                files[path] = content.decode("utf-8-sig", errors="replace").replace(
                    "\r\n", "\n"
                )
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as e:
        raise ValueError("Choose a valid unencrypted ZIP.") from e
    if not files:
        raise ValueError("No supported source files found in this ZIP.")
    return files


def github(url, branch):
    match = re.fullmatch(
        r"https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", url.strip(), re.ASCII
    )
    if not match or any(x in {".", ".."} for x in match.groups()):
        raise ValueError("Enter a public https://github.com/owner/repository URL.")
    owner, repo = match.groups()
    if (
        not re.fullmatch(r"[a-zA-Z0-9_./-]{0,150}", branch)
        or ".." in branch
        or branch.startswith("/")
    ):
        raise ValueError("Invalid branch name.")
    with httpx.Client(timeout=25, headers={"User-Agent": "CodeMind-local"}) as client:
        if not branch:
            info = client.get(f"https://api.github.com/repos/{owner}/{repo}")
            info.raise_for_status()
            branch = info.json()["default_branch"]
        with client.stream(
            "GET",
            f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{quote(branch, safe='/')}",
        ) as res:
            res.raise_for_status()
            raw = bytearray()
            for part in res.iter_bytes(65536):
                raw.extend(part)
                if len(raw) > MAX_ZIP:
                    raise ValueError(
                        "Repository ZIP exceeds 15 MB. Upload a smaller folder."
                    )
    return repo, branch, unpack(raw)


def chunks(path, text):
    """Prefer syntax boundaries. Keep source coordinates one-based and inclusive."""
    ext = path.rsplit(".", 1)[-1].lower()
    lines = text.split("\n")
    starts = {0, len(lines)}
    symbols = {}
    calls = {}
    if ext in LANGS:
        root = Parser(LANGS[ext]).parse(text.encode()).root_node
        stack = [root]
        while stack:
            node = stack.pop()
            if node.type in ("call", "call_expression", "method_invocation"):
                name = node.child_by_field_name("function") or node.child_by_field_name(
                    "name"
                )
                if name and name.type == "identifier":
                    calls.setdefault(node.start_point.row, []).append(
                        name.text.decode(errors="replace")
                    )
            if node.type in BLOCKS:
                start = node.start_point.row
                name = node.child_by_field_name("name")
                if node.type == "lexical_declaration":
                    if node.parent.type not in ("export_statement", "program"):
                        stack.extend(reversed(node.named_children))
                        continue
                    name = (
                        node.named_children[0].child_by_field_name("name")
                        if node.named_children
                        else None
                    )
                if name:
                    symbols[start] = name.text.decode(errors="replace")[:90]
                while start > 0 and lines[start - 1].strip().startswith(
                    ("#", "//", "/*", "*", "@")
                ):
                    start -= 1
                starts.add(start)
            stack.extend(reversed(node.named_children))
    bounds = sorted(starts)
    for a, b in zip(bounds, bounds[1:]):
        while a < b:
            end, size = a, 0
            while end < min(a + 48, b) and size < 1450:
                size += len(lines[end]) + 1
                end += 1
            body = "\n".join(lines[a:end]).rstrip("\n")
            if body.strip():
                yield dict(
                    path=path,
                    start=a + 1,
                    end=a + body.count("\n") + 1,
                    symbol=next(
                        (symbols[i] for i in range(a, end) if i in symbols), ""
                    ),
                    calls=[x for i in range(a, end) for x in calls.get(i, [])][:50],
                    body=body[:3500],
                )
            a = end


def imports(files):
    edges = set()
    for path, body in files.items():
        parent = PurePosixPath(path).parent
        for key in re.findall(
            r"""(?:from\s+|require\(\s*|import\s*)['"]([^'"]+)['"]""", body
        ):
            if not key.startswith("."):
                continue
            import posixpath

            base = posixpath.normpath(str(parent / key))
            for suffix in (
                "",
                ".ts",
                ".tsx",
                ".js",
                ".jsx",
                ".mjs",
                "/index.ts",
                "/index.js",
            ):
                if base + suffix in files:
                    edges.add((path, base + suffix))
                    break
        if path.endswith(".py"):
            for dots, key in re.findall(
                r"^(?:from|import)\s+(\.*)([\w.]+)", body, re.M
            ):
                folder = parent
                for _ in range(len(dots) - 1):
                    folder = folder.parent
                base = key.replace(".", "/")
                if dots:
                    base = str(folder / base)
                for suffix in (".py", "/__init__.py"):
                    if base + suffix in files:
                        edges.add((path, base + suffix))
    return sorted(edges)
