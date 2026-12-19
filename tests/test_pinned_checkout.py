"""Byte-pinned snapshot text must survive Windows-style EOL checkout."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def load_checker():
    spec = importlib.util.spec_from_file_location("check_repo", ROOT / "scripts" / "check_repo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_mini_repo(root: Path) -> None:
    (root / "cli" / "xhh_sdk").mkdir(parents=True)
    catalog = b'{"routes": []}\n'
    (root / "cli" / "xhh_sdk" / "api_catalog.json").write_bytes(catalog)
    digest = hashlib.sha256(catalog).hexdigest()
    (root / "cli" / "xhh_sdk" / "routes.py").write_text(
        f'CATALOG_SHA256 = "{digest}"\n', encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)


def test_shipped_checkout_keeps_pinned_catalog_bytes():
    assert load_checker().check_pinned_checkout(ROOT) == []


def test_missing_attribute_is_rejected_and_text_rule_fixes_it(tmp_path):
    checker = load_checker()
    repo = tmp_path / "repo"
    make_mini_repo(repo)
    subprocess.run(["git", "-C", str(repo), "add", "cli"], check=True)

    errors = checker.check_pinned_checkout(repo)
    assert any("checkout rewrites pinned bytes" in error
               and "cli/xhh_sdk/api_catalog.json" in error for error in errors)

    (repo / ".gitattributes").write_text("cli/xhh_sdk/api_catalog.json -text\n", encoding="utf-8")
    assert checker.check_pinned_checkout(repo) == []
