# 领域与证据口径

本仓是社区维护的非官方小黑盒接口静态参考、脱敏快照与本地 Python CLI。它不是 `alma-skill-xiaoheihe-community-ops` 独立 Fork 的上游同步依赖。两个仓库的修改、版本和验收分别复核。

## 事实源与调用边界

| 概念 | 事实源 | 含义 |
| --- | --- | --- |
| 公开参考记录 | `data/interfaces.json` | 生成接口页的脱敏输入，包含路径、参数线索与证据摘要 |
| 生成参考页 | `scripts/generate_reference.py`、[参考目录](../README.md) | 从公开输入重建的文档，不能直接编辑生成页 |
| CLI 目录 | `cli/xhh_sdk/api_catalog.json`、`cli/xhh_sdk/catalog.py` | 离线检索索引，同时保留历史探测与具名命令信息 |
| 通用 GET 白名单 | `cli/xhh_sdk/routes.py` 的 `VERIFIED_READ_ROUTES` | 通用 `call` 接受的精确路径集合，另有危险路径排除集合 |
| 待复核路由 | 目录中的 `review_required` | 方法冲突或疑似副作用尚未解决，不因历史成功转为可调用 |
| 投稿载荷 | `cli/xhh_sdk/payload.py` 的 `Post.build()` | 构造表单字典，本地构造不代表服务端已接收 |
| 模拟回执 | `cli/tests/test_protocol_dispatch.py` | 替换传输后的响应验证，不能证明真实投稿或公开可见性 |

[接口目录范围](../research/api-inventory.md)记录当前数据范围。参考记录数、通用白名单数、群路由数和 CLI 命令数是不同集合。白名单的 SHA-256 约束包内原始字节与路由集合，不证明平台授权、无副作用或当前可用性。

## 证据等级

沿用[证据与验证口径](../evidence.md)。

| 口径 | 可记录的结论 | 保留的缺口 |
| --- | --- | --- |
| Observed / `code_observed` | 指定源码中的结构、字段或调用代码 | 服务端当前是否接受 |
| Inferred | 根据命名、目录或用途作出的推断 | 方法、必填性与业务效果 |
| Unverified | 尚无独立验收的事实 | 原样保留未知项 |
| `latest_saved_*`、历史 `ok`、目录内 `live_probe` | 有来源和日期的既存记录 | 本次离线执行没有重新联网验证 |
| 当前离线运行 | 冻结提交上某条命令的输出与退出码 | 线上身份、真实写入、读回与公开可见性 |

公开证据 ID 指向输入登记与摘要。它不替代可复跑的命令，也不构成虚构研究链接。原始响应、账号数据和设备实值按[贡献指南](../../CONTRIBUTING.md)及[安全说明](../../SECURITY.md)处理。

## 协议与账号

`cli/xhh_sdk/config.py` 中的 `protocol_mode` 区分 App 与 Web。CLI 的 `--protocol app|web` 覆盖仅作用于本次调用。旧配置默认 App，鉴权失败不授权跨协议重试。

`cli/xhh_sdk/accounts.py` 中的 `AccountStore` 使用当前 Windows 用户的 DPAPI。合成账号测试只能使用测试专属临时目录。真实账号库不属于离线验证输入。[CLI 说明](../../cli/README.md)描述产品使用入口。

## 协作入口与剩余缺口

问题流程见[Issue 协作](issue-tracker.md)，任务状态见[分诊标签](triage-labels.md)。需要离线复测时读取 `.agents/skills/verify-xhh-offline/SKILL.md`，按其中的功能索引选择证据。

根 `AGENTS.md` 当前缺失。SA-05 常设禁令禁止创建或修改该文件，此缺口明确保留。这里的局部协作入口不代表全仓工作流已完全补齐。
