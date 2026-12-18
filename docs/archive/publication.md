# 公开范围与脱敏记录（2026-12-18）

[档案目录](README.md) · [原始扫描](../evidence/opensource_scan.txt) · [评审与修订](review.md)

> **采集时间**：2026-12-18（Asia/Shanghai）。
> **采集方式**：① 对 `git` 跟踪文件逐个读正文做正则计数（命令见第 4 节，可原样复跑）；② 对本机既有代码用 `wc -l` / `grep -n` 取行数与位置。
> 下文每条结论后面跟一个证据指针：`仓库内相对路径` / `git` 命令 / `docs/evidence/opensource_scan.txt`。
> 每个统计结果都保留可定位的来源。
>
> **如何查旧路径**：扫描表和行号对应历史文件名，用 `git show 9866c53:路径` 查看；修订后的文件见[路径对照](README.md)。首次整理与后续发布是两个阶段，发布决定见第 10 节。
> **首次整理范围**：仅在 `personal-agent-lab/` 本地提交，未推送或打标签；
> 没有动 `foreman-plane` 仓、没有动 `<HOME>/foreman-tasks`、没有动 agent 宿主仓。

---

## 0. 公开了什么？

**这套 personal agent 是一套实现、三层切分**：L1 治理平面（`foreman-plane`，**同一套实现中已单独开源的那部分**，MIT / PyPI / GitHub）＋ L2 运行时（任务卡 / 执行体 / 插件 / 回访）＋ L3 本机私有绑定（即时通讯通道、私人数据项目、凭据，**不可开源**）。
第一阶段只整理 `personal-agent-lab`：替换私人路径与业务名称，补齐许可证、环境变量示例和公开范围清单。

---

## 1. 体量数字（每个版本按 Git 跟踪文件的换行符数统计）

| 版本 | 文件 | 总行数 | Markdown / TXT | Python / Shell | 其它（含许可、配置、日志） |
| --- | ---: | ---: | ---: | ---: | ---: |
| 脱敏前 `7a97402` | 34 | 3,852 | 2,413 | 1,154 | 285 |
| 评审基线 `9866c53` | 38 | 4,244 | 2,753 | 1,155 | 336 |
| 评审后版本 `4cb9adb` | 39 | 3,717 | 2,123 | 1,245 | 349 |

该版本的单测 **42 条**（33 条判据 + 9 条回归），本机比对 **18 个样本、0 差异**。复跑 `bash run_all_checks.sh`，注意没有外部基准时会跳过比对。`docs/99-*` 从 1,013 行缩至 315 行，原文仍可按基线提交查看。

| 历史扫描面 | 脱敏前 | 首次脱敏后 | 证据 |
| --- | --- | --- | --- |
| 本机家目录前缀 `/root` 命中 | **165 处 / 21 个文件** | **0 处 / 0 个文件** | `docs/evidence/opensource_scan.txt`（R2） |
| 绝对路径前缀合计（`/root` `/home` `/var` `/usr` `/proc` …） | 183 处 / 24 个文件 | 22 处 / 16 个文件（**残留全是通用系统路径**，见第 4 节） | 同上（R1） |
| 私域业务词命中（金融数据 / 游戏语料 / 即时通讯通道） | 85 处 / 9 个文件 | 19 处 / 7 个文件（**全部是「已中性化后的表述」本身**或通用词，见第 4 节注 3） | 同上 |
| systemd / cron / 服务单元相关命中 | 22 处 / 5 个文件 | 17 处 / 5 个文件（**只剩通用 Linux 机制词**，机读路径已占位符化） | 同上 |
| 密钥样式命中（`sk-` / `api_key` / `Bearer` / `TOKEN`） | 2 处 / 2 个文件 | 2 处 / 2 个文件（**均为平台库表名 `api_keys`，非密钥值**） | 同上 |
| 真实 QQ 号 / 会话 ID | **0** | **0** | `git grep -nP '(?<!\d)[0-9]{9,11}(?!\d)'`（命中的均为文件字节数与哈希片段） |

