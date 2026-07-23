# Mail2Patch

[![CI](https://github.com/KanadeK/mail2patch/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/mail2patch/actions/workflows/ci.yml)
[![Security](https://github.com/KanadeK/mail2patch/actions/workflows/security.yml/badge.svg)](https://github.com/KanadeK/mail2patch/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/KanadeK/mail2patch)](https://github.com/KanadeK/mail2patch/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-38bdf8.svg)](LICENSE)

把支持邮件转成已脱敏的 Issue 草稿、可复现假设和经过测试的候选补丁；任何
Git 推送与 Pull Request 都必须先通过持久化的人工审批闸门。

**当前版本：`v0.1.0` · Python 3.12 · 本地优先 · MIT**

![Mail2Patch 真实离线演示：解析六封邮件、验证三个补丁、拦截未审批 PR，并验证审计链](docs/assets/demo.png)

Mail2Patch 不是客服工单系统，也不是自主编程代理。它聚焦三件事：

- 在分类、保存、日志或导出之前完成本地脱敏；
- 把邮件证据转成结构化 Issue 和明确的复现清单；
- 证明目标测试在补丁前失败、补丁后通过，但未记录人工审批时绝不允许
  push 或创建 PR。

## 30 秒开始

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/demo.py
```

离线演示使用仓库内 6 封合成邮件和带 3 个缺陷的 fixture，不访问网络。它会
生成 `demo-output/report.json`、Markdown 报告、Issue 草稿、本地 PR 请求和
终端 PNG。

v0.1.0 的真实结果：

```text
[PASS] parsed 6 synthetic messages offline
[PASS] classified bug=3 configuration=1 feature-request=1 unknown=1
[PASS] redacted 15 sensitive occurrences; kept 2 attachment metadata records
[PASS] 3 candidate tests changed from exit 1 to exit 0
[BLOCKED] create-pr before approval
[PASS] audit chain valid=true events=11
```

## 工作流与强制边界

```text
.eml / mbox
  → 本地解析
  → 确定性脱敏
  → 可解释分类
  → Issue + 复现草稿
  → 隔离候选 Git 分支
  → 失败测试 → 有界修改 → 通过测试
  → 持久化人工审批
  → 本地 PR 请求或显式启用的 GitHub PR
```

审批规则在领域状态机、服务层和两个 PR 适配器中都会重新检查，换命令或换 API
路由也不能绕过。审计事件保存在 SQLite 中，并组成 SHA-256 哈希链。

## 已实现功能

- 使用 Python 标准库解析 `.eml`/`mbox`，提取附件文件名、MIME、大小和
  SHA-256 元数据。
- 本地脱敏邮箱、Bearer/API token、密钥赋值、IPv4、电话号码形态和用户目录。
- 以可解释规则分类为 `bug`、`configuration`、`feature-request`、`unknown`。
- 从编号/项目符号中抽取复现步骤、预期、实际、环境，生成 Markdown Issue。
- 持久化 Case、Proposal、审批状态和可检测篡改的审计链。
- 读取仓库自有 `mail2patch.toml`：校验精确 preimage、仓库内路径、pytest
  参数数组和执行超时。
- 在隔离克隆中创建本地候选分支，不污染源仓库。
- Typer CLI 与 FastAPI 共用同一服务策略。
- 审批后可导出本地 PR JSON；显式选择 GitHub 模式时才调用已认证的 `gh`。

## 非目标

v0.1.0 不提供收件箱、工单队列、LLM 自动回复、任意补丁合成、代码沙箱或
自动合并。一个 focused test 通过，也不代表补丁已经达到生产安全标准。

## 安装

### Release wheel

从 [v0.1.0 Release](https://github.com/KanadeK/mail2patch/releases/tag/v0.1.0)
下载 wheel 和 `SHA256SUMS.txt`，校验哈希后：

```bash
python -m pip install mail2patch-0.1.0-py3-none-any.whl
mail2patch version
```

### 源码开发

```bash
git clone https://github.com/KanadeK/mail2patch.git
cd mail2patch
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/verify.py
```

运行时与开发直接依赖在 `pyproject.toml` 中精确锁定；解析后的开发环境记录在
`requirements-dev.lock`。

## CLI

全局 `--workspace` 必须放在子命令之前：

```bash
mail2patch --workspace demo-state ingest examples/mail/01-pagination.eml
mail2patch --workspace demo-state cases
mail2patch --workspace demo-state show CASE_ID --markdown
mail2patch --workspace demo-state propose CASE_ID --repo CLEAN_GIT_REPOSITORY
mail2patch --workspace demo-state approve PROPOSAL_ID \
  --by maintainer --reason "Reviewed diff and before/after test evidence."
mail2patch --workspace demo-state create-pr PROPOSAL_ID \
  --by maintainer --mode local
mail2patch --workspace demo-state audit
```

| 命令 | 真实效果 |
| --- | --- |
| `ingest` | 解析、脱敏、分类、保存、审计并导出 Issue Markdown。 |
| `cases` / `show` | 读取已脱敏状态；`show --markdown` 输出真实草稿。 |
| `propose` | 克隆干净 Git 仓库，选择一条有界规则，证明 fail→pass，并提交本地分支。 |
| `approve` / `reject` | 保存人工决定并写入审计链。 |
| `create-pr --mode local` | 不联网、不 push，只导出可审查 JSON。 |
| `create-pr --mode github` | 仅在审批后 push 候选分支并调用 `gh pr create`。 |
| `audit` | 重算完整哈希链；检测到篡改时以非零状态退出。 |
| `serve` | 启动本地 FastAPI。 |

## API

```bash
mail2patch --workspace demo-state serve --host 127.0.0.1 --port 8765
```

访问 `http://127.0.0.1:8765/docs` 使用 OpenAPI 界面。API 接收 base64 编码的
`.eml`，返回有类型的 Case/Proposal，并与 CLI 使用相同审批闸门。

主要路由：

- `POST /v1/cases/import`
- `GET /v1/cases`、`GET /v1/cases/{case_id}`
- `POST /v1/cases/{case_id}/proposals`
- `POST /v1/proposals/{proposal_id}/approve`
- `POST /v1/proposals/{proposal_id}/reject`
- `POST /v1/proposals/{proposal_id}/pull-request`
- `GET /v1/audit`

v0.1.0 API 默认仅绑定本机，未实现自身认证。不要在没有认证反向代理的情况下
暴露到不可信网络。

## 样例与可复现性

`examples/mail/` 含 6 封原创合成邮件，以及包含同样 6 封邮件的 mbox。
`examples/fixture_app/` 含 3 个彼此独立的故意缺陷：

| Bug 邮件 | 基线 | 候选结果 |
| --- | --- | --- |
| 分页少一行 | focused pytest 退出 1 | 修正切片窗口后退出 0 |
| 大写 `ADMIN` 被拒绝 | focused pytest 退出 1 | 使用 `casefold()` 后退出 0 |
| 金额精度丢失 | focused pytest 退出 1 | 保留两位小数后退出 0 |

所有样例和 fixture 代码均适用仓库顶层 MIT License，不含真实客户、账号、事故
或凭证数据。

## 架构

领域层不依赖 FastAPI、Typer、SQLite、subprocess 或网络；适配器负责邮件、
持久化、Git、PR 边界，服务层负责编排，CLI/API 保持轻薄。详见
[架构](docs/ARCHITECTURE.md)和
[隐私与安全](docs/PRIVACY_AND_SECURITY.md)。

## 测试与验收

```bash
python -m ruff check .
python -m ruff format --check .
python -m mypy src scripts
python -m pytest -q --cov=src --cov-report=term-missing --cov-fail-under=80
python -m build
```

v0.1.0 本地门槛为 **28 tests passed**、**82.15% 分支感知源码覆盖率**
（Python 3.12.13）。覆盖单元、真实邮件/文件、SQLite、临时 Git、CLI、
FastAPI、隐私、无效输入、网络失败、审计篡改和 3 条完整 E2E。详见
[基准](docs/BENCHMARK.md)。

有 GNU Make 时：

```bash
make verify
make demo
make package
make release-check
```

没有 Make 时，直接运行对应 Python 脚本，或使用 `scripts/` 中的 PowerShell
包装器。

## 隐私与安全边界

- 不把原始邮件或附件字节复制进工作区；
- 只保存脱敏后的派生文本与附件元数据；
- 正则脱敏能降低误泄漏，但无法保证覆盖所有秘密格式，发布前仍需人工审查；
- 候选测试会执行目标仓库代码，不可信仓库必须放进操作系统沙箱或一次性环境；
- Git 命令使用参数数组，不拼接 shell 字符串；
- 除显式 GitHub PR 外，主流程不需要网络；
- `.mail2patch/` 是本地状态目录，不应提交。

安全问题请使用 GitHub 私有漏洞报告，详见 [SECURITY.md](SECURITY.md)。

## 竞品边界

[公开仓库抽样](docs/COMPETITOR_SCAN.md)检查了 11 个相邻项目，未发现同名且
高度同构的活跃项目。完整 Helpdesk 管理会话，mail-to-issue 工具通常停在
建单，回复代理负责草拟回答，Issue triager 则从公开 Issue 开始。Mail2Patch
专注于发布前脱敏、开发复现证据、经过测试的本地候选和强制审批。这是可复核
的抽样结果，不是“唯一性”承诺。

## 已知限制

- 分类和样例修复关键词以英文为主；
- CLI 支持 `.eml`/`mbox`，HTTP 每次导入一封 `.eml`；
- 候选补丁依赖仓库明确提供的修复清单和精确源码 preimage，不生成任意改动；
- v0.1.0 是单机 SQLite 工作区，没有多用户认证、IMAP/Gmail 接入或分布式 worker；
- 在线 PR 适配器目前仅支持 GitHub。

## 路线图

- v0.2：签名修复清单、可配置脱敏策略、一次性容器测试运行器；
- v0.3：带认证的多用户 API 和供应商无关的 Issue/PR 端口；
- 后续评估：可选本地模型分类，同时保留确定性离线适配器用于测试和受限环境。

## 贡献

阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。只使用合成数据，每个缺陷都添加
回归测试，并运行 `python scripts/verify.py`。

## FAQ

**Mail2Patch 会把邮件发给 AI 服务吗？**

不会。v0.1.0 的解析、脱敏、分类、草稿和样例补丁均为确定性离线流程。

**它会自动开 PR 吗？**

只有在独立审批已持久化后，显式执行 `create-pr --mode github` 才会 push 和
创建 PR。默认 demo 只做本地导出。

**可以直接处理不可信仓库吗？**

不能在无外部沙箱时安全处理，因为候选验证会运行该仓库的 pytest 代码。

**为什么必须提供 `mail2patch.toml`？**

精确 preimage、允许路径、focused test 和替换内容让 v0.1.0 保持有界、可审计，
避免假装成通用自主修复器。

英文文档：[README.md](README.md)

## 许可证

[MIT](LICENSE)
