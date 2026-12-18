# 怎么读演示输出

[文档导航](../README.md) · [运行当前版本](../../README.md) · [完整日志](../../examples/fake-agent/demo_run.log)

2026-11-14 19:00–19:20（Asia/Shanghai），在单机环境运行 `bash run_all_checks.sh`，当时的顺序为单测、比对、演示。当前版本先生成文件再比对，并逐步打印退出码。下列终端节选保留原始措辞；路径和身份标记已脱敏。源文件位置用 `grep -n` / `sed -n` 核对，只有能定位到代码、命令或输出的结论才收录。

## 从成功和拒绝两条路径读台账

```
foreman-plane CLI: <HOME>/foreman-tasks/venv/bin/foreman-plane
== 0. 重置本地实验台账（.../personal-agent-lab/examples/fake-agent/.foreman-home）==
FOREMAN_HOME: .../personal-agent-lab/examples/fake-agent/.foreman-home
ledger: .../personal-agent-lab/examples/fake-agent/.foreman-home/ledger.jsonl
runs_dir: .../personal-agent-lab/examples/fake-agent/.foreman-home/runs
timeout_s: 900
default_agent: generic
agents: claude, codex, dsh, fake, generic

== 1. 上游任务 T-20261114-9002（无依赖，应放行并通过） ==
task_id: T-20261114-9002
ok: True
verdict: pass
acceptance_ok: True
exit_code: 0
[exit_code=0]

== 2. 下游任务 T-20261114-9001（依赖 9002，闸门放行后执行并通过） ==
task_id: T-20261114-9001
ok: True
verdict: pass
acceptance_ok: True
exit_code: 0
[exit_code=0]

== 3. 重复派单 T-20261114-9001（应被 duplicate_task 拦下） ==
task_id: T-20261114-9001
ok: False
blocked: duplicate_task
[exit_code=2]

== 4. 依赖不存在的 T-20261114-9003（应被依赖闸门拦下） ==
task_id: T-20261114-9003
ok: False
blocked: dependency_unknown
missing: T-20261114-9009
[exit_code=2]

== 5. 再派一次 T-20261114-9003（注意：不是 duplicate_task —— blocked 不算已派单） ==
task_id: T-20261114-9003
ok: False
blocked: dependency_unknown
missing: T-20261114-9009
[exit_code=2]

== 6. 台账事件流：T-20261114-9001 ==
{"ts": "2026-11-14T11:01:05.521636+00:00", "event": "dispatch", "task_id": "T-20261114-9001", "actor": "lab", "depends_on": ["T-20261114-9002"], "needs_api": [], "acceptance": "out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环", "needs_api_pending": false, "agent": "fake", "workdir": ".../examples/fake-agent", "force": false, "detail": {...}}
{"ts": "2026-11-14T11:01:05.523232+00:00", "event": "running", "task_id": "T-20261114-9001", "actor": "lab", "agent": "fake", "detail": {"agent": "fake"}}
{"ts": "2026-11-14T11:01:05.547605+00:00", "event": "done", "task_id": "T-20261114-9001", "actor": "lab", "verdict": "pass", "acceptance_ok": true, "exit_code": 0, "duration_s": 0.023, "timed_out": false, "agent": "fake", "acceptance_reason": null, "stderr_tail": "", "detail": {...}}

== 7. 台账事件流：T-20261114-9003（只有 blocked，没有 dispatch）==
{"ts": "2026-11-14T11:01:05.645451+00:00", "event": "blocked", "task_id": "T-20261114-9003", "actor": "lab", "reason": "dependency_unknown", "missing": ["T-20261114-9009"], "notes": ["dependency T-20261114-9009 is not present in the ledger"], "depends_on": ["T-20261114-9009"], ...}

== 8. 台账汇总 ==
T-20261114-9001	done	pass
T-20261114-9002	done	pass
T-20261114-9003	blocked	None

== 9. 独立验收判定（派单方视角，不看执行体回执）==
ok: True
path: .../examples/fake-agent/out/analysis_note.md
  exists: expected=True actual=True ok=True
  min_bytes: expected=400 actual=449 ok=True
  contains: expected=结论 actual=None ok=True
  contains: expected=闭环 actual=None ok=True
[exit_code=0]

== 10. 产物落盘情况 ==
-rw-r--r-- 1 <USER> <GROUP>  449 Nov 14 19:01 analysis_note.md
-rw-r--r-- 1 <USER> <GROUP>  368 Nov 14 19:01 upstream_note.md
```

**四个可以复现的行为**：

1. **任务确实执行**：派单 → 闸门放行 → 执行体产出真实文件 → 调度器用同一张任务卡的判据独立判定 → 台账落下 `dispatch/running/done` 三条事件。对应证据：`foreman-plane/src/foreman_plane/runner.py:240-343`。
2. **判定权不在执行体手里**：`fake_agent.py` 自己也会打印一份自检结果，但第 9 步的判定是调度器重算的；`fake_agent.py` 里没有 import `foreman_plane`，两边只共用**同一张任务卡**。
3. **闸门是 fail-closed 的**：依赖不存在 → `dependency_unknown` + 退出码 2，产物根本没生成（`out/` 下没有 `blocked_note.md`）。对应证据：`foreman-plane/src/foreman_plane/gate.py:108-201`。
4. **blocked ≠ 已派单**：第 4 步被闸门拦下，第 5 步再派一次**报的还是 `dependency_unknown` 而不是 `duplicate_task`** —— 被闸门拦下的任务从未进入平面，上游通过后可以重新派。对应证据：`foreman-plane/src/foreman_plane/ledger.py:222`（`is_already_dispatched` 只认 `dispatch` 事件）。