**体量复算**：在干净工作树运行 `git ls-files -z | xargs -0 wc -l`，按后缀分组；历史版本逐文件用 `git show 9866c53:路径 | wc -l`。早期草稿漏计本文最后 20 行，以上按实际提交纠正。首次整理新增 `LICENSE`、`.env.example`、本文和扫描留档（34 + 4 = 38）；本次移除两份跟踪产物，增加回归测试、锐评和 CI。

---

## 2. 三档切分

### A 档 · 已开源（**同一套实现的一部分**，不是外部第三方参照）

| 内容 | 形态 | 证据 |
| --- | --- | --- |
| L1 治理平面 `foreman-plane` | MIT License，v0.3.0，PyPI + GitHub（<https://github.com/Anthony-Vivalink/foreman-plane>），零第三方依赖 | `foreman-plane/pyproject.toml:6-11`（name/version/license）；`foreman-plane/src/foreman_plane/runner.py:240-343`（`Dispatcher.dispatch` 串起全流程） |
| 任务卡契约与验收语义 | 由 L1 CLI 实现，本仓库只**引用行为描述**，未复制源码 | `packages/acceptance/acceptance_spec.py:1-20`（自述「同语义实现，不是包装、不是转发」）；`NOTICE` 第 2 条 |

**口径**：`foreman-plane` 就是这套 personal agent 的 **L1 层**，只是把这一层单独抽出来开源；
三层关系见[项目首页](../../README.md)及[历史版本说明](demo-transcript.md)。

### B 档 · 脱敏后可开源

| 内容 | 体量 | 现状 | 证据 |
| --- | --- | --- | --- |
| **本仓 `personal-agent-lab`**（学习笔记 + 最小可跑闭环 + 可独立测试的判据实现） | 评审后版本 `4cb9adb` 3,717 行（其中代码 1,245 行） | **首次整理已整理完成**：路径占位符化、私域措辞中性化、补 MIT `LICENSE` 与 `.env.example` | 本文件第 3 节；旧版 `README.md` 第 0 节（占位符约定） |
| **阶段 2 候选：记忆层三件**（`memory_writer.py` 1,018 行 / `dream.py` 1,292 行 / `memory_check.py` 710 行） | 3,020 行 | **未抽离**，需先脱敏并配假样例 | 行数由 `wc -l` 于 2026-12-18 实测（`<HOME>/astrbot/data/memory/`） |
| **阶段 3 候选：`verdict_terms.py` 的「四态口径」规范文档** | 452 行源码 → 1 份规范文档 | **未抽离**，只允许出文档、不出源码 | 行数由 `wc -l` 实测（`<HOME>/astrbot/data/tasks/verdict_terms.py`） |

### C 档 · 不可开源

| 内容 | 原因 | 证据 |
| --- | --- | --- |
| L3 全部：即时通讯通道、私人金融数据项目、私人游戏语料、密钥与网关 | 私域 + 版权 + 凭据红线 | 旧版 `README.md` 第 2 节三层表；旧版 `README.md` 第 7 节（故意没写什么） |
| L2 运行时实现（派单插件 `astrbot_plugin_dsh_task/main.py` **4,481 行**、台账与判据实际实现） | 与宿主框架强耦合，且属生产侧实际实现 | 行数由 `wc -l` 实测（`<HOME>/astrbot/data/plugins/astrbot_plugin_dsh_task/main.py`）；旧版 `README.md` 第 7 节 |

---

## 3. 逐文件脱敏清单

**处理原则**：路径与措辞**只换写法，不删结论、不删证据行**；每一处替换都保留原来的行号指针与结论原文。

