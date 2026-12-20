"""Offline repository checks. This script never contacts an API or runs a signer."""
import argparse
import ast
import hashlib
import importlib.util
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
IGNORED = {".git", ".venv", "__pycache__", ".pytest_cache", "build", "dist"}
BINARY_SUFFIXES = {".jar", ".apk", ".dex", ".so", ".dll", ".exe", ".p12", ".pfx", ".zip", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".whl"}
ASSET_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".pdf"}
# Assets that ship in the repository. Each digest pins the bytes the rights
# review covers, so adding or editing an asset fails offline until both this
# table and the recorded review name it.
PINNED_ASSETS = {
    "docs/assets/emoji-cry.svg":
        "d0333b5cb416ad6545055766fc8128566874ab5ead272e5a691a24704048f077",
    "docs/assets/logo.svg":
        "8a0e29cff18a957a20f01d11d3b93738e01ada093e8286b60962068fa9d3aa22",
    "docs/assets/chomper-weiqu-cover.png":
        "5bbfb77b4c2a26004879c1e1fbb76f6c6d98819f25e6027fe2a257c078a49071",
}
EXTERNAL_REFERENCE = re.compile(r"<image|<script|<use|\bhref\s*=|url\s*\(\s*['\"]?(?:https?:)?//", re.I)
# README.md links to `data/` as the raw snapshot directory; the docs site does
# not stage raw snapshot JSON files.
ALLOWED_UNSTAGED_DIR_LINKS = frozenset({"data"})
# Text whose raw bytes are pinned by a SHA-256 constant at runtime. These files
# must be immune to Git's checkout line-ending conversion.
PINNED_CHECKOUT_FILES = ("cli/xhh_sdk/api_catalog.json",)


def files(root):
    if (root / ".git").exists():
        result = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                                capture_output=True, check=True)
        names = result.stdout.decode("utf-8").split("\x00")
        return sorted({root / name for name in names if name and (root / name).is_file()})
    return sorted(p for p in root.rglob("*") if p.is_file() and not set(p.relative_to(root).parts) & IGNORED and not any(part.endswith(".egg-info") for part in p.relative_to(root).parts))


def scan_files(root):
    errors = []
    absolute = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]|/(?:Users|home)/[A-Za-z0-9_.-]+/")
    secret = re.compile(r'''["']?(?:pkey|user_pkey|api_key|access_token|refresh_token|password)["']?\s*[:=]\s*["']([^"'\n]{16,})["']''', re.I)
    for path in files(root):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink() or root.resolve() not in path.resolve().parents:
            errors.append(f"symlink or external file dependency: {relative}")
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            if path.suffix.lower() not in ASSET_SUFFIXES:
                errors.append(f"binary or credential container: {relative}")
                continue
            pinned = PINNED_ASSETS.get(relative)
            raw = path.read_bytes()
            if pinned is None:
                errors.append(f"unreviewed asset: {relative} (pin it in PINNED_ASSETS and record it in the rights review)")
                continue
            if hashlib.sha256(raw).hexdigest() != pinned:
                errors.append(f"asset digest drift: {relative}")
                continue
            if path.suffix.lower() == ".svg":
                text = raw.decode("utf-8", errors="replace")
                if EXTERNAL_REFERENCE.search(text):
                    errors.append(f"asset loads external content: {relative}")
            continue
        raw = path.read_bytes()
        if b"\x00" in raw:
            errors.append(f"binary content: {relative}")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"non-UTF-8 file: {relative}")
            continue
        checked_text = text
        if relative == "cli/tests/test_login.py":
            checked_text = checked_text.replace("C:" + "/browser.exe", "INVALID_BROWSER_PATH_FIXTURE")
        if absolute.search(checked_text):
            errors.append(f"absolute host path: {relative}")
        if ("-----BEGIN " + "PRIVATE KEY-----") in text or re.search(r"gh[pousr]_[A-Za-z0-9]{30,}", text):
            errors.append(f"credential pattern: {relative}")
        if path.suffix == ".json":
            try:
                parsed = json.loads(text)
                pending = [parsed]
                while pending:
                    value = pending.pop()
                    if isinstance(value, dict):
                        if "account_alias" in value:
                            errors.append(f"private account alias field: {relative}")
                            break
                        pending.extend(value.values())
                    elif isinstance(value, list):
                        pending.extend(value)
            except ValueError:
                errors.append(f"invalid JSON: {relative}")
        for match in secret.finditer(text):
            value = match.group(1)
            synthetic_fixture = relative.startswith("cli/tests/") and value.startswith(("synthetic-", "test-only-", "stale-test-"))
            if not synthetic_fixture and not any(marker in value.lower() for marker in ("placeholder", "example", "redacted", "<", "os.environ", "getenv", "required")):
                errors.append(f"possible credential literal: {relative}")
    tracked = {path.relative_to(root).as_posix() for path in files(root)}
    for relative in sorted(set(PINNED_ASSETS) - tracked):
        errors.append(f"pinned asset is not in the repository: {relative}")
    return errors


