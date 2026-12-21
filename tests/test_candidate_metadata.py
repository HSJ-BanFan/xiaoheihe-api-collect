"""Current candidate identity must remain separate from accepted tag bytes."""
import ast
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED_VERSION = "0.6.0rc1"
ACCEPTED_WHEEL_SHA256 = "25f00914b3add7cd0ac66a34e10cbed1ea133ea9ee365194b764d3136d8bcf16"


def candidate():
    project = (ROOT / "cli/pyproject.toml").read_text(encoding="utf-8")
    return re.search(r'^version = "([^"]+)"$', project, re.MULTILINE).group(1)


def assignments(path):
    return {node.targets[0].id: ast.literal_eval(node.value)
            for node in ast.parse(path.read_text(encoding="utf-8")).body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Constant)}


def test_candidate_is_distinct_from_accepted_tag_wheel():
    version = candidate()
    kit = assignments(ROOT / "skill-kit/xiaoheihe-publisher/scripts/xhh_cli.py")
    assert version != ACCEPTED_VERSION, "post-tag bytes reuse the accepted wheel version"
    assert re.fullmatch(r"0\.6\.0rc\d+", version)
    assert int(version.rsplit("rc", 1)[1]) > 1
    assert assignments(ROOT / "cli/xhh_sdk/__init__.py")["__version__"] == version
    assert kit["CLI_VERSION"] == version
    assert kit["KIT_VERSION"] != "0.3.0rc1"
    assert kit["WHEEL_SHA256"] != ACCEPTED_WHEEL_SHA256


def test_editable_lock_entry_matches_candidate_version():
    lock = (ROOT / "cli/uv.lock").read_text(encoding="utf-8")
    packages = [block for block in lock.split("[[package]]")[1:]
                if re.search(r'^name = "xhh-sdk"$', block, re.MULTILINE)]
    assert len(packages) == 1
    package = packages[0]
    assert re.search(r'^source = \{ editable = "\." \}$', package, re.MULTILINE)
    locked_version = re.search(r'^version = "([^"]+)"$', package, re.MULTILINE).group(1)
    assert locked_version == candidate(), "editable lock entry names another candidate"


@pytest.mark.parametrize("path,template", [
    ("README.md", "CLI-{version}-informational.svg"),
    ("docs/first-release-gate.md", "当前 Python CLI 候选版为 `{version}`"),
    ("cli/README.md", "Current candidate: `{version}`"),
    ("cli/RELEASE.md", "Current candidate: `{version}`"),
])
def test_current_candidate_labels_match_distribution(path, template):
    assert template.format(version=candidate()) in (ROOT / path).read_text(encoding="utf-8")


def test_acceptance_history_does_not_cover_current_candidate():
    report = (ROOT / "docs/skill-kit-acceptance.md").read_text(encoding="utf-8")
    current, history = report.split("## 0.3.0rc1 Web 预发布验收", 1)
    assert f"`xhh-sdk {candidate()}`" in current
    assert "live acceptance 未完成" in current
    assert "ready-for-human" in current
    assert f"`xhh_sdk-{ACCEPTED_VERSION}-py3-none-any.whl` | `{ACCEPTED_WHEEL_SHA256}`" in history
    assert "CLI 721 项、仓库/kit 142 项；独立安装检查 24 项通过" in history