| # | 文件（仓库内相对路径） | 敏感面 | 处理方式 | 证据 |
| --- | --- | --- | --- | --- |
| 1 | `README.md` | `/root` 绝对路径 13 处；私域词 28 处；L1 措辞写成「外部参照」 | 路径→`<WORKSPACE>`/`<HOME>` 等占位符；新增第 0 节占位符约定表；三层图与 L1 措辞按「同一套实现的一部分」改写；`foreman-plane` 版本 v0.2.0→v0.3.0（实测 `pyproject.toml`）；插件行数 1881→**4481**（实测 `wc -l`） | 旧版 `README.md` 第 0/2/7/8 节；`docs/evidence/opensource_scan.txt` |
| 2 | `NOTICE` | `/root` 5 处；私域词 13 处 | 路径→占位符；章节 4 脱敏口径改写为「本机目录一律占位符化」；补 MIT 自有许可声明 | `NOTICE` 全文 |
| 3 | `docs/00-架构总览.md` | `/root` 15 处 | 路径→`<HOME>` 占位符（证据行号全部保留） | `docs/00-架构总览.md:53,91,107,112-116,121-127,136-145` |
| 4 | `docs/07-踩坑实录.md` | `/root` 31 处；cron/服务单元 15 处；私域词 4 处 | 路径→占位符；服务单元名→`<AGENT_SERVICE>`；cron 表述改通用描述（`crontab` 表文件位置→`<CRON_TABLE>`） | `docs/07-踩坑实录.md:33-37,68-69,93-95,131,147,156-169,213,228-233,246,272,284-310,327,347,377` |
| 5 | `docs/08-与手册对照.md` | `/root` 8 处；私域词 10 处 | 路径→占位符；会话目录→`<IM_CHANNEL_HOME>`；送达口径改「IM 通道发送日志」 | `docs/08-与手册对照.md:4-6,25,41,67,94,110,117-131,150` |
| 6 | `docs/99-交付自检.md` 与 `docs/99-delivery-selfcheck.md`（当时为相同副本，现见[验证正文](verification.md)） | `/root` 各 14 处；私域词各 13 处 | 两份**同步**做同样替换；当时只比对两份正文，不含复验报告 | `9866c53:docs/99-交付自检.md:126,130,168-173,189,210,230-245,274-293`；可用 `git diff 9866c53:docs/99-交付自检.md 9866c53:docs/99-delivery-selfcheck.md` 核验 |
| 7 | `docs/99-delivery-selfcheck-reverify.md` | `/root` 25 处 | 路径→占位符（真实命令与输出原样保留） | `9866c53:docs/99-delivery-selfcheck-reverify.md:22-25,37,61-68,110,130-154,206-245,306-321,353-421` |
| 8 | `docs/evidence/reverify_run_all_checks.log` | `/root` 9 处 | 路径→占位符 + 文件头加一行脱敏说明 | 文件头第 1 行 |
| 9 | `docs/evidence/reverify_acceptance_spec.txt` | `/root` 3 处 | 同上 | 文件头第 1 行 |
| 10 | `docs/evidence/reverify_foreman_plane_ascii.json` | `/root` 1 处 | 路径→占位符（**JSON 结构不动，仍可 `json.load`**，首次整理已实跑校验） | 首次整理自检输出 |
| 11 | `docs/evidence/evidence_sha_probe.txt` | `/root` 2 处；私域词 1 处 | 路径→占位符；「作者即时通讯号」→「作者即时通讯号」的脱敏说明保留 | 文件头第 1 行 |
| 12 | `docs/evidence/path_regex_probe.txt` | `/root` 2 处 | 路径→占位符 | 文件头第 1 行 |
| 13 | `docs/evidence/sandbox_isolation_probe.txt` | `/root` 2 处；服务名 2 处 | 路径→占位符；`journalctl -u <AGENT_SERVICE>` | 文件头第 1 行 |
| 14 | `docs/evidence/wal_mtime_probe.txt` | `/root` 2 处；cron 1 处；私域词 2 处 | 路径→占位符；cron 表述通用化；IM 通道频道模块 | 文件头第 1 行 |
| 15 | `examples/fake-agent/demo_run.log` | `/root` 9 处 | 路径→占位符（**输出内容与结论未改**） | `examples/fake-agent/demo_run.log:1-6,48,63` |
| 16 | `examples/fake-agent/run_demo.sh` | `/root` 3 处（硬编码 CLI 候选路径） | 改为 `${HOME:-/home/user}` 派生，**功能不变、仍可跑** | `9866c53:examples/fake-agent/run_demo.sh:11,25` |
| 17 | `packages/acceptance/acceptance_spec.py` | `/root` 1 处（docstring 里的生产侧路径） | 路径→`<HOME>` 占位符，**判据逻辑零改动** | `packages/acceptance/acceptance_spec.py:8`；单测与 parity 见 `packages/acceptance/parity_output.txt` |
| 18 | `packages/acceptance/parity_output.txt` | `/root` 1 处 | 路径→占位符（比对结果数字未改） | `packages/acceptance/parity_output.txt:3` |
| 19 | `run_all_checks.sh` | `/root` 1 处（外部基准默认路径） | 改为 `${ACCEPTANCE_REFERENCE:-${HOME:-/home/user}/astrbot/data/tasks/acceptance_spec.py}`，**仍指向同一份基准** | `9866c53:run_all_checks.sh:22` |
| 20 | `docs/evidence/reverify_run.sh` | `/root` 4 处（硬编码 BASE/FP/SPEC） | BASE 改为由脚本自身位置推导（`$REPO/..`）、FP/SPEC 改为 `${HOME}` 派生 + 环境变量可覆盖，**仍可复跑** | `docs/evidence/reverify_run.sh:19-21` |
| 21 | `docs/99-交付自检.md` / `docs/99-delivery-selfcheck.md` 的历史同步记录 | 两份 ASCII 孪生 | 首次整理所有替换**同时**施加于两份，并 `md5sum` 复核；当时两份逐字一致 | 旧版 md5 相同；现见[复验索引](path-check.md) |
| 22 | 新增 `LICENSE` | 无 | MIT，Copyright (c) 2026 Anthony（写法参照 `foreman-plane/LICENSE`） | `LICENSE` |
| 23 | 新增 `.env.example` | 无 | 只列环境变量占位，**无任何真实值**；`.env` / `.env.*` 已进 `.gitignore`（`!.env.example` 放行样例） | `.env.example`、`.gitignore` |
| 24 | 新增 `docs/evidence/opensource_scan.txt` | 无 | 脱敏前后扫描留档（**只留文件名与命中数，不抄本机路径**） | 该文件 |
| 25 | `packages/acceptance/__pycache__/*.pyc` | 编译产物 | **本就未被 git 跟踪**（`.gitignore:1-2` 已含 `__pycache__/` 与 `*.pyc`；`git ls-files \| grep pyc` 输出为空），因此首次整理**无 `git rm --cached` 可执行**；首次整理新增 `.gitignore` 保持该规则并补 `.env` 规则 | `git ls-files \| grep -c pyc` → 0；`.gitignore` |
| 26 | 其余 14 个跟踪文件（`docs/evidence/handbook_quote_check.txt`、`quote_divergence.txt`、`reverify_foreman_plane_chinese.json`、`packages/acceptance/parity_check.py`、`test_acceptance_spec.py`、`examples/fake-agent/fake_agent.py`、`agents.json`、`task_card*.md`、`out/*.md` 等） | 无本机路径 | **未改**（首次整理扫描 0 命中） | `docs/evidence/opensource_scan.txt` |