def anchors(text):
    values = set(re.findall(r'<a\s+id="([^"]+)"', text))
    for heading in re.findall(r"^#{1,6}\s+(.+)$", text, re.M):
        values.add(re.sub(r"[^\w\-\s]", "", heading.lower()).strip().replace(" ", "-"))
    return values


def check_links(root):
    errors = []
    resolved_root = root.resolve()
    for path in (p for p in files(root) if p.suffix == ".md"):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        for destination in re.findall(r"\[[^\]]*\]\(([^\s)]+)(?:\s+[^)]*)?\)", text):
            url = urlsplit(destination.strip("<>"))
            if url.scheme or destination.startswith("//"):
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path.resolve()
            if target != resolved_root and resolved_root not in target.parents:
                errors.append(f"link leaves project: {path.relative_to(root)} -> {destination}")
                continue
            if not target.exists():
                errors.append(f"broken link: {path.relative_to(root)} -> {destination}")
            elif url.fragment and target.is_file() and target.suffix == ".md" and unquote(url.fragment) not in anchors(target.read_text(encoding="utf-8")):
                errors.append(f"broken anchor: {path.relative_to(root)} -> {destination}")
    return errors


def check_reference(root):
    spec = importlib.util.spec_from_file_location("reference", ROOT / "scripts" / "generate_reference.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    try:
        data = generator.load_data(root)
    except (ValueError, OSError) as exc:
        return [str(exc)]
    errors = []
    expected = generator.render(data)
    for relative, content in expected.items():
        path = root / relative
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            errors.append(f"generated file drift: {relative}")
    for path in (root / "docs").rglob("*.md"):
        if re.fullmatch(r"[a-f0-9]{16}\.md", path.name) and path.relative_to(root).as_posix() not in expected:
            errors.append(f"orphan generated endpoint: {path.relative_to(root)}")
    catalog_path = root / "cli" / "xhh_sdk" / "api_catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for collection in ("routes", "group_routes", "review_required"):
            published = {x["path"] for x in data["interfaces"] if x["collection"] == collection}
            cli_paths = {x["route"] for x in catalog[collection]}
            if published != cli_paths:
                errors.append(f"CLI/reference path drift: {collection}")
    routes_path = root / "cli" / "xhh_sdk" / "routes.py"
    if routes_path.exists():
        tree = ast.parse(routes_path.read_text(encoding="utf-8"))
        runtime = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "VERIFIED_READ_ROUTES" for t in node.targets):
                runtime = set(ast.literal_eval(node.value))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "VERIFIED_READ_ROUTES":
                runtime = set(ast.literal_eval(node.value))
        expected_routes = {x["path"] for x in data["interfaces"] if x["generic_call_allowed"]}
        if runtime != expected_routes:
            errors.append("CLI runtime/reference generic allowlist drift")
    return errors


def _mkdocs_nav_paths(text):
    paths = []
    in_nav = False
    for line in text.splitlines():
        if re.match(r"^nav\s*:", line):
            in_nav = True
            continue
        if in_nav:
            if line and not line[0].isspace() and not line.lstrip().startswith("#"):
                break
            match = re.match(r"""^\s*-\s*(?:[^:#]+:\s*)?['"]?([A-Za-z0-9_./-]+\.md)['"]?\s*(?:#.*)?$""", line)
            if match:
                paths.append(match.group(1))
    return paths


def _workflow_push_paths(text):
    patterns = []
    lines = text.splitlines()
    push_indent = None
    paths_indent = None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if paths_indent is not None:
            if indent <= paths_indent:
                paths_indent = None
            else:
                match = re.match(r"""^-\s*['"]?([^'"#]+?)['"]?\s*(?:#.*)?$""", stripped)
                if match:
                    patterns.append(match.group(1).strip())
                continue
        if push_indent is not None and indent <= push_indent:
            push_indent = None
        if push_indent is None and re.match(r"^push\s*:", stripped):
            push_indent = indent
        elif push_indent is not None and re.match(r"^paths\s*:", stripped):
            paths_indent = indent
    return patterns


def _matches_workflow_path(relative, patterns):
    for pattern in patterns:
        if pattern == relative:
            return True
        if pattern.endswith("/**") and relative.startswith(pattern[:-2]):
            return True
    return False


