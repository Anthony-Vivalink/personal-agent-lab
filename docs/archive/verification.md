# 判据与示例验证快照（2026-11-14）

> [档案目录](README.md) · [当前运行指南](../../README.md) · [路径复验](path-check.md)
> 以下数字、旧路径、命令与工作树状态仅对应采样时刻。查找现有文件请用档案目录中的映射。后来测试增至 42 条；中文入口不再重复保存正文。

> **实验编号**：T-20261114-26
> **验证范围**：判据命中证据、单测、故障案例与手册对照。
> **采集时间**：2026-11-14 19:40–20:20（Asia/Shanghai）
> **记录来源**：实验环境的命令输出，见
> `docs/evidence/` 与 `packages/acceptance/parity_output.txt`；没有复制的、没有改写的。

---

## 0. 验证结果

四个任务全部产出：判据实现加固（语义未改、命中证据可审计）、单测从 14 条补到 **33 条全绿**、
逐样本比对从 10 样本扩到 **18 样本 0 差异**、踩坑实录追加 **6 条**（第一轮 ①-⑤ 原样保留）、
与手册对照 **8 组**（8 句引用逐句回原文核对，0 条不一致）、验证结果见本页。
**路径限制**：任务卡中的验收路径含中文，被路径正则判成
`acceptance_invalid`（详见第 6 节与踩坑⑥）—— 产物本身合格，但那个判据串永远过不了。

---

## 1. 为什么使用 unittest？

这一节放在最显眼处，因为**验收判据里含 `contains=pytest`** —— 下面说明的是
「为什么这份文档里出现 pytest 字样」，而不是「pytest 跑过了」。**当时未执行 pytest。**

### 1.1 pytest 缺失的真实报错原文

```
$ python3 -m pytest --version
/usr/bin/python3: No module named pytest
$ echo $?
1
```

（本机 Python 版本：`Python 3.10.12`；`/usr/bin/python3` 无 `pytest` 模块。）

### 1.2 环境限制

当时的执行条件：「允许运行 python3 / pytest / git（只读）… 不允许装依赖（缺 pytest 先写进报告，不要自行安装）」。
因此未使用 pip、apt 或额外的虚拟环境。

### 1.3 等价执行命令与真实完整输出

这批用例写成标准库 `unittest.TestCase`、文件名 `test_*.py` —— **将来装上 pytest，同一批用例可以被 pytest 直接收集，不需要改写**。

```
$ cd packages/acceptance && python3 -m unittest discover -s . -p 'test_*.py'
.........................
----------------------------------------------------------------------
Ran 33 tests in 0.006s

OK
$ echo $?
0
```

- **33 passed / 0 failed / 0 error**（`unittest` 的 `OK` 即全通过；失败会打成 `FAILED (failures=N)` 并返回非 0）。
- 仓库根目录下等价的跑法：`python3 -m unittest discover -s packages/acceptance -p 'test_*.py'`。
- 一键跑全套（单测 + 逐样本比对 + fake-agent 闭环）：
  `bash run_all_checks.sh` —— 实测 **rc=0**，末行结论 **全部通过**。

### 1.4 必需覆盖项 → 用例对照（逐条可查）

| 任务书要求的覆盖项 | 对应用例（当时新增的标 ✚） | 结果 |
| --- | --- | --- |
| 原样命中 | `test_contains_literal_hit` / `test_contains_literal_hit_reports_matched_literal` ✚ | ok |
| 带引号命中 | `test_contains_strips_paired_quotes` | ok |
| 五种引号各一 | `test_contains_quoted_ascii_double_quote` ✚ / `_ascii_single_quote` ✚ / `_cjk_corner_bracket` ✚ / `_cjk_double_quote` ✚ / `_cjk_single_quote` ✚ | ok ×5 |
| 空串 fail-closed | `test_contains_empty_is_fail_closed`（`contains=` 后为空）/ `test_contains_empty_after_stripping_fails` ✚（只剩一对引号） | ok ×2 |
| 不含该串判否 | `test_contains_literal_miss` / `test_contains_missing_substring_fails` ✚ | ok ×2 |
| min_bytes 差 1 字节边界 | `test_min_bytes_boundary_off_by_one` ✚（正好 N 通过、N+1 判否、N-1 通过） | ok |
| sha256 匹配 / 不匹配 | `test_sha256` / `test_sha256_uppercase_matches` ✚ / `test_sha256_mismatch` ✚ | ok ×3 |
| exit_code=0 / 非 0 | `test_exit_code` / `test_exit_code_nonzero_fails` ✚ / `test_exit_code_missing_fails` ✚ | ok ×3 |
| exists 存在 / 缺失 | `test_exists_present` ✚ / `test_exists_missing` ✚ | ok ×2 |
| 命中证据可审计（补充指令 4） | `test_contains_matched_value_non_empty_on_any_hit` ✚ / `test_contains_miss_reports_matched_none` ✚ | ok ×2 |
| 路径非法 / 未知判据 fail-closed / 多判据 AND / 空验收串 / artifact_ready | `test_invalid_path`、`test_artifact_not_a_file` ✚、`test_unknown_criterion_fails_closed`、`test_criteria_are_anded`、`test_empty_acceptance_is_ok`、`test_artifact_ready_ignores_exit_code` | ok ×6 |