---

## 4. 脱敏扫描前后数字（含口径与复跑命令）

**口径**：只统计 `git` 跟踪文件的**正文**；正则命中按「出现次数」计（同一行多次也多次计）。
复跑命令（可原样复跑）：

```bash
cd personal-agent-lab
git -c core.quotepath=false ls-tree -r --name-only 7a97402   # BEFORE 的文件清单（34 个）
git show 7a97402:<file>                                      # BEFORE 的文件正文
git -c core.quotepath=false ls-tree -r --name-only 9866c53   # 当时的 38 个文件
# 五组正则（完整版与逐文件明细见 docs/evidence/opensource_scan.txt）：
#   R1 /(?:root|home|var|etc|opt|usr|tmp|srv|mnt|proc|dev|run)/   → 绝对路径前缀
#   R2 /root                                                     → 本机家目录
#   R3 systemctl|\.service\b|crontab|/var/spool/cron|systemd|journalctl
#   R4 股票|实盘|模拟仓|行情|标的|米游|原神|崩铁|绝区零|语料|NapCat|napcat|onebot|QQ|面板|JWT|自签
#   R5 sk-[A-Za-z0-9]{6,}|api_key|apikey|API_KEY|Bearer |ACCESS_TOKEN|SECRET_KEY|GATEWAY_TOKEN
```

