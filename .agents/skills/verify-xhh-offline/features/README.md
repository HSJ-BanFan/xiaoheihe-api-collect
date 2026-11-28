# 离线功能索引

先按[技能入口](../SKILL.md)准备冻结提交、LF 字节、无凭据环境与仓外证据。各页只补充该功能的观察点，所有执行继续使用入口中的隔离契约。

| 功能 | 对应源码 | 基本矩阵证据 | 按需扩展 |
| --- | --- | --- | --- |
| [离线目录查阅](offline-catalog-query.md) | `cli/xhh_sdk/catalog.py`、`cli/xhh_sdk/cli.py` | catalog JSON、`cli/tests/test_catalog_data.py` | 精确路径查询与不存在路径 |
| [文档、数据与白名单一致性](docs-data-allowlist-parity.md) | `scripts/generate_reference.py`、`scripts/check_repo.py`、`cli/xhh_sdk/routes.py` | 生成检查、仓库扫描、快照、`tests/test_reference.py` | 新增链接与 LF blob 复核 |
| [账号隔离与配置](account-isolation-and-config.md) | `cli/xhh_sdk/accounts.py`、`cli/xhh_sdk/config.py` | `cli/tests/test_accounts.py` | `test_account_cli.py`、`test_web_account_cli.py` |
| [协议与 Web 签名](protocol-and-web-signing.md) | `cli/xhh_sdk/cli.py`、`cli/xhh_sdk/transport.py`、`cli/xhh_sdk/web_signer.py` | Web offline doctor、`test_protocol_dispatch.py`、`test_web_signer.py` | Web doctor 的禁止导入与执行断言 |
| [投稿载荷与模拟回执](creation-payload-and-receipts.md) | `cli/xhh_sdk/payload.py`、`cli/xhh_sdk/client.py` | `test_offline.py`、`test_protocol_dispatch.py` | `test_creation_payload.py` |

表中省略 `cli/tests/` 前缀的测试名均位于该目录。扩展测试不是基本矩阵自动包含的覆盖，报告要分别列明实际运行结果。

成功标准是本次冻结提交的实际输出满足对应断言，负向输入被拒绝。目录历史记录、模拟传输、离线签名向量与测试通过都不能替代真实平台验收。