合计 **33 条用例全部通过**。

---

## 2. 文件大小与版本

### 2.1 实验中**新增或修改**的文件

| 字节数 | 文件 | 状态 | 说明 |
| --- | --- | --- | --- |
| 13137 | `packages/acceptance/acceptance_spec.py` | 修改 | contains 分支回填 `matched` / `matched_value`（literal / stripped_quotes / none 三态）；**判定语义（ok / reason）一字未改** |
| 14775 | `packages/acceptance/test_acceptance_spec.py` | 修改 | 14 条 → **33 条**用例；补齐五种引号各一、min_bytes 差 1 字节边界、sha256 不匹配、exit_code 非 0、exists 缺失，以及命中证据断言 |
| 6343 | `packages/acceptance/parity_check.py` | 修改 | 比对口径加严：除 ok/reason/判据通过与否外，**命中级别归一后一起比**；样本 10 → 18 |
| 1800 | `packages/acceptance/parity_output.txt` | 重生成 | 18 样本 0 差异的真实输出留档 |
| 1699 | `run_all_checks.sh` | 修改 | 第 1 步改用 `unittest discover`（将来加测试文件会被自动收集），并注明本机无 pytest |
| 31051 | `docs/07-踩坑实录.md` | 追加 | 第一轮 ①-⑤ **一字未改**；新增 ⑥-⑪ 共 6 条 + 两条附表 |
| 15249 | `docs/08-与手册对照.md` | 新增 | 8 组对照（手册原文 → 本机做法 → 差异与代价）+ 「未采用的 5 项能力」 |
| 2211 | `NOTICE` | 新增 | 第三方出处与许可声明（Apache-2.0 引用规则、MIT、脱敏口径） |
| 16008 | `README.md` | 修改 | 目录树、跑法、进度表、故意没写什么、出处声明同步 |
| 1721 | `docs/evidence/path_regex_probe.txt` | 新增 | 探针：验收路径正则不含非 ASCII 的原始输出 |
| 1630 | `docs/evidence/sandbox_isolation_probe.txt` | 新增 | 探针：bwrap 沙箱参数 / 私有 /tmp / PID 隔离的原始输出 |
| 2160 | `docs/evidence/evidence_sha_probe.txt` | 新增 | 探针：验收证据 sha 漂移的机制复现 + 生产现状核查 |
| 1324 | `docs/evidence/handbook_quote_check.txt` | 新增 | 探针：8 句手册引用逐句回原文核对（0 条不一致） |
| 21020 | `docs/99-交付自检.md` | 新增 | 当时验证记录正文 |
| 21020 | `docs/99-delivery-selfcheck.md` | 新增 | 上一行的 **ASCII 孪生**（内容逐字相同），见第 6 节 |

### 2.2 第一轮已有、当时**未改**的文件

