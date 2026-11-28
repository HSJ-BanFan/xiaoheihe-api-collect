# 账号隔离与配置

按[技能入口](../SKILL.md)清环境，复用 `cli/tests/conftest.py` 的测试专属临时目录。`cli/xhh_sdk/accounts.py` 的 `AccountStore` 使用 Windows DPAPI，非 Windows 没有明文降级。账号测试的合成会话不能进入真实账号库。

## 基本复测

在 `cli/` 运行：

```console
python -B -m pytest tests/test_accounts.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-accounts" -q
```

检查临时账号加密读回、公开输出脱敏、别名合法性与大小写冲突、身份绑定、账号配置隔离、注销保留配置和修订冲突。`cli/xhh_sdk/config.py` 另验证协议值、非空字段、非法字符、数字身份、HTTPS 与 timeout 范围。

Windows 上该组使用真实 DPAPI 配合合成临时数据。其他平台的 DPAPI skip 是环境边界，报告为跳过，不能称为已验证加密。

## 按需扩展

需要 CLI 账号选择或协议配置证据时运行：

```console
python -B -m pytest tests/test_account_cli.py tests/test_web_account_cli.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-account-cli" -q
```

`test_account_cli.py` 核对显式账号选择、无环境凭据回退、本地配置与模拟身份结果。`test_web_account_cli.py` 核对协议持久化、调用级覆盖、登录候选验证后原子替换和失败保留旧会话。测试中的登录与在线状态由替身提供，不能解释为真实登录成功。

## 负向边界

`cli/tests/conftest.py` 在任何 AccountStore 构造之前检查路径。测试专属 `tmp_path` 外的目录直接失败。保留该检查，禁止把真实账号目录传入测试。

基本矩阵的无选择器 Web offline doctor 应输出 `account_checked=false`。真实 `account` CLI 操作不属于本页复测步骤，测试通过也不授权访问或迁移账号。
