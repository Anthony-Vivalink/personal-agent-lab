# 从运行示例到排查故障

[回到首页](../README.md) · [实验输出](evidence/README.md) · [历史档案](archive/README.md)

| 要回答的问题 | 从这里开始 |
| --- | --- |
| 同样是返回 2，哪一次可以重试？ | [故障案例](incidents.md#blocked) → [演示脚本](../examples/fake-agent/run_demo.sh) 第 3–5 步 |
| 怎么确认任务真的写出了文件？ | [任务流程图](architecture.md) → [任务卡](../examples/fake-agent/task_card.md) → [示例日志](../examples/fake-agent/demo_run.log) 第 9–10 步 |
| 为什么检索结果看似齐全，却引用了错误材料？ | [分段核验](incidents.md#union)和[集合约束](incidents.md#filter) |
| 从单机迁移到平台，需要重新考虑哪些选择？ | [与《AI Agent Handbook》的八组对照](handbook.md) |

## 如何核对结果

在仓库根目录运行 `bash examples/fake-agent/run_demo.sh` 可单独观察调度过程。入口会寻找 `FOREMAN_PLANE_CLI` 指定的程序，再尝试 `PATH` 中的 `foreman-plane` / `gongtou` 和常见虚拟环境。每次重建示例目录下的 `.foreman-home/` 和 `out/`，忽略外部 `FOREMAN_HOME` 和旧的 `KEEP_LEDGER`，拒绝清理符号链接。请在可信工作目录中串行运行。

1. **先看任务 ID。** [上游](../examples/fake-agent/task_card_upstream.md) 9002 先运行，[下游](../examples/fake-agent/task_card.md) 9001 随后执行。两者应有 `dispatch → running → done` 事件和各自的文件。`dispatch` 表示任务正式进入调度流程。
2. **再看失败原因。** [缺依赖的任务](../examples/fake-agent/task_card_blocked.md) 9003 需要不存在的 9009，台账只记录 `blocked`，不应出现 `out/blocked_note.md`。脚本检查第 3–5 步的退出码均为 2，并逐步核对 `duplicate_task`、`dependency_unknown`、`dependency_unknown`；任何一次原因不符都会中止。
3. **最后查文件。** 第 9 步独立检查 `out/analysis_note.md`。`min_bytes` 计 UTF-8 字节而不是汉字数；`contains` 看文件内容，不看标题格式。`actual=None` 不等于未命中，参见[案例 ⑩](incidents.md#actual)。

### 试一次失败，不改任何文件

演示结束后，保持文件不变，把字节门槛设置为比文件实际大小多 1 字节：

```bash
n=$(wc -c < examples/fake-agent/out/analysis_note.md)
"${FOREMAN_PLANE_CLI:-foreman-plane}" verify --base-dir examples/fake-agent \
  --acceptance "out/analysis_note.md::min_bytes=$((n + 1))::contains=结论::contains=闭环"
```

这里需要 CLI 在 `PATH` 中，或提前导出 `FOREMAN_PLANE_CLI`。若文件是 449 字节，门槛就是 450 字节。CLI 应当返回 `acceptance_criterion_failed`，退出码为 3。关键词仍然都在；只差 1 字节，整个验收就失败了。

再用参考实现检查同一文件：`python3 packages/acceptance/acceptance_spec.py "out/analysis_note.md::min_bytes=$((n + 1))" 0 examples/fake-agent`。命令中的 `0` 是被检查程序的退出码。参考实现打印 JSON，`ok=true` 时退出 0，`ok=false` 时退出 1，所以同一个大小错误在这里返回 1，而在 `foreman-plane verify` 中返回 3。

### 写自己的判据

- 示例使用 `路径::条件=值`，多个条件全部满足才通过。路径按任务的工作目录解析，使用 ASCII 文件名，标题可以用中文。字符集为 `^[A-Za-z0-9_\-./~]{1,200}$`，历史限制见[路径复验](archive/path-check.md)。
- `contains` 的值不要加引号。L1 按字面量搜索；[参考实现](../packages/acceptance/acceptance_spec.py)先按原样搜索，失败后再试去掉一对引号，空值不通过。详见[案例 ①](incidents.md#quotes)。
- 路径格式检查不是安全隔离。模拟执行程序另外拒绝绝对路径、`~`、`..`、解析后越界的链接和多个硬链接指向的文件；它不能防御并发换链。

### 为什么比对可能跳过？

`bash run_all_checks.sh` 依次运行单测、演示和可选比对。演示失败即停止，避免拿旧文件或两边同时缺失的文件作比较。[比对脚本](../packages/acceptance/parity_check.py)读取刚生成的非空文件，用实际字节数 N、N+1 测试边界，并从同一份内容计算 SHA-256。比对还需要一份能导入的可信 Python 实现。默认位置是 `$HOME/astrbot/data/tasks/acceptance_spec.py`，可用 `ACCEPTANCE_REFERENCE` 指定其他实现。没有该模块就显示 `[skip]`，不影响公开单测和 CLI 演示。该比对不等于测试了所有 L1 行为。

## 来源与占位符

案例按源文件位置、命令或实验输出标注依据。[历史终端节选](archive/demo-transcript.md)与[探针](evidence/README.md)记录了当时的版本；采集期行号不保证适用于新版。标注为私人部署的内容只能用于理解观察方法，不能由克隆仓库独立复现。

| 标记 | 含义 |
| --- | --- |
| `<WORKSPACE>` / `<HOME>` | 工作区根目录 / 个人主目录 |
| `<GAME_KB>` / `<GAME_KB_WB>` | 私人语料库 / 写回收件箱 |
| `<FIN_PROJ>` | 私人金融数据项目 |
| `<IM_CHANNEL_HOME>` / `<IM_OUTBOX>.py` | 即时通讯会话目录 / 出站队列模块 |
| `<AGENT_SERVICE>` | 宿主系统服务名 |
| `<CRON_TABLE>` / `<CRON_DIR>` | 系统定时任务表 / 定时任务目录 |
