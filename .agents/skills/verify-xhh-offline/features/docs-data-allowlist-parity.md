# 文档、数据与白名单一致性

按[技能入口](../SKILL.md)保存原始字节与提交证据。`data/interfaces.json` 是公开参考输入，`cli/xhh_sdk/api_catalog.json` 是脱敏 CLI 快照，两者范围不同。`scripts/check_repo.py` 核对数据、参考页与运行时白名单的关系。

## 复测

在仓库根运行：

```console
python -B scripts/generate_reference.py --check
python -B scripts/check_repo.py
python -B -m pytest tests/test_reference.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-ref" -q
python -B cli/scripts/verify_snapshot.py
```

`--check` 比较应生成的参考页而不写页。仓库扫描检查链接、隐私、素材摘要和白名单一致性。快照检查返回 `routes`、`catalog_sha256`、`routes_sha256` 与 `scope=offline_snapshot_integrity_only`。SA-05 基线的白名单为 243 条。

确认新增文档的相对链接与 fragment 都能通过扫描。`docs/agents/` 引用 `.agents/` 使用行内代码路径，以免站点暂存缺少目标。新增文件名不能匹配自动生成页的 16 位小写十六进制名称。

## 负向控制

`tests/test_reference.py` 的以下测试使用临时或深复制的合成输入：

- `test_unexpected_private_field_is_rejected`、`test_nested_private_alias_is_detected` 拒绝私有字段。
- `test_review_cannot_be_generic_callable` 拒绝把待复核条目加入通用调用范围。
- `test_missing_reference_page_is_detected` 拒绝缺失目标链接。
- `test_binary_payload_is_detected`、`test_absolute_dependency_is_detected`、`test_credential_assignment_is_detected` 检出二进制、宿主路径与凭据赋值。
- `AssetRuleTests` 拒绝未登记素材、摘要漂移与加载远端资源的 SVG。

这些测试通过说明检测器识别了各自负向输入。它们不能替代新增文件的真实全仓扫描。

## LF 与范围

`cli/xhh_sdk/routes.py` 的 `check_snapshot()` 对目录原始字节及排序后的精确路由计算 SHA-256。CRLF 检出可能造成目录摘要漂移，先恢复 canonical LF，再运行原检查。保留源码摘要，不能修改摘要、快照或生成页来绕过失败。

站点暂存的仓外路径限制按技能入口处理。仓库扫描通过不等于完整 MkDocs 构建、Pages 部署或发布包验收。