**统计范围**：BEFORE = rev `7a97402` 的 34 个跟踪文件正文；AFTER = 首次整理的 38 个文件正文（排除 2 份后实扫 36 份）；
**排除**本文件与 `docs/evidence/opensource_scan.txt` 自身（正文引用了正则字面量，计入会自指失真）；
**不统计** gitignored 的 `examples/fake-agent/.foreman-home/` 与 `__pycache__/*.pyc`（从不随仓公开）。

| 扫描面 | BEFORE（rev `7a97402`） | AFTER（首次整理提交） | 结论 |
| --- | --- | --- | --- |
| R1 绝对路径前缀合计 | 183 处 / 24 文件 | 22 处 / 16 文件 | 残留全是**通用系统路径**（`/usr/bin/python3`、`/proc/...`、`/home/user` 兜底默认值），无本机私域路径 |
| R2 `/root` 家目录前缀 | 165 处 / 21 文件 | **0 处 / 0 文件** | 全部替换为占位符 |
| R3 systemd/cron/服务单元 | 22 处 / 5 文件 | 17 处 / 5 文件 | 剩的是**通用机制词**（`journalctl` / `crontab` / `.service`），机读路径与机读服务名已占位符化 |
| R4 私域业务词 | 85 处 / 9 文件 | 19 处 / 7 文件 | 剩下的是**已中性化后的表述本身**（如「某个人游戏语料」「某个人金融项目的标的」）与通用词「语料」；另见注 3 |
| R5 密钥样式 | 2 处 / 2 文件 | 2 处 / 2 文件 | 均为**平台库表名** `api_keys`（`docs/08-与手册对照.md:131`、`9866c53:docs/99-delivery-selfcheck-reverify.md:417`），非密钥值 |
| 真实 QQ 号 / 会话 ID | **0** | **0** | 9~11 位数字命中均为文件字节数与哈希片段 |

**注 1（口径差异）**：任务口径给的「`/root` 169 处 / 24 文件」与本表 BEFORE 的 R2「165 处 / 21 文件」、R1「183 处 / 24 文件」都不完全一致。
本表是**首次扫描计数**（rev `7a97402` 跟踪文件正文、逐次计数、五个正则如上）；任务口径的统计范围更宽（可能含未跟踪文件或不同路径样式）。**以首次扫描计数为准**，两边口径都写在这里备查。
另：任务口径给的「文件 3,022 行」与首次整理实跑的 BEFORE **3,852 行**也不一致（按 `*.md`/`*.txt`/`*.py`/`*.sh`/`*.json`/`*.log` 逐文件 `wc -l` 统计，含 `docs/evidence/` 留档与 `examples/fake-agent/demo_run.log`）。同样以实跑数为准。

**架构说明（2026-12-18）**：`foreman-plane` 是同一套 personal agent 的 L1 治理平面，单独发布于 PyPI 和 GitHub（MIT），不是外部参照。README 与 `NOTICE` 第 2 条均按此说明。

**注 3（本文件自身的命中）**：本文件为了写清「不做什么」，**必然**会提到「金融数据 / 游戏语料 / 面板 / 通道」这些词 —— 那是**清单式说明文字**，不是泄露面。扫描时按「是否含可定位的本机标识」判读，不按词频判读。

---

## 5. 工作量估计

