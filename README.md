# personal-agent-lab

先读[踩坑实录](docs/07-踩坑实录.md)里的检索泄漏、重复派单与 WAL 误判，再看[外部锐评与处置](docs/10-外部锐评.md)。演示只验证调度与判据链路：假执行体按判据生成文本，不读上游数据，不能证明分析正确。

> **历史示例采集时间**：2026-11-14 19:00–19:20（Asia/Shanghai）。
> **采集方式**：① 在本机真实执行 `bash run_all_checks.sh`（判据单测 → 与外部实现逐样本比对 → fake-agent 闭环演示），原始输出留在 `examples/fake-agent/demo_run.log` 与 `packages/acceptance/parity_output.txt`；
> ② 对本机既有文件一律用 `grep -n` / `sed -n` 定位行号，下文每条结论后面跟一个证据指针（`文件:行号` / 目录 / 某次真实运行的输出行）。
> 指不出来的结论**一律不写**。

---

## 0. 读法：占位符约定（公开前脱敏）

本仓库按「可公开的学习仓」整理：文中凡指向**本机真实路径**的地方，统一写成占位符，脚本里的路径一律由环境变量或自身位置推导。

| 占位符 | 含义 |
| --- | --- |
| `<WORKSPACE>` | 本机工作区根目录（个人 agent 各项目的所在目录） |
| `<HOME>` | 本机用户主目录（agent 宿主的数据目录在这里） |
| `<GAME_KB>` / `<GAME_KB_WB>` | 某个人游戏语料库项目目录 / 其写回收件箱目录 |
| `<FIN_PROJ>` | 某个人金融数据项目目录 |
| `<IM_CHANNEL_HOME>` | 某即时通讯通道的工作目录（目录名含会话 ID，一律脱敏） |
| `<IM_OUTBOX>.py` | 统一出站队列模块（L3 私有绑定侧，不随仓公开） |
| `<AGENT_SERVICE>` | agent 宿主的系统服务单元名 |
| `<CRON_TABLE>` / `<CRON_DIR>` | 系统定时任务表文件 / 系统 cron 目录 |

**替换规则**：路径**只换写法，不删结论、不删证据行**；所有判据结论与证据指针原样保留。

---

## 1. 这是什么，为什么不做成产品（定位：公开的学习仓）

这是一份**个人学习用**的沉淀：把本机这套 personal agent 的真实做法写成「能读懂 + 能跑通一次」的东西。

**为什么不做产品：**

- 这套东西的**大部分价值不在代码里，在「什么时候该信什么」的口径里**。比如「派单方说合格不算数，只有产物上的客观判据才算数」——这句话本身没有一行代码，但它是本仓库所有取舍的根。
- 它的**运行前提是个人私有绑定**：一个即时通讯通道、一套本机目录约定、一堆个人数据。这些东西一旦产品化就要抽象、抽象就会失真。
- 它的**失败模式是「假通过」**：一个判据写错、一个集合过滤漏了、一个兜底逻辑把空集合兜成通过 —— 表面全绿，实际结论是假的。学习材料最怕这个，所以宁可只沉淀**能当场复跑**的那部分。

定位：**可公开的学习笔记 + 可运行的最小示例**。不是产品、不做发布物。2026-12-18 首次公开：<https://github.com/Anthony-Vivalink/personal-agent-lab>。

---

## 2. 这套 agent 的三层图

```
┌─ L1 治理平面（foreman-plane —— 本套实现中「已公开」的那部分，MIT）─┐
│  派单 → 依赖闸门 → 执行 → 产物 → 验收判定 → 台账 → 状态折叠         │
│  独立于 agent harness，零第三方依赖，一个进程一个文件                 │
│  ⚠ foreman-plane 不是外部第三方参照，它就是这套 personal agent 的     │
│    L1 层，只是把这一层单独抽出来开源（MIT / PyPI / GitHub）           │
└───────────────────────────────────────────────────────────────────┘
                              ▲ 派单 / 回执
┌─ L2 运行时（本机）─────────────────────────────────────────────────┐
│  任务卡解析 → DSH 执行体 → agent 宿主插件 → 定时回访                │
└───────────────────────────────────────────────────────────────────┘
                              ▲ 通道 / 数据 / 密钥
┌─ L3 本机私有绑定（不可开源）────────────────────────────────────────┐
│  即时通讯通道 · 某个人金融数据项目 · 某个人游戏语料 · 密钥与网关      │
└───────────────────────────────────────────────────────────────────┘
```