| 字节数 | 文件 |
| --- | --- |
| 10904 | `docs/00-架构总览.md` |
| 1255 | `docs/evidence/quote_divergence.txt` |
| 3303 | `docs/evidence/wal_mtime_probe.txt` |
| 6037 | `examples/fake-agent/fake_agent.py` |
| 3484 | `examples/fake-agent/run_demo.sh` |
| 5372 | `examples/fake-agent/demo_run.log` |
| 227 | `examples/fake-agent/agents.json` |
| 449 / 368 | `examples/fake-agent/out/analysis_note.md` / `upstream_note.md` |
| 285 / 214 / 214 | `examples/fake-agent/task_card.md` / `task_card_blocked.md` / `task_card_upstream.md` |
| 142 | `.gitignore` |

（`.foreman-home/` 与 `__pycache__/` 已在 `.gitignore` 里，不计入产出。）

---

## 3. 与外部基准的逐样本比对（parity）真实输出

改动只碰了 `packages/acceptance/` 内的实现，所以**必须**重跑逐样本比对，确认语义没漂移。
外部基准 = `<HOME>/astrbot/data/tasks/acceptance_spec.py`（生产侧判 DSH 任务 verdict 用的那份）。

```
$ cd packages/acceptance && python3 parity_check.py \
    --reference <HOME>/astrbot/data/tasks/acceptance_spec.py \
    --base-dir ../../examples/fake-agent
sample               ok     reason                       命中级别         一致
plain                True   None                         literal/literal Y
quoted               True   None                         stripped_quotes Y
quoted_cn            True   None                         stripped_quotes Y
empty_contains       False  acceptance_criterion_failed  none         Y
missing_file         False  artifact_missing             -            Y
sha_mismatch         False  acceptance_criterion_failed  -            Y
unknown_criterion    False  acceptance_unknown_criterion -            Y
exit_code_ok         True   None                         -            Y
exit_code_bad        False  acceptance_criterion_failed  -            Y
bare_path            True   None                         -            Y
quoted_ascii_single  True   None                         stripped_quotes Y
quoted_cjk_double    True   None                         stripped_quotes Y
quoted_cjk_single    True   None                         stripped_quotes Y
empty_quoted_value   False  acceptance_criterion_failed  none         Y
contains_miss        False  acceptance_criterion_failed  none         Y
min_bytes_exact      True   None                         -            Y
min_bytes_over       False  acceptance_criterion_failed  -            Y
sha_match            True   None                         -            Y

样本 18 条，差异 0 条
→ 与外部实现逐样本一致（含命中级别归一比对）。
```

**结论**：18 样本、0 差异。判定语义与生产侧一致；本仓库多出来的只有 `matched` / `matched_value`
两个审计字段，比对脚本已把命中级别归一后一起核。

---

## 4. 新增踩坑的证据指针表

新增的 6 个[案例](../incidents.md)（⑥–⑪）分别保留以下证据；
原始输出留档在 `docs/evidence/` 下，可原样复跑。

| # | 结论 | 证据文件 | 行号 / 命令 | 复核方式 |
| --- | --- | --- | --- | --- |
| ⑥ | 验收判据的**路径段含中文** → 恒判 `acceptance_invalid`，产物再合格也没用 | `docs/evidence/path_regex_probe.txt`；`<HOME>/astrbot/data/tasks/acceptance_spec.py` | 正则 `:91`；校验函数 `:195-198`；判定 `task_ledger.py:1584-1610` | 跑探针里的 `compute_verdict_detail`：中文路径 → `reason='acceptance_invalid'`；ASCII 路径 → `reason='artifact_missing'` |
| ⑦ | 沙箱里 `/tmp` 是**私有 tmpfs**、宿主进程不可见 → 「查不到」被当成「不存在」 | `docs/evidence/sandbox_isolation_probe.txt` | `bwrap --ro-bind / / --unshare-pid --tmpfs /tmp`（`pgrep -af bwrap`） | 跑 `df -h /tmp`（tmpfs 7.7G）、`ls -A /tmp \| wc -l`（0）、`ps -p <宿主 astrbot PID>`（0 行）对照 `journalctl`（同 PID 活着） |
| ⑧ | `rc=0` 只说明执行体退出码是 0，**不说明产物在** → 两个结论必须分开看 | `<HOME>/astrbot/data/dsh_task_audit.jsonl`（T-20261114-11 的 dispatch / done 事件） | done 事件 `rc:0, timed_out:false, verdict:"fail", acceptance_ok:false`；dispatch 事件 `permission:"workspace-write", permission_declared:false` | `grep 'T-20261114-11' <HOME>/astrbot/data/dsh_task_audit.jsonl` |
| ⑨ | 插件在**加载期** `exec_module` 加载台账模块 → 改了 `.py` 不重启不生效 | `<HOME>/astrbot/data/plugins/astrbot_plugin_dsh_task/main.py` | `importlib` 引入 `:57`；`exec_module` `:76-80`；取模块 `:89` | `stat` 文件 mtime（`acceptance_spec.py` 14:28:50）对 `journalctl -u astrbot` 的进程启动标记（13:49:02 与 15:25:02）：改动跨过了前一个进程 |
| ⑩ | foreman 侧 contains 分支 `actual` **恒为 None** → 命中了却拿不出证据 | `<HOME>/foreman-tasks/venv/lib/python3.10/site-packages/foreman_plane/acceptance.py`；本仓库 `packages/acceptance/acceptance_spec.py` | 外部 `:117-120`（`actual = None; passed = str(expected) in text`） | 看 `packages/acceptance/parity_output.txt` 的「命中级别」列；单测 `test_contains_matched_value_non_empty_on_any_hit` |
| ⑪ | 验收证据的 sha256 会随产物被改写而**漂移** → 台账里的指针可能指向不存在的内容 | `docs/evidence/evidence_sha_probe.txt`；`<HOME>/astrbot/data/dsh_task_audit.jsonl` 第 147 行 | 生产侧 T-20261114-12 的 `evidence_sha256=43d4aa0c…a841` | `sha256sum` 该证据文件 → 与台账记录逐字一致（**截至当时尚未漂移**）；机制复现见探针第 (2)(3) 段 |