| 阶段 | 内容 | 工作量 | 关键风险 |
| --- | --- | --- | --- |
| **阶段 1（已完成）** | 示例仓库整理：路径占位符化、私域措辞中性化、`LICENSE`、`.env.example`、`.gitignore` 补规则、README 三层图与 L1 措辞、本清单 | **实做 1 人日**（脱敏脚本 + 逐文件复核 + 自检复跑） | 替换误伤代码逻辑（首次整理：判据实现与判据语义**零改动**，由 `packages/acceptance/parity_output.txt` 和当时 33 条判据单测佐证；评审后共 42 条，不能保证所有输入等价） |
| **阶段 2** | 抽记忆层三件：`memory_writer.py` 1,018 + `dream.py` 1,292 + `memory_check.py` 710 = **3,020 行**，脱敏并**配假样例**（假语料、假账本、假作者） | **4~6 人日**（含脱敏 2 天、假样例 1~2 天、接口与单测重写 1~2 天） | 假样例不真 → 演示失真；接口耦合宿主框架 → 抽不动（需先定一个最小接口面） |
| **阶段 3** | `verdict_terms.py` **452 行** → 做成「四态口径」**规范文档**（只出文档、不出源码） | **1.5~2 人日**（口径整理 1 天 + 对照与评审 0.5~1 天） | 四态定义与生产侧漂移 → 文档即过期（需在文档里写「以生产侧实际实现为准」+ 版本戳） |
| 合计 | | **约 7~9 人日** | |

---

## 6. 分阶段计划

### 阶段 1 · 示例仓库整理后可公开（**已完成**）

1. 路径占位符化（`<WORKSPACE>` / `<HOME>` / `<GAME_KB>` / `<FIN_PROJ>` / `<IM_CHANNEL_HOME>` / `<IM_OUTBOX>.py` / `<AGENT_SERVICE>` / `<CRON_TABLE>`），旧版 README 第 0 节给出占位符含义表。
2. 私域措辞中性化（金融数据项目 / 游戏语料库 / 即时通讯通道），**结论与证据行一条不删**。
3. 三层图与 L1 措辞改写为「同一套实现的一部分」。
4. 补 `LICENSE`（MIT）、`.env.example`、`.gitignore` 规则。
5. 跑 `bash run_all_checks.sh` 确认整理后仍通过（首次整理结果见 `docs/evidence/opensource_scan.txt` 同批留档与任务报告）。
6. **本地 commit，不 push、不打 tag**。

**进入阶段 2 的前提**：阶段 1 的工作树干净，无未跟踪的敏感文件，并明确下一阶段的抽取范围与发布方式。

### 阶段 2 · 抽记忆层三件（配假样例）

- 目标：`memory_writer.py`（1,018 行）、`dream.py`（1,292 行）、`memory_check.py`（710 行）→ 独立可发布的小包。
- 做法：① 定义最小接口面（写入 / 去重 / 下沉 / 重建 / 体检五个动作，与 `docs/00-架构总览.md:121-127` 的指针一一对应）；② 全部路径改配置注入（原工作区 `AGENTS.md` 的路径配置约定）；③ **配假样例**（假语料、假账本、假会话），使示例不含任何真实数据；④ 补单测与一条 `run_all_checks.sh` 式的自检。
- 产出形态建议：独立 PyPI 包 + MIT（与 `foreman-plane` 同规格）。
- 验收口径：`bash run_all_checks.sh` 全绿；假样例跑通；真实数据**零出现**（用本文件第 4 节的四组正则扫产出物，命中数 = 0）。

### 阶段 3 · 「四态口径」规范文档

- 目标：把 `verdict_terms.py`（452 行）承载的判定术语沉淀成一份**规范文档**（不推源码）。
- 做法：① 列出四态（及其与 `pass / fail / blocked / 不可判定` 的映射关系）；② 每条给生产侧指针（`<HOME>/astrbot/data/tasks/verdict_terms.py:<行号>`）；③ 写明「以生产侧实际实现为准 + 采集日期」，防止文档漂移。
- 检查方法：每条术语都能定位到部署版本的源码行号。可复用[手册对照](../handbook.md)的比较方式。