判据实现本身也做了**逐样本比对**，下表节选前 10 项，末行为完整统计（[逐项结果](../../packages/acceptance/parity_output.txt)）：

```
sample               ok     reason                       一致
plain                True   None                         Y
quoted               True   None                         Y
quoted_cn            True   None                         Y
empty_contains       False  acceptance_criterion_failed  Y
missing_file         False  artifact_missing             Y
sha_mismatch         False  acceptance_criterion_failed  Y
unknown_criterion    False  acceptance_unknown_criterion Y
exit_code_ok         True   None                         Y
exit_code_bad        False  acceptance_criterion_failed  Y
bare_path            True   None                         Y

样本 18 条，差异 0 条
→ 与外部实现逐样本一致（含命中级别归一比对）。
```

评审修订后（非上述采集时刻）的单测：`python3 -m unittest discover -s packages/acceptance` → `Ran 42 tests ... OK`。本机 18 个样本中 17 个共用一份文件，零差异不等于全面等价。

## 当时的实现与边界

下面的行号对应采集时的版本。L1 的命令行工具独立于执行框架，无第三方运行依赖，采用一个进程一个文件的方式。L2 和 L3 的位置只用于解释来源，示例无需这些目录。

| 层 | 是什么 | 证据指针 |
| --- | --- | --- |
| **L1 治理平面** | `foreman-plane` v0.3.0，MIT，零第三方依赖，独立于 agent harness；**是本套实现自身的一层**（已单独开源的那部分） | `foreman-plane/pyproject.toml:6-11`（name/version/license，本机在 `<WORKSPACE>/foreman-plane/`）；`foreman-plane/src/foreman_plane/runner.py:240-343`（`Dispatcher.dispatch` 串起全流程） |
| **L2 运行时** | 任务卡 → 执行体 → 插件 → 回访。插件侧只做「调度 + 状态反馈 + 审计」，判定权在 L1 | `<HOME>/astrbot/data/plugins/astrbot_plugin_dsh_task/main.py`（4481 行，只作架构参考，本仓库不复制其代码）；`<HOME>/astrbot/data/tasks/task_ledger.py:516`（`parse_task_card`） |
| **L3 本机私有绑定** | 即时通讯通道、某个人金融数据项目、某个人游戏语料、密钥/网关（**不可开源**） | `<WORKSPACE>/shared/<IM_OUTBOX>.py`（统一出站队列）；`<WORKSPACE>/<FIN_PROJ>/`、`<GAME_KB>/`；本机凭据文件（不随仓公开，仅证明存在，内容不读不写） |

**本仓库不包含**：L1 的源码（**同一套实现中已单独开源的那部分**，本仓库只引用它的 CLI 与语义）、L2 的插件代码、L3 的任何数据与密钥。
本仓库只包含：**一份学习笔记 + 一个可运行的最小示例 + 一份可独立测试的判据实现**。

## 未包含的材料

| 没写的内容 | 原因 | 可核查的线索 |
| --- | --- | --- |
| 任何真实密钥、token、API key、网关鉴权头 | 脱敏红线 | 只证明「本机凭据文件（不随仓公开）」存在，不读其内容 |
| 即时通讯账号 / 会话 ID | 脱敏红线 | 相关脚本路径里含该数字，引用时统一写成 `<IM_CHANNEL_HOME>` 占位 |
| 某个人游戏语料正文、角色语音、物品描述、剧情原文 | 版权 + 污染风险 | 知识库归 `<GAME_KB>/`，本仓库只讲**检索层的机制**（集合过滤），不抄正文 |
| 某个人金融项目的标的、实盘与模拟账本数据、行情快照 | 脱敏 + 与学习无关 | 该数据归 `<FIN_PROJ>/`；本仓库只把「某个人金融数据项目」列为 L3 的一层 |
| 某自建面板 API 的自签令牌细节（HS256 payload 结构等） | 脱敏红线 | 本仓库不涉及面板调用 |
| `astrbot_plugin_dsh_task/main.py` 的代码 | 架构耦合（依赖 `astrbot.api`），仅供理解架构 | 只在文档里引用它的**位置与行号** |
| 阿里云《AI Agent Handbook》原文 | 版权（Apache-2.0，允许引用但需保留声明） | 只引用 8 句 ≤30 字短句并注明出处，不复制章节正文；核对结果见 [引文核对](../evidence/handbook_quote_check.txt) |
| 验收判据路径含中文时的**修法**（改上游正则） | 本仓库不维护 `<HOME>/astrbot/data` | 只在本仓库侧规避（单份 ASCII 正文），改法写进 [案例 ⑥](../incidents.md#path)的修复建议 |
