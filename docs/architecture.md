# 一张任务卡如何变成可验证的结果

[文档导航](README.md) · 下一篇：[11 个故障案例](incidents.md)

假设一个程序报告「已完成」，但找不到它应该写的文件。先看三处：任务卡约定的路径、进程退出码 `rc`、验收器读取文件后的结果 `acceptance_ok`。最后一项才回答「文件符合要求吗」。

**可复现范围**：图中任务卡到台账的部分由 [示例脚本](../examples/fake-agent/run_demo.sh) 调用 foreman-plane（L1）演示。执行体是实际运行任务的程序，这里用 Python 脚本代替模型。后两步来自使用 DeepSeek Harness（DSH）和 AstrBot 的私人部署，不在演示中运行。`foreman-plane/` 指[同一系统单独发布的治理层](https://github.com/Anthony-Vivalink/foreman-plane)，其他路径见[来源与占位符](README.md)。

## 1. 数据流全景

图中的 `verdict` 是任务的最终判断。`blocked` 是依赖检查未通过，任务还没有开始。JSONL 是每行记录一个 JSON 对象的文本格式。

```
任务卡(文本)
   │  解析【id】【depends_on】【needs_api】【验收】
   ▼
依赖闸门 ──(不通过)──▶ 台账: blocked 事件 ──▶ 回到任务图等上游
   │ (通过)
   ▼
执行体(subprocess, argv 无 shell, 有超时)
   │  写出文件
   ▼
产物(文件 + 路径判据)
   │  调度器按原任务卡检查文件
   ▼
验收判定 → verdict(pass/fail)
   │
   ▼
台账(append-only JSONL: dispatch → running → done)
   │
   ▼
定时查询台账，向收件人报告结果
   │
   ▼
更新记忆（去重 → 移出超额条目 → 重建知识库 → 检查）
```

---

## 2. 如何核对每一步

### ① 提交任务：从文本里读出要检查的字段

- 任务卡是**纯文本**，四个标记可出现在任意位置，其余正文原样交给执行体。
  证据：`foreman-plane/src/foreman_plane/contract.py:51-68`（四种标记的正则）、[示例任务卡](../examples/fake-agent/task_card.md)。
- **解析永不抛异常**：标记存在但取不出合法值时，报告成 `*_unparsed`，**绝不**当成「没有依赖」。
  证据：`foreman-plane/src/foreman_plane/contract.py:19-22`（模块文档字符串原文：「never as "no dependency", which would silently disable a hard gate」）。
- 任务 id 必须是**真实日历日**：`T-20260230-01` 这种不存在的日期会被判非法。
  证据：`foreman-plane/src/foreman_plane/contract.py:88-110`（`_valid_ymd` + `is_valid_task_id`）。
- DSH 侧另有一套解析（供插件用）：`<HOME>/astrbot/data/tasks/task_ledger.py:516`（`parse_task_card`）、`:667`（`build_dispatch_audit_payload`）。
- 实测：判据串在 `dispatch` 事件里被**逐字**记下来，后面所有判定都以它为准。
  证据：[演示日志](../examples/fake-agent/demo_run.log) 第 6 节 `dispatch` 事件含 `"acceptance": "out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环"`。

### ② 依赖闸门：两级依赖，第一条匹配即生效

- **硬依赖 `depends_on`（不满足就停止）**：上游必须 `status ∈ (done, cancelled)` **且** `verdict == pass` **且** `acceptance_ok` 不是 False，三条全过才放行。
  证据：`foreman-plane/src/foreman_plane/gate.py:148-179`。
- **软依赖 `needs_api`（只记录缺失）**：产物不存在**不拦**，只置 `needs_api_pending`。
  证据：`foreman-plane/src/foreman_plane/gate.py:181-193`。
- 闸门有 7 个拒绝理由（`task_id_missing` / `dependency_unparsed` / `dependency_cycle` / `dependency_unknown` / `dependency_pending` / `dependency_failed` / `dependency_unaccepted`），**fail-closed**：解析不出来就拒派。
  证据：`foreman-plane/src/foreman_plane/gate.py:24-31`。
- 实测：依赖一个从未派单的任务 → `blocked: dependency_unknown`、`missing: T-20261114-9009`、退出码 2，且**产物根本没生成**。
  证据：[演示日志](../examples/fake-agent/demo_run.log) 第 4 节 + 第 10 节（`out/` 下没有 `blocked_note.md`）。

### ③ 执行：用子进程启动程序

- 命令模板来自 `agents.json` 或内置 agents（claude / codex / dsh / generic），模板里必须有 `{task}` 这个模板变量。
  证据：`foreman-plane/src/foreman_plane/config.py:34-39`（内置表）、`foreman-plane/src/foreman_plane/runner.py:83-110`（模板切分与模板变量替换）、`examples/fake-agent/agents.json`。
- 执行用 **argv 列表、不走 shell**，超时返回 124、可执行文件不存在返回 127。
  证据：`foreman-plane/src/foreman_plane/runner.py:151-200`。
- 执行体**不知道**自己被判合格与否，它只负责产出文件。
  证据：`examples/fake-agent/fake_agent.py`（全文不 import `foreman_plane`，只按任务卡造文件）。

### ④ 文件位置：路径相对于工作目录（workdir）

- 验收串里的相对路径，按**派单时的 workdir** 解析，不是按执行体当时的 cwd。
  证据：`foreman-plane/src/foreman_plane/acceptance.py:75-79`。
- 本仓库的演示把 workdir 固定在 `examples/fake-agent/`，所以产物落在 `examples/fake-agent/out/`。
  证据：[演示日志](../examples/fake-agent/demo_run.log) 第 10 节的 `ls -l` 输出。

### ⑤ 验收判定：客观判据，判定权在调度器

- 支持四种判据 `min_bytes` / `sha256` / `contains` / `exit_code`，多条 **AND**；未知判据 **fail-closed**。
  证据：`foreman-plane/src/foreman_plane/acceptance.py:57-140`。
- verdict 映射：`acceptance_ok == False` → `fail`；否则 `rc == 0` → `pass`；`rc != 0` 但判据里钉了 `exit_code=` → `pass`；其余 → `fail`。
  证据：`foreman-plane/src/foreman_plane/runner.py:347-356`。
- DSH 另有一份判据实现，负责判定 DSH 任务。它对 `contains` 还支持去除成对引号，与 L1 的严格匹配不同（案例 ①）。下文的比对对象是 DSH 实现与本仓库参考实现，不是 L1。
  证据：`<HOME>/astrbot/data/tasks/acceptance_spec.py:4-19`（自述「同语义实现，不是包装、不是转发」）、`:21-31`（判据语义）、`:310-323`（`verify`）。
- 调度器直接检查文件，不读取执行体的自评：
  证据：[演示日志](../examples/fake-agent/demo_run.log) 第 9 节 —— `exists ok=True`、`min_bytes expected=400 actual=449 ok=True`、两条 `contains` 均 `ok=True`。
- 本仓库把这份语义抽成可独立测试的实现，并与外部实现逐样本比对：**18 样本 0 差异**。
  证据：[比对记录](../packages/acceptance/parity_output.txt)；`python3 -m unittest discover -s packages/acceptance` → `Ran 42 tests ... OK`。

### ⑥ 台账：只追加，不修改

- 台账是 JSONL，一行一个事件，**只 append**，写完 `flush` + `fsync`。
  证据：`foreman-plane/src/foreman_plane/ledger.py:33-60`。
- 事件流折叠成每任务一个状态，闸门据此判断「依赖满足了吗」。
  证据：`foreman-plane/src/foreman_plane/ledger.py:84-165`（`states` / `is_dependency_satisfied`）。
- 示例中一次调度产生三条事件：`dispatch` → `running` → `done`（`verdict=pass, acceptance_ok=true, exit_code=0`）。
  证据：[演示日志](../examples/fake-agent/demo_run.log) 第 6 节。
- 幂等：同一任务 ID **只能正式调度一次**，重复派单被 `duplicate_task` 拒绝。
  证据：`foreman-plane/src/foreman_plane/ledger.py:222-238`（`is_already_dispatched` 只认 `dispatch` 事件）、[演示日志](../examples/fake-agent/demo_run.log) 第 3 节。
- DSH 侧另有一本 append-only 台账：`<HOME>/astrbot/data/tasks/task_ledger.py:250`（`append_event`）。**两本台账互相不可见**：只看一本会系统性漏判，见 [故障案例](incidents.md)。

### ⑦ 回访结论：把「完成」翻译成「收件人收到」

- 调度器说完成 **不等于** 收件人收到；出站链路要单独验。
  证据：`<HOME>/astrbot/data/handoff/e2e_push.py:1-5`（端到端自检：让 AstrBot 主动通过即时通讯渠道发送一条私信）；判读手册 `<HOME>/astrbot/data/handoff/SELF_CHECK.md:1-20`。
- 一条命令出 8 段体检表，退出码 0=正常 / 1=有红项 / 2=有黄项。
  证据：`<HOME>/astrbot/data/handoff/self_check.sh:1-17`（用法与退出码口径）。
- 回访是**持久化定时任务**，落在 `data_v4.db` 的 `cron_jobs` 表，`persistent=1`，因此跨 AstrBot 重启存活。
  证据：本机 `sqlite3 file:<HOME>/astrbot/data/data_v4.db?mode=ro 'select name,persistent,status from cron_jobs'` → 4 条，`persistent` 全为 1，`status` 含 `scheduled` / `completed`；其中两条是本仓库相关的回访任务。

### ⑧ 记忆更新：去重 → 移出超额条目 → 重建知识库 → 检查

- 记忆写入**只有一个入口**，写完自动走去重、下沉、重建、体检四步。
  证据：`<HOME>/astrbot/data/memory/memory_writer.py:352`（`append`，唯一入口）、`:197`（`find_duplicate`）、`:287`（`demote_overflow`）、`:324`（`rebuild_kb`）、`:342`（`post_write`）。
- 会话启动时载入记忆摘要（L0）的逻辑抽成公共模块，两侧插件共用。
  证据：`<HOME>/astrbot/data/memory/memory_l0.py:98`（`build_l0`）。
- 一次检查有四项会影响结果；**退出码只看前四项**，第五项是「只报不阻断」。
  证据：`<HOME>/astrbot/data/memory/healthcheck.py:15-16`（退出码口径）、`:90`（`main`）、`:131`（注释：第五项是 report_only）。
- 沉淀下来的每条记忆都带来源标注，事后能追到它是怎么来的。
  证据：`<HOME>/astrbot/data/memory/MEMORY.md`（每条结尾的 `⟨来源:…⟩` 标注格式）。

---

## 3. 贯穿全链路的三条原则

| 原则 | 含义 | 证据指针 |
| --- | --- | --- |
| **客观判据 > 执行体自报** | 判定只认产物上的判据，执行体说什么不算 | `foreman-plane/src/foreman_plane/runner.py:311-315`（判定时用的是 `card.acceptance` + 磁盘上的文件，不是执行体 stdout）；[演示日志](../examples/fake-agent/demo_run.log) 第 9 节 |
| **解析不出来就拒派（fail-closed）** | 「取不到」永远不等于「没有」 | `foreman-plane/src/foreman_plane/gate.py:130-136`（`dependency_unparsed` → 拒派）；`foreman-plane/src/foreman_plane/contract.py:19-22`；`<HOME>/astrbot/data/tasks/acceptance_spec.py:53-54`（空 `contains` 判不通过） |
| **台账只追加** | 历史结论不可改，只能追加新事件 | `foreman-plane/src/foreman_plane/ledger.py:33-60`；`<HOME>/astrbot/data/tasks/task_ledger.py:250` |

---

## 4. 三个容易误读的信号

1. **调度器说「已完成」**：调度器只保证「产物在、判据过了」，不保证「收件人收到了」——那是两件事，各有各的验法（见环节 ⑦）。
2. **台账只有一个**：本机有**两本**互不可见的台账（foreman-plane 的 artifacts / dsh 的台账），只看一本会漏掉接管层的假失败。
   证据：本机 `foreman-plane` 的产物目录 `<HOME>/foreman-tasks/home/artifacts/` 与 dsh 台账目录 `<HOME>/astrbot/data/tasks/` 并存，互不读取。
3. **「没报错」不等于「判据过了」**：执行体 rc=0 只说明它自己觉得成功；判据是独立重算的。
   证据：`foreman-plane/src/foreman_plane/runner.py:347-356`（verdict 的三条分支里，`acceptance_ok == False` 优先于 rc）。

> 继续阅读：[故障案例](incidents.md) ④、⑧ 分别解释重复调度与产物缺失；[手册对照](handbook.md) 第 4、5 组讨论两本台账与消息送达。