---

## 7. 明确**不做**的事

1. **不推私有通道**：即时通讯通道的接入代码、会话目录、发送日志判读的实现细节（L3）。
2. **不推面板 API 自签**：某自建面板 API 的自签令牌（JWT）细节（HS256 payload 结构等）。
3. **不推个人账本与因子**：某个人金融数据项目的标的、实盘与模拟账本数据、行情快照、因子。
4. **不推私有语料**：某个人游戏语料库的正文、角色语音、物品描述、剧情原文（版权 + 污染风险）。
5. **不推 systemd 单元**：本机服务单元文件、cron 表、启动脚本等宿主配置，一律只写通用描述与占位符。
6. **不推密钥 / 网关**：任何真实密钥、token、账号、网关鉴权头；只证明「某本机凭据文件存在」，不读内容。
7. **不推 `astrbot_plugin_dsh_task`（4,481 行）**：与宿主框架强耦合的生产侧插件，只作架构参考引用，不进仓。
8. 首次整理只有本地提交，没有推送或标签；后续发布决定见第 10 节。
9. **不动其他仓库**：`foreman-plane` 仓、`<HOME>/foreman-tasks`、agent 宿主仓，首次整理**一行未改**。

---

## 8. 发布前的选项（最终决定见第 10 节）

| # | 选项 | 影响 | 当时的建议 |
| --- | --- | --- | --- |
| 1 | 是否公开 `personal-agent-lab` | 发布范围与署名 | 首次整理不推送，发布另行决定 |
| 2 | 阶段 2 的**抽取范围**：三件全抽，还是先只抽 `memory_writer.py` | 影响公开体量与许可证边界 | 建议先只抽 `memory_writer.py`（唯一入口，接口面最窄） |
| 3 | 阶段 2 的**公开形态**：独立 PyPI 包，还是并进 `foreman-plane` | 决定依赖关系与版本线 | 建议独立包，避免治理平面与记忆层耦合 |
| 4 | 阶段 3 的「四态」**定义以谁为准** | 生产侧实际实现会演进，文档会漂移 | 文档写「以生产侧实际实现为准 + 采集日期 + 版本戳」 |
| 5 | `NOTICE` 与 `LICENSE` 的**署名口径**：仓库署名 Anthony-Vivalink，与 `foreman-plane` 的 "Foreman Plane contributors" 是否统一 | 署名是法律口径，不是技术口径 | 建议保持本仓独立署名，NOTICE 里注明两者关系 |
| 6 | 旧版 README 第 1 节标题「为什么不做成产品」的**保留与否** | 阶段 1 后定位已变为「可公开的学习仓」，原措辞偏旧 | 保留历史原意，改为「为什么不做成产品（定位：公开的学习仓）」 |

---

## 9. 首次整理的变更范围

- 首次整理**只改** `personal-agent-lab/` 目录内的文件；**没有**在其它 git 仓执行过 `git add` / `commit` / `rm`。
- 首次整理**只做本地 commit**：不 push、不打 tag、不改远端配置。
- 判据实现（`packages/acceptance/acceptance_spec.py`）与 fake-agent 闭环示例（`examples/fake-agent/fake_agent.py`）**逻辑零改动** —— 首次整理只改了 docstring 与路径写法。
- 所有原始结论与证据行**一条未删**；替换只改写法（路径→占位符、专有名词→中性表述）。


---

## 10. 发布决定（2026-12-18 13:36）

- #1 是否公开推：**是**（公开仓库）。
- #5 署名口径：**署名 Anthony**——GitHub 账号 `Anthony-Vivalink` 是**个人账号**（Vivalink 只是当前公司名，非公司账号）。
- 其余按推荐的最小可行方案：阶段 2 先只抽 `memory_writer.py`，独立包；阶段 3 规范文档「以生产侧实际实现为准 + 采集日期 + 版本戳」；#6 标题按推荐改为「为什么不做成产品（定位：公开的学习仓）」。
- 后续可**阶段性更新**。
