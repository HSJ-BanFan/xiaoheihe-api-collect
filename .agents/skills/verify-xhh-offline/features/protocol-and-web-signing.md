# 协议与 Web 签名

按[技能入口](../SKILL.md)运行。`cli/xhh_sdk/config.py` 默认 App，`cli/xhh_sdk/cli.py` 接受显式 `--protocol app|web`，`cli/xhh_sdk/transport.py` 分派请求。Web 算法在 `cli/xhh_sdk/web_signer.py` 内使用 Python 标准库。

## 复测

在 `cli/` 运行：

```console
python -B -m xhh_sdk.cli --protocol web doctor --offline
python -B -m pytest tests/test_protocol_dispatch.py tests/test_web_signer.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-protocol" -q
```

无账号选择器 doctor 应输出 `account_checked=false`、`signer_executed=false`、`signer_ready=true`、`java_required=false` 和 `signer_kind=python-web`。这里的 ready 只检查函数可调用。

`test_protocol_dispatch.py` 使用模拟传输核对请求方法、App/Web 分派、鉴权失败不跨协议重试、创建回执形状和合法 ID。`test_web_signer.py` 核对固定 path、timestamp、nonce 的算法向量，以及 nonce 格式。

`sign_web_request()` 返回 `_time`、`nonce`、`hkey`、`_rnd` 和 `version`。四个签名字段与版本字段合计五个键。固定向量通过说明本地算法符合测试输入，不证明平台当前接受新请求。

## 按需强化 doctor 断言

```console
python -B -m pytest tests/test_web_account_cli.py -k test_web_offline_doctor_never_discovers_java_imports_bundle_or_executes_signer -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-web-doctor" -q
```

该测试将 Java 发现、App bundle 导入与 Web 签名执行替换为失败陷阱。通过时说明 offline doctor 未触发这些操作。读取实际收集结果，确认选择器没有筛成零测试。

线上 doctor、verify、登录和签名器安装不属于本页。App Java signer 的构建、打包与真实运行需要独立验收。
