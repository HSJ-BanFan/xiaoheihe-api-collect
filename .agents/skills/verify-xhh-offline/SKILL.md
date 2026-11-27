---
name: verify-xhh-offline
description: 在 xiaoheihe-api-collect 中复测离线参考生成、快照、目录、账号隔离和 App/Web 合成行为，保存冻结提交的本地验证证据。
---

# 验证小黑盒离线工作流

在指定提交上运行已有离线入口，交付可重跑的命令、退出码与仓外日志。本仓不是 `alma-skill-xiaoheihe-community-ops` 独立 Fork 的上游同步依赖。

## Launch

1. 读取任务允许路径与禁止范围。记录 `git rev-parse HEAD origin/main`、`git status --porcelain=v1`、Python 和 pytest 版本。基线变动要报告。
2. 选择自己新建的仓外证据目录，以 `<EXTERNAL_TEMP>` 表示。解析实际路径并确认不在仓库内。把临时文件、缓存、venv 和 pytest basetemp 都放在该目录下。
3. 清除全部 `XHH_*` 与 `PYTHONPATH` 环境变量。选择仓外隔离 Python 3.10+ 解释器，按 CI 固定 `pytest==9.1.1`。优先从缓存准备依赖，缺失时报告环境阻塞。不得污染全局 Python 或用 unittest 代替 CLI pytest 声称通过。
4. 从[功能索引](features/README.md)选取对应页面。下面的基本矩阵每项都运行，功能页的扩展测试按任务需要运行并分别记录。

PowerShell 环境准备示例中，先将占位值替换为已经核实的仓外目录：

```powershell
$ExternalTemp = '<EXTERNAL_TEMP>'
Get-ChildItem Env: | Where-Object {
    $_.Name -like 'XHH_*' -or $_.Name -eq 'PYTHONPATH'
} | ForEach-Object { Remove-Item -LiteralPath ('Env:' + $_.Name) }
$env:TEMP = $ExternalTemp
$env:TMP = $ExternalTemp
$env:TMPDIR = $ExternalTemp
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
```

仓外 venv 可使用现有 `uv` 准备。以下 Windows 示例完成后，将该 venv 的解释器选为后续命令中的 `python`，并记录实际解释器路径到仓外报告：

```console
uv venv --python 3.12 "<EXTERNAL_TEMP>/venv"
uv pip install --offline --python "<EXTERNAL_TEMP>/venv/Scripts/python.exe" pytest==9.1.1
python -B --version
python -B -m pytest --version
```

## Doctor

1. 运行 `git config --show-origin --get core.autocrlf`。检查 `cli/xhh_sdk/api_catalog.json` 和任务新增文本的实际原始字节，不能只看 Git 配置。
2. 如果独立检出尚未施工、工作区干净且发现 CRLF，按该任务授权设置局部 `core.autocrlf=false`，再重新检出 canonical LF。可用 `git config core.autocrlf false` 和 `git checkout -- .`。重检实际字节，Git 可能保留已被判为未修改的 CRLF 文件。有未保存修改时先停止并保留现场，不覆盖他人工作。
3. 在仓库根运行 `python -B cli/scripts/verify_snapshot.py`。记录路由数、目录摘要、路由摘要与 `scope`。SA-05 基线有 243 条路由，输出范围为 `offline_snapshot_integrity_only`。
4. 在 `cli/` 运行 `python -B -m xhh_sdk.cli --protocol web doctor --offline`，不附加账号、配置或环境凭据选择器。检查 `offline=true`、`account_checked=false`、`signer_executed=false`、`signer_ready=true`、`java_required=false` 和 `signer_kind=python-web`。

Web doctor 检查纯 Python 签名函数是否可调用，不执行签名、不加载账号、不发现 Java、不导入 App bundle。它不证明签名算法当前被平台接受。

若干净的独立检出仍保留 CRLF，可用 `git archive --format=zip --output "<EXTERNAL_TEMP>/baseline-lf.zip" HEAD` 获取冻结提交的 canonical 字节。核对导出与目标都属于自己的工作，按任务授权恢复相同跟踪文件的原始字节，再核对全部 blob。刷新索引后必须确认零既有文件 diff，不能把换行转换作为源码修改提交。