| 层 | 是什么 | 证据指针 |
| --- | --- | --- |
| **L1 治理平面** | `foreman-plane` v0.3.0，MIT，零第三方依赖，独立于 agent harness；**是本套实现自身的一层**（已单独开源的那部分） | `foreman-plane/pyproject.toml:6-11`（name/version/license，本机在 `<WORKSPACE>/foreman-plane/`）；`foreman-plane/src/foreman_plane/runner.py:240-343`（`Dispatcher.dispatch` 串起全流程） |
| **L2 运行时** | 任务卡 → 执行体 → 插件 → 回访。插件侧只做「派单 + 回执 + 审计」，判定权在 L1 | `<HOME>/astrbot/data/plugins/astrbot_plugin_dsh_task/main.py`（4481 行，只作架构参考，本仓库不复制其代码）；`<HOME>/astrbot/data/tasks/task_ledger.py:516`（`parse_task_card`） |
| **L3 本机私有绑定** | 即时通讯通道、某个人金融数据项目、某个人游戏语料、密钥/网关（**不可开源**） | `<WORKSPACE>/shared/<IM_OUTBOX>.py`（统一出站队列）；`<WORKSPACE>/<FIN_PROJ>/`、`<GAME_KB>/`；本机凭据文件（不随仓公开，仅证明存在，内容不读不写） |

**本仓库不包含**：L1 的源码（**同一套实现中已单独开源的那部分**，本仓库只引用它的 CLI 与语义）、L2 的插件代码、L3 的任何数据与密钥。
本仓库只包含：**一份学习笔记 + 一个能真跑通的最小闭环 + 一份可独立测试的判据实现**。

---

## 3. 仓库里有什么

```
personal-agent-lab/
├── README.md                    ← 本文件
├── LICENSE                      ← 本仓库许可（MIT）
├── NOTICE                       ← 第三方材料的出处与许可声明
├── .env.example                 ← 环境变量样例（只占位，无真实值）
├── run_all_checks.sh            ← 一条命令跑完本仓库全部自检
├── docs/
│   ├── 00-架构总览.md            ← 数据流全景，每条结论带证据指针
│   ├── 07-踩坑实录.md            ← 11 条本机真实踩坑（现象→根因→修法→证据）
│   ├── 08-与手册对照.md          ← 与《AI Agent Handbook》8 组对照
│   ├── 09-开源切分与脱敏清单.md   ← 三档切分 / 脱敏清单 / 分阶段计划（公开前必读）
│   ├── 10-外部锐评.md            ← 评审原文与处置表
│   ├── 99-交付自检.md            ← 中文入口
│   ├── 99-delivery-selfcheck.md ← 历史自检正文（唯一一份）
│   ├── 99-delivery-selfcheck-reverify.md ← 路径复验索引
│   └── evidence/                ← 探针原始输出留档（.txt，可原样复跑；本机路径已占位符化）
├── packages/
│   └── acceptance/
│       ├── acceptance_spec.py    ← 验收判据参考实现（与外部实现逐样本核对）
│       ├── parity_check.py       ← 与外部实现逐样本比对的护栏
│       ├── test_acceptance_spec.py ← 33 条判据单测
│       ├── test_fake_agent.py    ← 9 条执行体与脚本回归测试
│       └── parity_output.txt     ← 比对结果留档
└── examples/
    └── fake-agent/
        ├── fake_agent.py        ← 不依赖 DSH 的最小假 agent
        ├── agents.json          ← foreman-plane 的 agent 定义
        ├── task_card*.md        ← 三张任务卡（上游 / 主任务 / 被拦）
        ├── run_demo.sh          ← 闭环演示脚本
        ├── demo_run.log         ← 真实终端输出留档
        └── out/                 ← 每轮重建的产物，不纳入 Git
```

---

## 4. 怎么跑

前置：`python3`（无第三方依赖）、`foreman-plane` 的 CLI（脚本会自动在 `PATH` 与常见 venv 位置里找，也可用 `FOREMAN_PLANE_CLI=/path/to/foreman-plane` 指定）。
找不到 CLI 时脚本会打印明确的 `foreman-plane CLI not found` 并以退出码 127 结束；逐样本比对的外部基准可用 `ACCEPTANCE_REFERENCE=/path/to/acceptance_spec.py` 覆盖（默认取 `$HOME/astrbot/data/tasks/acceptance_spec.py`，不存在则该项跳过并明确提示）。

