# personal-agent-lab

Agent 说「完成了」，磁盘上却没有结果文件。你的程序会把这次任务算作成功吗？

这是给开发和调试 Agent 的人准备的实验仓。你可以不接模型，跑一次任务调度，看程序怎样独立检查文件；也可以从 [18 个故障案例](docs/incidents.md) 找到误判的原因和验证方法。

## 30 秒快速开始

以下命令适用于 Linux，需要 Git、Bash、**Python 3.10 或更高版本**（含 `venv`、`pip`）和 GNU `realpath`。macOS 未验证，`realpath` 需支持 `-e` 和 `-m`。演示使用 [foreman-plane](https://github.com/Anthony-Vivalink/foreman-plane) v0.4.0，不需要模型账号或密钥。

**运行前注意**：演示会清空并重建 `examples/fake-agent/` 下的 `out/` 和 `.foreman-home/`。不要在其中存放自己的文件，也不要在同一份仓库里并行运行。

```bash
git clone https://github.com/Anthony-Vivalink/personal-agent-lab.git
cd personal-agent-lab
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install foreman-plane==0.4.0
bash run_all_checks.sh
```

如果命令行工具不在 `PATH` 中，可以改用 `FOREMAN_PLANE_CLI=/path/to/foreman-plane bash run_all_checks.sh`，把路径换成实际可执行文件。找不到工具时会显示 `foreman-plane CLI not found`，退出码为 127。只想跑单测？用 `python3 -m unittest discover -s packages/acceptance -v`，无需 CLI 或 pytest。

预期看到这些关键行（省略中间输出）：

```text
Ran 42 tests ...
OK
blocked: duplicate_task
blocked: dependency_unknown
blocked: dependency_unknown
  min_bytes: expected=400 actual=449 ok=True
全部通过
```

**为什么被拦了三次还算通过？** 第 3 步重复提交了已经执行的任务；第 4、5 步提交的是同一个缺少上游依赖的任务。脚本不仅检查三次是否都返回 2，还逐次核对 `blocked:` 后的原因。后两次原因相同，说明第一次被拦没有消耗重试机会。其他步骤的退出码也要符合预期，脚本才会成功退出。

如果出现 `[skip]`，表示没有找到可选的外部判据实现，最后一行只指已运行的检查。详见[如何核对结果](docs/README.md)。

### 拿 stage 兜底自己试一次

当工具 shell 丢失收据文件描述符（`os.fstat` 报 `Bad file descriptor`）时，不要裸写最终目录，改用 `stage-path` 计算隔离区地址并只写 stage 副本。下面这段在临时目录里演示：往 stage 写入报告并通过独立验收后，最终目标文件仍未被直接改动（无需模型或外部服务）：

```bash
TMP=$(mktemp -d)
ATT="$TMP/attempt"
FINAL="$TMP/final/report.md"
mkdir -p "$ATT" "$TMP/final"
STAGED=$(foreman-plane stage-path "$FINAL" --attempt-dir "$ATT" --mkdir-parents --json \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["staged"])')
printf 'stage 兜底验证\n' > "$STAGED"
foreman-plane verify --base-dir "$(dirname "$STAGED")" \
  --acceptance "report.md::min_bytes=1::contains=stage"
test ! -e "$FINAL" && echo "final 未被直接改动"
rm -rf "$TMP"
```

这里的 `verify` 只负责独立检查 stage 文件；真正由治理平面把验收通过的 stage 副本发布到最终目标，是在任务提交阶段完成的。如果目录此前被标为 untrusted（未预填副本），必须先从已验证快照拷入完整目录树再覆盖改动文件，不能只在 stage 放改过的几个文件。背景与边界见[案例 ⑱](docs/incidents.md#stage-e2e-budget)和[发布说明](docs/release-notes/2026-12-26-r32.md)。

## 四个核心概念

| 名称 | 在这个例子里是什么意思？ |
| --- | --- |
| 任务卡 | 一份短文本，说明要做什么、依赖谁、结果写到哪里。 |
| 验收判据 | 能由程序复算的条件，例如文件至少有 400 字节，并且包含「结论」。 |
| 闸门 | 启动任务前先查依赖，不满足就记录原因，暂不执行。 |
| 台账 | 只追加、不覆盖的事件记录，用来还原一个任务有没有真正开始和怎样结束。 |

打开[下游任务卡](examples/fake-agent/task_card.md)，找到这行：

```text
【验收】out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环
```

`::` 分隔路径和条件，三个条件必须同时成立。演示第 9 步由 foreman-plane 重新读取文件并检查，不靠写文件的程序自评。**进程退出码为 0、文件符合条件、分析正确，是三个不同的判断。**

**验收语义**：`dsh_task` 和[本仓参考实现](packages/acceptance/acceptance_spec.py)先按原文查找 `contains` 的值，未命中时再去掉一对匹配的引号重试，空值 `contains=` 不通过。演示调用的 `foreman_plane.acceptance` 把引号当作要搜索的字符，空串则总能匹配，所以两边通用的写法是 `contains=结论`，不要加引号或留空。

## 10 分钟阅读路径

1. **前 3 分钟**：读[案例 ④：什么时候可以重试](docs/incidents.md#blocked)和[案例 ⑧：退出成功却没有文件](docs/incidents.md#exit)，对照刚才的输出。
2. **接着 4 分钟**：沿[任务流程图](docs/architecture.md)走一遍，比较[写文件的脚本](examples/fake-agent/fake_agent.py)与[检查文件的参考实现](packages/acceptance/acceptance_spec.py)。
3. **最后 3 分钟**：读[手册对照](docs/handbook.md)第 4、5 组，看看为什么台账记了「已发送」还要检查消息通道。做检索的读者可以改读[并集掩盖漏检](docs/incidents.md#union)和[集合过滤泄漏](docs/incidents.md#filter)。

## 仓库地图

| 入口 | 内容 |
| --- | --- |
| [run_all_checks.sh](run_all_checks.sh) · [.env.example](.env.example) | 检查入口和可选环境变量，脚本不会自动加载 `.env`。 |
| [examples/fake-agent/](examples/fake-agent/) | 三张任务卡、模拟执行程序、演示脚本及历史输出。 |
| [packages/acceptance/](packages/acceptance/) | 判据参考实现、比对脚本与测试。 |
| [docs/](docs/README.md) | 运行说明、故障索引、系统架构和设计取舍。 |
| [docs/evidence/](docs/evidence/README.md) · [docs/archive/](docs/archive/README.md) | 实验原始输出与历史验证、评审、脱敏记录。 |
| [.github/workflows/](.github/workflows/checks.yml) | GitHub Actions 只运行公开单测。 |

## 现状与已知局限

这是同一套个人 Agent 的三层，不是三套产品：

```text
L1 治理平面  foreman-plane：检查依赖、调度、验收、记录事件（已独立开源，MIT）
L2 运行时    任务卡、执行程序、宿主插件、定时查询结果（这里用脚本模拟执行）
L3 私有绑定  消息通道、私人数据、密钥和网关（不公开）
```

- 仓库提供可运行的实验，不是完整 Agent。它调用 L1 的 CLI，不复制 L1 源码或宿主插件。文档中的 `<HOME>`、`<WORKSPACE>` 是已脱敏的目录占位符，不是运行要求。
- 模拟程序按条件写入关键词、补足字节数，**不读取上游文件做计算**。要判断分析质量，还需要独立复算业务结果。
- 公开测试包括 32 条判据与比对测试、10 条执行体与演示脚本测试。[历史比对](packages/acceptance/parity_output.txt)的 18 个样本中有 17 个共用一个文件，零差异不能证明所有输入都等价。更多限制见[评审与修订](docs/archive/review.md)。

代码采用 [MIT 许可](LICENSE)。材料来源与引用范围见 [NOTICE](NOTICE)。