def check_docs_site(root, *, extra_sources=None):
    builder_path = root / "scripts" / "build_docs_site.py"
    if not builder_path.is_file():
        builder_path = ROOT / "scripts" / "build_docs_site.py"
    spec = importlib.util.spec_from_file_location("build_docs_site", builder_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load docs-site builder: {builder_path}")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    sources = tuple(extra_sources) if extra_sources is not None else tuple(builder.EXTRA_SOURCES)

    errors = []
    resolved_root = root.resolve()
    staged_files = set()
    for relative in ("README.md", *sources):
        if (root / relative).is_file():
            staged_files.add(relative)
        else:
            errors.append(f"missing docs-site source: {relative}")
    for path in files(root):
        relative = path.relative_to(root).as_posix()
        if relative.startswith("docs/"):
            staged_files.add(relative)
            if relative.startswith("docs/assets/"):
                staged_files.add("assets/" + relative.removeprefix("docs/assets/"))

    for relative in sorted(staged_files):
        if not relative.endswith(".md"):
            continue
        path = root / relative
        if not path.is_file():
            continue
        text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
        for destination in re.findall(r"\[[^\]]*\]\(([^\s)]+)(?:\s+[^)]*)?\)", text):
            url = urlsplit(destination.strip("<>"))
            if url.scheme or destination.startswith("//"):
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path.resolve()
            if target != resolved_root and resolved_root not in target.parents:
                errors.append(f"docs-site link leaves project: {relative} -> {destination}")
                continue
            target_rel = target.relative_to(resolved_root).as_posix()
            if target.is_dir():
                if target_rel in ALLOWED_UNSTAGED_DIR_LINKS:
                    continue
                if not any(item.startswith(target_rel + "/") for item in staged_files):
                    errors.append(f"unstaged docs-site directory link: {relative} -> {destination}")
                continue
            if target_rel not in staged_files:
                errors.append(f"unstaged docs-site link: {relative} -> {destination} (missing {target_rel})")
            elif url.fragment and target.is_file() and target.suffix == ".md" and unquote(url.fragment) not in anchors(target.read_text(encoding="utf-8")):
                errors.append(f"broken docs-site anchor: {relative} -> {destination}")

    mkdocs_path = root / "mkdocs.yml"
    if mkdocs_path.is_file():
        for nav_path in _mkdocs_nav_paths(mkdocs_path.read_text(encoding="utf-8")):
            if nav_path not in staged_files:
                errors.append(f"unstaged mkdocs nav entry: {nav_path}")

    workflow_path = root / ".github" / "workflows" / "docs-site.yml"
    if workflow_path.is_file():
        patterns = _workflow_push_paths(workflow_path.read_text(encoding="utf-8"))
        for relative in ("README.md", *sources):
            if not _matches_workflow_path(relative, patterns):
                errors.append(f"docs-site workflow trigger missing staged source: {relative}")
    return errors


def check_pinned_checkout(root):
    """Pinned raw bytes must survive Git's checkout line-ending conversion.

    ``routes.check_snapshot()`` hashes the catalog file's bytes directly. A
    Windows checkout with core.autocrlf enabled rewrites LF to CRLF unless
    .gitattributes disables conversion, so check the bytes Git actually checks
    out under that setting.
    """
    if not (root / ".git").exists():
        return []
    routes_path = root / "cli" / "xhh_sdk" / "routes.py"
    if not routes_path.is_file():
        return []
    tree = ast.parse(routes_path.read_text(encoding="utf-8"))
    expected = None
    for node in tree.body:
        if (isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "CATALOG_SHA256"
                        for target in node.targets)):
            expected = ast.literal_eval(node.value)
    if expected is None:
        return ["pinned digest constant missing: cli/xhh_sdk/routes.py CATALOG_SHA256"]
    errors = []
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory).as_posix().rstrip("/") + "/"
        result = subprocess.run(
            ["git", "-C", str(root), "-c", "core.autocrlf=true", "checkout-index",
             "--prefix", prefix, "--", *PINNED_CHECKOUT_FILES],
            capture_output=True, text=True)
        if result.returncode != 0:
            return [f"pinned checkout check failed: {result.stderr.strip() or result.returncode}"]
        for relative in PINNED_CHECKOUT_FILES:
            target = Path(directory) / relative
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                errors.append(f"checkout rewrites pinned bytes: {relative} (missing -text rule in .gitattributes)")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    errors = (scan_files(args.root) + check_links(args.root) + check_docs_site(args.root)
              + check_reference(args.root) + check_pinned_checkout(args.root))
    for error in errors:
        print(error)
    if errors:
        print(f"FAIL: {len(errors)} repository checks")
        return 1
    print("PASS: reference counts, generated files, CLI path parity, Markdown links, docs-site staging, privacy checks, and pinned assets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