```bash
# 全套自检（单测 + 闭环演示 + 可选的逐样本比对）
bash run_all_checks.sh

# 只跑闭环演示
bash examples/fake-agent/run_demo.sh

# 只跑公开单测（与 GitHub Actions 相同，无需 CLI、私有基准或 pytest）
python3 -m unittest discover -s packages/acceptance -v
```

**运行前请确认**：演示每次清空 `examples/fake-agent/` 下的 `.foreman-home/` 和 `out/`，请勿在里面存个人文件，也不要并行运行。脚本忽略外部 `FOREMAN_HOME` 与旧的 `KEEP_LEDGER`，拒绝清理指向别处的符号链接。
配置、派单、台账与独立验收的退出码必须逐步符合预期（第 3–5 步应为 2）；否则自检非零退出。只有演示成功才用新产物跑比对。遇到 `[skip]` 时，“全部通过”仅指已执行项，不代表完成比对。[CI](.github/workflows/checks.yml) 只跑单测。

### 4.1 命名与验收约定（写死，不许含糊）

1. **验收路径段必须全 ASCII**：生产侧契约正则 `^[A-Za-z0-9_\-./~]{1,200}$`
   （`<HOME>/astrbot/data/tasks/acceptance_spec.py:91`）**不收任何非 ASCII 字符** ——
   路径里只要有一个中文文件名，判据在**读文件之前**就被判 `acceptance_invalid`，
   产物再合格也没用（坑见 `docs/07-踩坑实录.md` ⑥）。
   验收串指向 [ASCII 正文](docs/99-delivery-selfcheck.md)；中文入口不再复制内容，见[复验记录](docs/99-delivery-selfcheck-reverify.md)。
2. **路径字符集不是安全边界**：`_check_path` 保持兼容；`fake_agent.py` 以工作目录为写入边界，拒绝绝对路径、`~`、`..`、解析后越界及多硬链接文件。请在可信工作目录使用，这不是对抗并发换链的系统级沙箱。
3. **`contains` 的值一律不带引号**：`contains="中文串"` 会先按带引号的字面量去找；
   生产侧虽有「剥两端成对引号」的兜底（`acceptance_spec.py` 的 contains 分支），
   但规范仍以**不带引号**为准。
4. **每条结论必须带本机证据指针**（文件:行号，或能原样复跑的命令）；
   指不出来的一律不写 —— 这是本仓库唯一不许商量的硬纪律。

---

## 5. 一键跑通（真实终端输出）

以下为历史演示节选；当前多打印逐步退出码。下面是 `bash examples/fake-agent/run_demo.sh` 在本机的真实输出（原文节选，完整版见 `examples/fake-agent/demo_run.log`；**本机路径已按第 0 节的占位符约定脱敏**，输出内容与结论未改）：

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

**这段输出证明了四件事**（每件都能在本仓库里复跑）：

1. **闭环是真的**：派单 → 闸门放行 → 执行体产出真实文件 → 派单方用同一张任务卡的判据独立判定 → 台账落下 `dispatch/running/done` 三条事件。对应证据：`foreman-plane/src/foreman_plane/runner.py:240-343`。
2. **判定权不在执行体手里**：`fake_agent.py` 自己也会打印一份自查回执，但第 9 步的判定是派单方重算的；`fake_agent.py` 里没有 import `foreman_plane`，两边只共用**同一张任务卡**。
3. **闸门是 fail-closed 的**：依赖不存在 → `dependency_unknown` + 退出码 2，产物根本没生成（`out/` 下没有 `blocked_note.md`）。对应证据：`foreman-plane/src/foreman_plane/gate.py:108-201`。
4. **blocked ≠ 已派单**：第 4 步被闸门拦下，第 5 步再派一次**报的还是 `dependency_unknown` 而不是 `duplicate_task`** —— 被闸门拦下的任务从未进入平面，上游通过后可以重新派。对应证据：`foreman-plane/src/foreman_plane/ledger.py:222`（`is_already_dispatched` 只认 `dispatch` 事件）。

判据实现本身也做了**逐样本比对**，下表节选前 10 项，末行为完整统计（`packages/acceptance/parity_output.txt`）：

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

单测：`python3 -m unittest discover -s packages/acceptance` → `Ran 42 tests ... OK`。本机 18 个样本中 17 个共用一份文件，零差异不等于全面等价。

