# 离线目录查阅

在[技能入口](../SKILL.md)的无凭据环境中运行。`cli/xhh_sdk/cli.py` 的 catalog 分支调用 `cli/xhh_sdk/catalog.py`，从包内 `api_catalog.json` 检索，不加载账号或签名器。

## 复测

在 `cli/` 运行基本命令：

```console
python -B -m xhh_sdk.cli --help
python -B -m xhh_sdk.cli catalog --search /account/info --json
python -B -m pytest tests/test_catalog_data.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-catalog" -q
```

确认 help 列出 catalog，JSON 中 `routes` 包含 `/account/info`，方法为 GET，用途为账号概览。`--search` 在记录的 JSON 文本中匹配，不能把搜索结果数解释为精确路径数。

需要精确查询或错误控制时运行：

```console
python -B -m xhh_sdk.cli catalog --route /account/info --json
python -B -m xhh_sdk.cli catalog --route /synthetic-sa05-missing-route --json
```

精确查询退出码应为 0。不存在路径退出码应为 2，并输出 `route not found in catalog`，不尝试联网。

## 证据边界

`test_catalog_data.py` 核对目录与运行时白名单、待复核方法冲突、群路由独立门禁、CLI parser 清单及既存来源。目录可能包含 `live_retested=true`，这是快照内既存记录，不代表本次查阅重新验证平台。

catalog 不调用接口。目录列出的 `call`、投稿或账号命令是产品契约参考，不属于本页执行步骤。通用白名单、具名操作和待复核条目保持各自门禁。