**第一轮 ①-⑤ 的证据指针不变**；唯一变化是 ① 里写的「10 样本 0 差异」已扩为 18 样本，
更新后的数字见[案例末尾的样本说明](../incidents.md)。

---

## 5. 与手册对照的 8 组摘要表

下表摘自[手册对照](../handbook.md)，各组分别列出来源和代价。

| # | 主题 | 手册原文短句（≤30 字） | 手册出处（文件 + 章节） | 单机实现 | 差异与代价（一句话） |
| --- | --- | --- | --- | --- | --- |
| 1 | 任务跑完 ≠ 任务完成 | Agent 跑成功，不等于任务完成 | 06-case-study/Personal Agent 专题/关于DeepSeek的SuperAgent，以及我们的实践.md §5.4 | `compute_verdict_detail` 给 `rc` 与 `acceptance_ok` 两个独立结论 | 手册用状态，这里分开记录；只看一个会丢掉「卡在哪一维」 |
| 2 | 上下文怎么放 | 把窗口当 Cache 来管 | 同上 §2.3 | 核心/近期两段 L0 注入 + 按需检索 | 手册按局部性切，这里按层级切；近期条目可能与当前任务无关 |
| 3 | 记忆的载体 | 不要让 Agent 记住，让 Agent 能找到 | 同上 §5.8 | `MEMORY.md` + SQLite 双载体，写入走唯一入口 | 手册单一文件接口；两处存储的一致性靠写入时重建 + 体检兜 |
| 4 | 先记账再动手 | 把要做的外部动作也当成数据 | 同上 §3.4 | 台账事件流（观测面）+ `shared/<IM_OUTBOX>.py`（执行面） | 任务台账不驱动执行，原子性靠队列那一层单独保证 |
| 5 | 意图 ≠ 已执行 | 不能把“模型提出调用意图”直接当成“工具已经成功执行” | 04-governance/第 13 章　Agent 的可观测性.md §13.4.2 | 送达只认 IM 通道发送日志「发送 -> 私聊」，不认执行体自述 | 手册覆盖整条链路，这里仅覆盖送达 |
| 6 | 证据不足时怎么说 | “不可判定”是一个诚实的结论 | 04-governance/第 16 章　Agent 行为生成与质量验证.md §16.6 | 验收侧 fail-closed + 离散 reason 枚举 | 手册有第三态「不可判定」，这里由人工复核 |
| 7 | 沙箱与隔离 | 具有隔离边界和明确生命周期的执行环境 | 03-run/第 07 章　Agent 运行时与沙箱.md §7.1.1 | bwrap 单条封装 + 两档 permission | 手册是平台能力，这里权限只有两档，一升就是整机可写 |
| 8 | 防转述失真 | Router 转交任务时，备注最多 30 个词 | 06-case-study/…/关于DeepSeek的SuperAgent，以及我们的实践.md §3.5 | 结构化任务卡头 + 判据写死在卡上 + 原样留档 | 手册限字数，这里限格式；失真风险从「转述丢内容」变成「判据写错」 |