---

## 6. 当前进度

| 目标 | 状态 | 证据 |
| --- | --- | --- |
| README + 架构总览 + 踩坑实录 | 已完成 | 本仓库 `docs/` |
| fake-agent 闭环真跑通 | 已完成 | `examples/fake-agent/demo_run.log`（73 行原始输出） |
| 判据参考实现 + 单测 + 逐样本比对 | 已完成 | `packages/acceptance/parity_output.txt`（18 样本 0 差异）、42 条单测通过（33 条判据 + 9 条回归） |
| 第二轮：踩坑实录续写 | 已完成 | `docs/07-踩坑实录.md` 第二轮新增 ⑥-⑪ 共 6 条（第一轮 ①-⑤ 原样保留） |
| 第二轮：与手册对照 | 已完成 | `docs/08-与手册对照.md` 8 组对照，8 句引用逐句回原文核对 0 不一致 |
| 第二轮：交付自检 | 已完成 | [历史正文](docs/99-delivery-selfcheck.md)（含 pytest 缺失的真实报错、等价跑法与真实输出） |
| 第二轮：判据实现加固 | 已完成 | `packages/acceptance/acceptance_spec.py` 的 contains 分支回填 matched/matched_value（语义未改） |

---

## 7. 故意没写什么（脱敏 / 版权）

本仓库**刻意不包含**以下内容，理由逐条列明：

| 没写的内容 | 原因 | 可核查的线索 |
| --- | --- | --- |
| 任何真实密钥、token、API key、网关鉴权头 | 脱敏红线 | 只证明「本机凭据文件（不随仓公开）」存在，不读其内容 |
| 用户即时通讯号 / 会话 ID | 脱敏红线 | 相关脚本路径里含该数字，引用时统一写成 `<IM_CHANNEL_HOME>` 占位 |
| 某个人游戏语料正文、角色语音、物品描述、剧情原文 | 版权 + 污染风险 | 知识库归 `<GAME_KB>/`，本仓库只讲**检索层的机制**（集合过滤），不抄正文 |
| 某个人金融项目的标的、实盘与模拟账本数据、行情快照 | 脱敏 + 与学习无关 | 该数据归 `<FIN_PROJ>/`；本仓库只把「某个人金融数据项目」列为 L3 的一层 |
| 某自建面板 API 的自签令牌细节（HS256 payload 结构等） | 脱敏红线 | 本仓库不涉及面板调用 |
| `astrbot_plugin_dsh_task/main.py` 的代码 | 架构耦合（依赖 `astrbot.api`），任务明确要求只作参考 | 只在文档里引用它的**位置与行号** |
| 阿里云《AI Agent Handbook》原文 | 版权（Apache-2.0，允许引用但需保留声明） | 只引用 8 句 ≤30 字短句并注明出处，不复制章节正文；核对结果见 `docs/evidence/handbook_quote_check.txt` |
| 验收判据路径含中文时的**修法**（改上游正则） | 授权范围不含 `<HOME>/astrbot/data` | 只在本仓库侧规避（单份 ASCII 正文），改法写进 `docs/07-踩坑实录.md` ⑥ 的「修法」栏 |

---

## 8. 出处与许可

- **foreman-plane**：<https://github.com/Anthony-Vivalink/foreman-plane>，MIT License，v0.3.0。**它是本套 personal agent 实现的 L1 治理平面（同一套实现中已单独开源的那部分）**，不是外部第三方参照。本仓库引用它的 CLI、任务卡契约与验收语义，未复制其源码。
- **阿里云《AI Agent Handbook》**：Apache License 2.0。本机离线副本位于 `<HOME>/astrbot/data/workspaces/<IM_CHANNEL_HOME>/refs/ai-agent-handbook/repo/`（该路径段含本机即时通讯会话 ID，此处脱敏；用 `ls -d <HOME>/astrbot/data/workspaces/<IM_CHANNEL_HOME>*/refs/ai-agent-handbook/repo` 可定位）。本仓库未复制其正文，只引用 8 句 ≤30 字短句并注明出处文件与章节；完整声明见 `NOTICE`。
- 本仓库自身的代码：**MIT License**（见 `LICENSE`），Copyright (c) 2026 Anthony。2026-12-18 首次公开：<https://github.com/Anthony-Vivalink/personal-agent-lab>。