## 基本离线矩阵

在最终本地提交之后运行以下命令。每条命令保留工作目录、原始输出与退出码，不能只记录最后一行。

仓库根目录：

```console
python -B scripts/generate_reference.py --check
python -B scripts/check_repo.py
python -B -m pytest tests/test_reference.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-ref" -q
python -B cli/scripts/verify_snapshot.py
```

`cli/` 工作目录，无 `XHH_*` 环境变量：

```console
python -B -m xhh_sdk.cli --help
python -B -m xhh_sdk.cli catalog --search /account/info --json
python -B -m xhh_sdk.cli --protocol web doctor --offline
python -B -m pytest tests/test_catalog_data.py tests/test_offline.py tests/test_protocol_dispatch.py tests/test_accounts.py tests/test_web_signer.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-cli" -q
```

`catalog` 输出来自包内目录。输出里的 `live_retested`、`live_probe` 和日期是既存证据，不能当作本次联网结论。

## 负向控制与排错

- `tests/test_reference.py` 实跑缺失链接、二进制、绝对路径、凭据、私有字段与待复核路由越权等负向输入。`scripts/check_repo.py` 另扫描全部新增文档。
- `cli/tests/conftest.py` 自动阻断真实 `socket.connect`、`connect_ex`，清除 `XHH_*`，限制 `AccountStore` 在每项测试的 `tmp_path` 内，阻止 `java`、`javaw`、`msedge`、`chrome` 和 `node` 子进程。
- 保留原守卫及合成夹具。需要进一步证明守卫时在仓外执行探针，并记录守卫实际拒绝的输出。不能移除守卫、访问真实账号库或启动在线签名器。
- 快照摘要漂移先查 CRLF、原始字节和冻结提交。禁止改摘要、重生成快照或跳过完整性校验来使结果通过。
- 测试失败或环境缺失时标记失败或阻塞，保留日志。当前任务不授权修改源码、测试、生成页、数据或发布流程。

所有新增文本使用 UTF-8 与 LF。仓内文档不能含绝对宿主路径、疑似凭据字面量、新二进制、未登记资产或符号链接。相对 Markdown 链接及 fragment 必须存在且不越仓。`docs/agents/` 指向本技能时使用反引号行内路径，因为站点暂存不复制 `.agents/`。

## 可选站点暂存

`scripts/build_docs_site.py` 有 `--stage` 参数，但 SA-05 基线的 `prepare()` 只接受仓内目录，仓外目标会以 `refusing to write outside the repository` 拒绝。因此下面的仓外命令只能记录当前限制，不能声称站点暂存通过：

```console
python -B scripts/build_docs_site.py --stage "<EXTERNAL_TEMP>/site-src"
```

任务要求所有暂存都在仓外时，保留该限制并交维护者处理。不得改脚本、绕过路径守卫或改用仓内暂存来满足这项可选检查。此命令无论是否成功都不等于 MkDocs 构建或 Pages 部署验收。

## 交付

1. 核对相对基线的完整文件清单与 diff。SA-05 要求恰好 10 个新增文件，零既有文件修改，10 个新文件的工作树与提交 blob 都为 LF。
2. 保存 `git diff --check` 和 `git status --porcelain=v1` 的原始结果。干净工作树只说明无未提交修改。
3. 把完整本地 HEAD SHA、核对后的 `origin/main`、精确命令、版本、退出码、原始日志、完整 diff、负向控制及未运行项写到仓外报告。
4. 按任务授权交独立审阅。SA-05 仅本地提交，commit trailer 为 `Co-Authored-By: Claude Code <noreply@anthropic.com>`。不推送、不建 PR、不合并、不打 tag、不发 Release、不部署。

根 `AGENTS.md` 当前缺失，受常设禁令限制而保留。定向离线通过不等于全仓套件、wheel、便携发布包、Java signer、真实登录、上传、投稿、评论、消息、公开读回或 GitHub Pages 验收。
