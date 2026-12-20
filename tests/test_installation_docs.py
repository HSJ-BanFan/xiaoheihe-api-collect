"""The landing page separates unpublished candidates from accepted downloads."""
import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_landing_page_links_accepted_kit_and_names_unpublished_candidate():
    source = ROOT / "skill-kit/xiaoheihe-publisher/scripts/xhh_cli.py"
    definitions = ast.parse(source.read_text(encoding="utf-8"))
    version = next(ast.literal_eval(node.value) for node in definitions.body
                   if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "KIT_VERSION"
                           for target in node.targets))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"当前未发布候选是 `xhh-publisher-kit {version}`" in readme
    assert "live acceptance 未完成" in readme
    assert "releases/tag/skill-kit-v0.3.0rc1" in readme
    assert f"releases/tag/skill-kit-v{version}" not in readme
    assert "python KIT/scripts/xhh_setup.py --apk USER.apk --install-java --confirm" in readme
    assert "docs/skill-kit.md" in readme
