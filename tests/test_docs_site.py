"""Regression checks for MkDocs site staging, link completeness, and triggers."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_mini_repo(root: Path, *, extra_sources: tuple[str, ...] = ("NOTICE.md",)) -> None:
    (root / "docs" / "assets").mkdir(parents=True)
    (root / "docs" / "assets" / "logo.svg").write_text("<svg/>", encoding="utf-8")
    (root / "docs" / "README.md").write_text("# Docs\n\n[Notice](../NOTICE.md)\n", encoding="utf-8")
    (root / "README.md").write_text("# Home\n\n[Docs](docs/README.md)\n[Data](data/)\n", encoding="utf-8")
    (root / "data").mkdir()
    (root / "data" / "interfaces.json").write_text("{}", encoding="utf-8")
    for relative in extra_sources:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"# {relative}\n", encoding="utf-8")
    (root / "mkdocs.yml").write_text("nav:\n  - Home: README.md\n  - Docs: docs/README.md\n  - Notice: NOTICE.md\n", encoding="utf-8")
    wf = root / ".github" / "workflows"
    wf.mkdir(parents=True)
    paths_yaml = "\n".join(f"      - '{item}'" for item in ("docs/**", "README.md", *extra_sources))
    (wf / "docs-site.yml").write_text(
        f"name: Docs site\non:\n  push:\n    branches: [main]\n    paths:\n{paths_yaml}\n",
        encoding="utf-8",
    )


def test_shipped_docs_site_staging_links_nav_and_triggers_are_complete():
    checker = load_script("check_repo")
    assert checker.check_docs_site(ROOT) == []


def test_prepare_stages_resolvable_links_and_blocks_outside_target(tmp_path, monkeypatch):
    builder = load_script("build_docs_site")
    checker = load_script("check_repo")
    repo = tmp_path / "repo"
    make_mini_repo(repo, extra_sources=("NOTICE.md", "signer/THIRD-PARTY.md"))
    (repo / "NOTICE.md").write_text("[Third Party](signer/THIRD-PARTY.md)\n", encoding="utf-8")
    (repo / "README.md").write_text("# Home\n\n[Docs](docs/README.md)\n", encoding="utf-8")
    monkeypatch.setattr(builder, "ROOT", repo)
    monkeypatch.setattr(builder, "EXTRA_SOURCES", ("NOTICE.md", "signer/THIRD-PARTY.md"))

    stage = repo / "site-src"
    result = builder.prepare(stage)
    assert (stage / "signer" / "THIRD-PARTY.md").is_file()
    assert (stage / "assets" / "logo.svg").is_file()
    assert "signer/THIRD-PARTY.md" in result["copied"]
    assert checker.check_links(stage) == []

    with pytest.raises(SystemExit, match="refusing to write outside the repository"):
        builder.prepare(tmp_path / "outside-stage")


def test_unstaged_markdown_link_is_rejected(tmp_path):
    checker = load_script("check_repo")
    make_mini_repo(tmp_path)
    (tmp_path / "signer").mkdir()
    (tmp_path / "signer" / "THIRD-PARTY.md").write_text("# Third Party\n", encoding="utf-8")
    (tmp_path / "NOTICE.md").write_text("[Third Party](signer/THIRD-PARTY.md)\n", encoding="utf-8")

    errors = checker.check_docs_site(tmp_path, extra_sources=("NOTICE.md",))
    assert any("unstaged docs-site link" in error and "signer/THIRD-PARTY.md" in error for error in errors)


def test_readme_data_dir_link_is_allowed_while_unknown_unstaged_dir_fails(tmp_path):
    checker = load_script("check_repo")
    make_mini_repo(tmp_path)
    assert checker.check_docs_site(tmp_path, extra_sources=("NOTICE.md",)) == []

    (tmp_path / "scripts").mkdir()
    (tmp_path / "README.md").write_text("# Home\n\n[Scripts](scripts/)\n", encoding="utf-8")
    errors = checker.check_docs_site(tmp_path, extra_sources=("NOTICE.md",))
    assert any("unstaged docs-site directory link" in error and "scripts/" in error for error in errors)


def test_missing_mkdocs_nav_entry_is_rejected(tmp_path):
    checker = load_script("check_repo")
    make_mini_repo(tmp_path)
    (tmp_path / "mkdocs.yml").write_text(
        "nav:\n  - Home: README.md\n  - Missing: signer/THIRD-PARTY.md\n",
        encoding="utf-8",
    )
    errors = checker.check_docs_site(tmp_path, extra_sources=("NOTICE.md",))
    assert any("unstaged mkdocs nav entry: signer/THIRD-PARTY.md" in error for error in errors)


def test_docs_site_workflow_missing_extra_source_trigger_is_rejected(tmp_path):
    checker = load_script("check_repo")
    make_mini_repo(tmp_path, extra_sources=("NOTICE.md", "LICENSE"))
    (tmp_path / ".github" / "workflows" / "docs-site.yml").write_text(
        "name: Docs site\non:\n  push:\n    branches: [main]\n    paths:\n      - 'docs/**'\n      - 'README.md'\n      - 'NOTICE.md'\n",
        encoding="utf-8",
    )
    errors = checker.check_docs_site(tmp_path, extra_sources=("NOTICE.md", "LICENSE"))
    assert any("docs-site workflow trigger missing staged source: LICENSE" in error for error in errors)