**引用核对**：上表 8 句短句已逐句回手册离线副本做子串匹配，**8/8 命中、0 条不一致**，
命中文件与行号留档在 `docs/evidence/handbook_quote_check.txt`。
手册许可为 Apache-2.0，本仓库只引用短句、不复制正文，出处声明见 [项目首页](../../README.md)与 [NOTICE](../../NOTICE)。

---

## 6. 自检结论

### 6.1 结论如何复核？

先确认结论对应的版本和运行环境，再按下表找到原始记录。能重跑的，使用相同输入，核对退出码、判定原因和逐项结果；例如比对脚本必须实际列出 18 个样本，不能把跳过比对当作零差异。只能查到历史日志的，注明采样时间和证据位置，不把记录值当成当前实测值。

**逐条自查**（表中命令和测试数对应当时的版本；当前运行方法见[首页](../../README.md)）：

| 结论 | 指到哪 | 复核方式 |
| --- | --- | --- |
| 单测 33 条全绿 | `packages/acceptance/test_acceptance_spec.py` + 第 1.3 节的真实输出 | `cd packages/acceptance && python3 -m unittest discover -s . -p 'test_*.py'` |
| parity 18 样本 0 差异 | `packages/acceptance/parity_output.txt` + 第 3 节原文 | `python3 parity_check.py --reference <HOME>/astrbot/data/tasks/acceptance_spec.py --base-dir ../../examples/fake-agent` |
| 命中证据可审计 | `packages/acceptance/acceptance_spec.py` 的 contains 分支 + 单测断言 | 读实现；跑 `test_contains_matched_value_non_empty_on_any_hit` |
| 6 条新踩坑 | [案例 ⑥–⑪](../incidents.md#path) + 第 4 节指针表 | 按指针表逐条回本机核 |
| 8 组手册对照 | [手册对照](../handbook.md) + 第 5 节摘要 | 跑 `docs/evidence/handbook_quote_check.txt` 里的核对脚本 |
| 全套自检 rc=0 | `bash run_all_checks.sh`（末行结论：全部通过） | 记录值，rc=0 |

### 6.2 如何区分复现和观察？

**复现**需要给出输入、操作和可重复核对的结果。**观察**只说明某次采样看到了什么，不推断其他时刻也一样。[案例集](../incidents.md)新增的 6 个案例都按现象、根因、修复方法和证据展开，每个案例都有文件、行号或命令可查。

以[案例 ⑪](../incidents.md#digest)为例：[摘要实验](../evidence/evidence_sha_probe.txt)先记录文件的 SHA-256，再追加一行并重算，旧摘要不再匹配。这复现了文件被改写后证据失效的机制。第 4 节的部署记录则是一次观察：采样时文件摘要仍与台账一致。不能据此声称部署环境发生过这次故障，也不能保证以后不会发生。

### 6.3 有没有违反脱敏红线

**没有。** 自查口径与结果：

| 红线 | 结果 |
| --- | --- |
| 真实密钥 / token / 账号 | 无。全文不出现任何凭据文件路径；只到「本机凭据文件（不随仓公开）」的「存在」，不读内容 |
| 个人 个人即时通讯号 / 会话 ID | 无。手册副本路径一律写 `<IM_CHANNEL_HOME>`；审计事件按 `task_id` 指认，不带 sender 字段值 |
| 某个人游戏语料正文 | 无。本仓库只讲检索层机制 |
| 某个人金融项目的标的 / 账本数据 | 无。只把「某个人金融数据项目」列为架构里的一层 |
| 第三方版权 | 手册只引用 8 句 ≤30 字短句并注明出处；Apache-2.0 声明保留在 `README.md` 与 `NOTICE` |

### 6.4 不包含的内容及原因

| 没写的内容 | 原因 | 说明 |
| --- | --- | --- |
| 手册章节正文（除 8 句短句外的任何原文） | 版权 | Apache-2.0 允许引用但仍不整章搬运；短句逐句核对过 |
| 验收路径正则的**改法**（放宽到非 ASCII） | 修改范围 | `<HOME>/astrbot/data` 不在该次验证可写范围内；只在本仓库侧规避，建议见[案例 ⑥](../incidents.md#path) |
| pytest 的运行结果 | 环境未验证 | 环境没有 pytest，且不允许安装 —— 文档里如实写明缺失与等价跑法，实际运行的是 unittest |
| foreman 侧 `acceptance.py` 的源码副本 | 修改范围 + 无必要 | 只引用其 `:117-120` 的位置与行为 |
| 生产台账里其它任务的事件内容 | 与学习无关 + 脱敏 | 只引用 T-20261114-11 / T-20261114-12 两条作为证据指针 |
| 知识库原文、某个人金融项目的快照 | 脱敏 + 与本任务无关 | 分别归 `<GAME_KB>/` 与 `<FIN_PROJ>/` |
| 新增第 12 条及以后的踩坑 | 未验证 | 只收录能用源文件或运行输出复核的案例 |

### 6.5 唯一阻塞验证的因素：路径字符集

当时任务卡的验收串是：

```
personal-agent-lab/docs/99-交付自检.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照
```

用生产侧的判定函数直接跑，这个判据串的结果是：

```
-> verdict='fail'  acceptance_ok=False  reason='acceptance_invalid'
```

原因：验收路径段要过正则 `^[A-Za-z0-9_\-./~]{1,200}$`，**中文字符一个都不收**，
所以「99-交付自检.md」这个文件名在**读文件之前**就被判成非法判据 —— 产物合不合格根本没被问到
（证据见 `docs/evidence/path_regex_probe.txt`，以及踩坑⑥）。

**当时的解决方案**：同时生成一份内容相同、文件名为 ASCII 的副本
`docs/99-delivery-selfcheck.md`。判据串指向哪一份都能满足内容要求：

- 指向 `personal-agent-lab/docs/99-delivery-selfcheck.md` → 路径合法，判据按内容逐条判（可过）；
- 仍指向 `personal-agent-lab/docs/99-交付自检.md` → 仍会因路径含中文判 `acceptance_invalid`（需改判据串）。

**两种解决思路**：① 把验收路径改成 ASCII 文件名 `personal-agent-lab/docs/99-delivery-selfcheck.md`；
② 放宽生产侧路径正则（当时未改动）。
当时未修改 `<HOME>/astrbot/data` 的任何文件。

**补记（2026-11-14 晚，T-20261114-28；-27 曾被拦截）：ASCII 路径已通过自动复验。**
把判据串换成 ASCII 路径 `personal-agent-lab/docs/99-delivery-selfcheck.md` 后，用**生产侧判定函数**
（`<HOME>/astrbot/data/tasks/acceptance_spec.py`）与 **foreman-plane CLI**
（`foreman-plane verify --acceptance ...`）双路实跑，结果一致：
`acceptance_ok=True`、`reason=None`，产物路径
`<WORKSPACE>/personal-agent-lab/docs/99-delivery-selfcheck.md`。
同一判据串换成中文路径仍为 `acceptance_invalid`（反面对照，见复验索引的中文对照）。
**完整命令、真实输出、产物 sha256 见[复验索引](path-check.md)**。

**当时的约定（现已改为单一正文）**：验收路径段必须全 ASCII（契约正则不收非 ASCII），
中文名只作可读副本保留；`docs/99-交付自检.md` 与 `docs/99-delivery-selfcheck.md`
两份内容**逐字一致**，**改一份就同步另一份**（改完 `md5sum docs/99-*.md` 复核）。

### 6.6 检查摘要

1. **可核查性**：结论均指向文件、行号或可复跑的命令（第 6.1 节）。
2. **完整性**：案例均有现象、原因、修复方法和证据，无待补内容；已标明唯一的不确定项（第 6.2 节）。
3. **隐私与版权**：不含密钥、账号、会话 ID、游戏正文或私人金融数据，保留版权声明（第 6.3 节）。

当时尚无远端（`git remote` 为空），没有推送；写入范围为 `personal-agent-lab/` 及其子目录。
