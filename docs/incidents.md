# 18 个故障案例：结果看起来对，证据对吗？

[文档导航](README.md) · [任务流程](architecture.md) · [设计取舍](handbook.md)

第一次读，建议先看 **④**。演示里两次请求都返回退出码 2，一次表示不能重复执行，另一次却允许稍后重试。只看退出码，恰好会做错决定。

| 你看到的现象 | 先看哪些案例 |
| --- | --- |
| 验收结果与文件内容不符 | [① 引号](#quotes) · [⑥ 路径](#path) · [⑩ 命中信息](#actual) |
| 检索结果太好或范围不对 | [② 并集掩盖漏检](#union) · [③ 集合过滤泄漏](#filter) |
| 程序执行与预期不符 | [④ 重试](#blocked) · [⑦ 沙箱](#sandbox) · [⑧ 缺文件](#exit) · [⑨ 模块加载](#reload) |
| 无法确认文件是否变化 | [⑤ SQLite 日志](#wal) · [⑪ 摘要漂移](#digest) |

每例都列出现象、根因、修复方法和证据。可用 [示例脚本](../examples/fake-agent/run_demo.sh) 重现 ④；[探针记录](evidence/README.md) 保留其他实验输出。带占位符的路径来自私人部署，不是克隆后就有的文件。DSH 指 DeepSeek Harness，负责运行任务；这里的 foreman-plane 是同一系统的调度和验收层。

---

<a name="quotes"></a>

## ① 为什么文件里有关键词，检查却失败？

**现象**
任务卡把判据值写成带引号的形式 `contains="中文串"`。产物正文里确实有这几个字，验收却 0 命中，`verdict=fail` —— 产物合格被判不合格。
复现条件（判据值 `contains="结论"`，产物正文里确有「结论」）：

```
$ foreman-plane verify --acceptance 'out/analysis_note.md::contains="结论"' --base-dir examples/fake-agent
ok: False
reason: acceptance_criterion_failed
  contains: expected="结论" actual=None ok=False
[exit_code=3]
```

**根因**
`split_acceptance` 按第一个 `=` 切开、**value 不 strip**，于是两端的双引号原样留在期望值里；`contains` 的实现是 `passed = str(expected) in text` —— 引号成了被搜索的**字面量**。
旧版 DSH 验收器也有同样的行为。写任务卡的人把引号当分隔符，验收器却把它当成要搜索的字符。

**如何修复**
改成**两级匹配**：第 1 级原样匹配（与旧行为逐字一致），未命中时第 2 级剥掉两端**成对**引号再匹配一次（ASCII `"`/`'`、中文 `「」`、`“”`、`‘’`，只剥一次、剥后长度必须 ≥ 1）。兜底命中时 `checks` 里留 `matched="stripped_quotes"` 与 `matched_value`，便于事后审计。
同时修复空值问题：`contains=`（值为空）判不通过 —— 旧行为是空串恒真（vacuous pass），现在会明确拒绝空值。
`foreman_plane.acceptance` 那一侧**保持严格匹配不动**（L1 独立发布），两种行为分别记录。

**证据**
- 两级匹配的设计声明与实现：`<HOME>/astrbot/data/tasks/acceptance_spec.py:33-45`（设计）、`:128-146`（`_QUOTE_PAIRS` + `_strip_paired_quotes`）、`:257-277`（两级实现）；空串 fail-closed 在 `:52-54` 与 `:261-265`。
- 与 foreman 侧的已知差异声明（严格匹配）：`<HOME>/astrbot/data/tasks/acceptance_spec.py:47-55`。
- 修复报告：`<HOME>/astrbot/data/tasks/acceptance_quote_fix_report_20261114.md`。
- 实验输出：[引号对比](evidence/quote_divergence.txt) —— 同一个串，严格侧 `ok: False / exit 3`，两级匹配侧 `ok: true` 且 `matched="stripped_quotes"`。
- 端到端验收法（正负样本都派，防「vacuous pass」）：`<HOME>/astrbot/data/memory/MEMORY.md:229`。
- 本仓库把这份语义抽成可测实现并逐样本比对：`packages/acceptance/parity_output.txt`（18 样本 0 差异）、`python3 -m unittest discover -s packages/acceptance`（42 条单测，含五种引号）。

**写任务卡时**，`contains` 的值**一律不带引号**（`::contains=谱系矩阵::contains=卡巴拉`）。这样两种实现都能匹配。

---

<a name="union"></a>

## ② 检索漏了一段，为什么 91 对引文还能全部通过？

**现象**
一份逐字引文核验跑出「总对数 91 / 通过 91 / 未命中 0」的满分结论；实际库里有 1 条**字符级**未命中（库内正文用的是日文片假名借字写法，报告里写成了汉字写法，全库 grep 汉字版本 = 0 命中）。同一处还掩盖了另一条字符级错误。

**根因**
核验脚本判定「这一对（声明的指针文件, 摘句）是否命中」时，把摘句按「…」切成多段，每段各自全库检索，得到一组文件集合：

```python
inter = set.intersection(*files) if files else set()
if not inter:
    inter = set.union(*files) if files else set()   # ← 兜底
```

当**某一段摘句全库检索不到**时，那一段的集合是**空集** → `intersection` 变空 → 触发 `union` 兜底 → 把「**只有其它段命中**的文件」当成候选文件 → 该对被判成 hit。
根子是一条通用错误：**判定逻辑里凡有「取不到就退一步当通过」，就会凭空造出证据**。另一个类似错误恰好导致相反结果（用空列表兜底判「证据缺失」，把「证据齐全」误报成缺失）。

**如何修复**
核验时分别检查以下三点：
1. 校验器必须「**所有分段全命中**」才算通过，**禁止 union/or 兜底**；取不到必须判未命中，并打印缺哪一段。
2. 核验结论**不采信执行体自报**，复核者应使用独立实现重新检查（本机那次用了三版脚本交叉验：严格分段全验 26 对、宽松扫 49 对，才定位到真因）。
3. 核验脚本必须**落盘可复现**，不能只放临时目录 —— 先前实验的备份文件已丢，导致无法 diff 正文改动范围，只能靠字节差反推。

**证据**
- 修复版脚本的 docstring 把旧逻辑与后果逐字写下来了：`<WORKSPACE>/exchange/outbox/verify_pairs_20261114.py:10-24`（`if not inter: inter = set.union(*files)` 及其后果）、`:26-31`（「没有任何 union 兜底」的判定规则）、`:417`（打印时也明写这条纪律）。
- 同形案例（空列表兜底）：`<HOME>/astrbot/data/memory/MEMORY.md:227`。
- 字符级异体字这条附加教训（片假名借字 / 全半角 / 繁简）同在 `MEMORY.md:227`。

---

<a name="filter"></a>

## ③ 指定 reference 集合，为什么还返回 wiki？

**现象**
在知识库里显式指定集合 `collection=reference` 做检索，结果里混进了 `wiki` / `quest` 的块；实体通道把「实体自己所在的集合」并了进来，导致某个点名实体在 `collection=reference` 下**一条 reference 都没命中**。
另有一处同形退化：`--rebuild` 之后 21 个 `reference` 文档**整体退化**（集合标签全变成 `wiki`），于是「搜 reference 集合」根本搜不到东西。

**根因**
两条独立的泄漏路径：
1. **兜底通道的 SQL 完全没有 `collections` 参数**，只按 `doc_id` 过滤 → 调用方给的集合约束对它**完全无效**。
2. **扩宽条件写成了 `widen=not voice_query`**，语义等于「**任何**集合都允许把实体所在集合并进来」。

第三条同源的退化在**标签生成**侧：旧版按 `crawled_at` 判 `collection`（把没有 `crawled_at` 的本地稿标成 `reference`），新版一律标 `wiki` —— **标签本身错了**，检索层过滤再对也没用。

**如何修复**
1. 兜底通道在 `collections` 非空时追加 `AND c.collection IN (...)`；默认 `None` = 不过滤，保持向后兼容。
2. 扩宽改成「**只在调用方集合里含 `wiki` 时**才允许」：默认 `collection=wiki` 行为完全不变；`reference` / `quest` / `meta` 等显式窄请求**严格过滤**；`voice` 本来就是严格集合，不受影响。
3. 标签生成改成按 `cat` 判定（`quest` / `voice` / `index` 优先），不再靠 `crawled_at` 猜。

**证据**
- 泄漏路径 1 与修法：`<WORKSPACE>/<GAME_KB>/src/store.py:473-478`（注释原文：「原来这个兜底通道完全没有 collections 参数，SQL 只按 doc_id 过滤 → 调用方指定的集合约束对它无效」）、落地在 `store.py:598`（`AND c.collection IN (...)`）。
- 泄漏路径 2 与修法：`<WORKSPACE>/<GAME_KB>/src/store.py:752-762`（含原注释与三个分支的兼容口径）。
- 标签退化那条：`<HOME>/astrbot/data/memory/apply_archive_compress.py:90`（「--rebuild 后 21 个 reference doc 全退化、reference 集合搜不到；修法=按 cat 判定」）。
- 采集时的集合分布（说明这些集合是真实并存、过滤有实际意义）：`sqlite3 file:.../<GAME_KB>/index/kb.sqlite 'select collection,count(*) from docs group by collection'` → `wiki 681 / quest 223 / reference 36 / voice 6 / meta 2`；`chunks` 侧 `voice 321323 / quest 53415 / wiki 41698 / reference 274 / meta 4`。

**为什么这条值得单列**：它和 ① ② 是同一族病 —— **「取不到 / 取错了」被悄悄兜底成了「有」**。集合过滤一旦泄漏，检索层会自信地返回**看起来相关但集合不对**的内容，下游拿着它当证据，比报错更糟。

---

<a name="blocked"></a>

## ④ 把 blocked 当成已调度，重试就会死锁

**现象**
任务因缺少依赖被拦下。等上游任务完成后再次提交，调度器却把它当成重复请求。下游永远无法启动。

**根因**
为了避免同一个任务执行两次，调度器会调用 `is_already_dispatched` 检查历史记录。旧实现也把 `blocked` 算作已调度。
被拦下的任务没有启动程序，没有文件，也没有 `dispatch` 事件。混淆这两种状态，就把「一个 ID 只能执行一次」变成了「一个 ID 只能尝试一次」。

**如何修复**
`is_already_dispatched` **只认 `dispatch` 事件**；`blocked` 只记录拒绝原因，依赖满足后**可以继续用原 ID 提交**（也能用 `--force` 或重新规划分配新 ID，但正常重试不应需要这些操作）。
比较[演示日志](../examples/fake-agent/demo_run.log)的第 4、5 步与第 3 步：

```
== 4. 依赖不存在的 T-20261114-9003（应被依赖闸门拦下） ==
blocked: dependency_unknown
missing: T-20261114-9009
[exit_code=2]

== 5. 再派一次 T-20261114-9003（注意：不是 duplicate_task —— blocked 不算已派单） ==
blocked: dependency_unknown          ← 仍然是闸门拦，不是重复判定
[exit_code=2]

== 3. 重复派单 T-20261114-9001（应被 duplicate_task 拦下） ==
blocked: duplicate_task              ← 真派过的才会被这样拦
[exit_code=2]
```

**证据**
- 当前实现与其理由（docstring 原文：「A `blocked` event does **not** count: the gate refused the task, so it never entered the plane. … a blocked task that could never be re-dispatched would deadlock the graph」）：`<WORKSPACE>/foreman-plane/src/foreman_plane/ledger.py:222-238`。
- 重复检查的位置（**在写任何事件之前**做，所以不会污染台账）：`foreman-plane/src/foreman_plane/runner.py:253-265`。
- 规格原文：`foreman-plane/docs/SPEC.md:142`（§3.4 幂等与去重）。
- 实验输出：`examples/fake-agent/demo_run.log` 第 3、4、5 节（对比三次拒绝的原因）。

---

<a name="wal"></a>

## ⑤ 文件修改时间不能证明 SQLite 内容变了

**现象**
SQLite 会先把改动写入预写日志（WAL），再合并到主库。只看一个文件的修改时间（mtime），可能从两个方向误判：

- **看起来被动过，其实没动**：知识库 `kb.sqlite` 的 `-wal` / `-shm` 文件 mtime 被每小时第 23 分执行的 `ingest.py --sync` 刷新，看起来像有人在动库；实际那轮 sync 是**幂等 no-op**（日志逐轮写「manifest 新增 0 / chunk 0」）。
- **看起来没动，其实动了**：SQLite 是 WAL 模式时，主库文件可能**几乎不变**（只有 1 页），真实内容全在 `-wal` 里；只看主文件 mtime 会完全漏判。本机实测：`guild1.db` 主文件 4,096 B = 1 页，用 `immutable=1`（忽略 WAL）打开是 **0 张表**，正常打开是 **16 张表**、`page_count=47` —— 主文件里连 schema 都没有。
- **同一批文件，两轮同步的落点不一样**：`kb.sqlite` 在 18:23 那轮，主文件 mtime 停在 17:23:02 纹丝不动、`-wal` 跳到 18:23:02；19:23 那轮三个文件一起落在 19:23:01~02。
- **没有新日志也可能仍在执行**：mtime **停住**不等于任务没跑。生产治理里有 3 条保活类任务因为「脚本只在真补发时才写日志」，产物 mtime 停在 10-29，被巡检器判成「文件级判不出存活」；最后的处置是停掉**监控**（`enabled=false`），**任务照跑**。
- 同类问题还有系统定时任务表（cron）：一次性脚本 `crontab -l | grep -v "$MARK" | crontab -` 会**整体重写文件**，mtime 变成本次执行时刻；用 `crontab -l | wc -l` 的总行数当基准更离谱（注释块一大就撑到 200+ 行，看着像凭空多出来）。

**根因**
1. **WAL 模式下一个库是三份文件**（主库 / `-wal` / `-shm`），各有各的 mtime，语义完全不同；而且**读一次库就会刷新 `-shm` 的 mtime**（纯只读也会）。
2. **定时幂等同步会刷新 mtime，但不改变内容** —— mtime 只能说明「文件被写过」，不能说明「内容变了」。
3. 反过来，**内容变了也可能只改 WAL**（主文件 mtime 说明不了任何事）；而「主文件 mtime 很久没动」也推不出「任务没跑」。
4. 知识库审计也要避免检查动作本身修改数据 —— `audit_purity.py` 用 `file:...?mode=ro` 打开，并且**不 import `src.store`**（后者会执行 `PRAGMA journal_mode=WAL`，等于打开 WAL 写入路径）。

**如何修复**
- 判断任务是否修改受保护数据时看**三项一起**：库**主文件** mtime + **语料文件** mtime + `docs`/`chunks` **行数**；**不看 WAL 的 mtime**。
- 判系统定时任务表（cron）被动过看：cron 表文件（`<CRON_TABLE>`）的 mtime + **活动条目数**（去掉注释和空行）+ 有无重复活动行；不看总行数。
- 判「任务还活着吗」不要用产物 mtime 的**新鲜度**，改用**内容级信号**（行数 / sha256 / md5 / 日志里的真实标记）；mtime 只能当「被写过没有」的旁证。
- 判断原则：**mtime 是「被写过」的证据；它既不是「内容变了」的证据，也不是「任务还活着」的证据。**

**证据**
- 知识库记录：`<HOME>/astrbot/data/memory/MEMORY.md:232`（原文：「kb.sqlite 的 WAL/SHM 文件 mtime 会被 crontab 里既有的『23 * * * * ingest.py --sync』（每小时第 23 分）顶起，看起来像有人在动库；实际那轮 sync 是幂等 no-op … 判『是否碰了禁区』要看 kb.sqlite 主文件 mtime + corpus 文件 mtime + docs/chunks 计数三项，而不是 WAL 的 mtime」）。
- 定时任务记录：`<HOME>/astrbot/data/memory/MEMORY.md:230`（原文给的口径，以及「一次性脚本会整体重写文件、mtime 变成本次执行时刻」）。
- 幂等同步的实现（`--sync` 只是把 writeback 条目幂等合并回 manifest，且仅 `added>0` 才写盘）：`<GAME_KB_WB>/ingest.py:9`（设计说明）、`:250-268`（`merge_manifest`）；触发它的 crontab 在 `crontab -l` 第 **21** 行（`23 * * * * .../ingest.py --sync`）。
- 「内容零变化」的日志实证：`<GAME_KB_WB>/logs/cron.log:2976`、`:2980` —— 两轮都是「文件 824 / manifest 新增 0 / chunk 0」。
- 只读打开就会动 `-shm`、以及「主文件 0 张表 / 正常打开 16 张表」的实证：[WAL 探针](evidence/wal_mtime_probe.txt)（实验记录，含逐条原命令，可复跑）。
- 知识库自己规避 WAL 写入路径：`<GAME_KB>/src/audit_purity.py:13`（注释原文：「**只读**——用 `file:...?mode=ro` 打开 kb.sqlite，不 import src.store（避免开 WAL 写入）」）、`<GAME_KB>/src/store.py:96`（`PRAGMA journal_mode=WAL`）。
- 如何判断目标文件是否由被审计的任务写入：`.../refs/ai-agent-handbook/landed_checklist_20261114.md:427`（「禁区证明（mtime 自证）」标题）、`:433`（必须把 `data_v4.db-wal/-shm` **单列豁免**，理由写明「线上活进程流量，非本单写」）。（`<session>` 段含私人账号，此处脱敏；用 `ls -d <HOME>/astrbot/data/workspaces/<IM_CHANNEL_HOME>*/refs/ai-agent-handbook/landed_checklist_20261114.md` 可定位）
- 反方向那条（mtime 停住 ≠ 任务没跑）：`<HOME>/astrbot/data/handoff/control/control_plan.md:42`（「脚本只在真补发时写日志，产物 mtime 停在 10-29 → 文件级判不出存活 | 暂停（停的是**监控**不是任务）」）、`<HOME>/astrbot/data/handoff/memory_md_pre_p1batchB_20261113-214239.md:96`（3 条保活类任务因此被停监控、任务照跑）、`:129`（「判断任务到底什么时候跑，要看产物 mtime（地面真相），不要信 next 字段」）。

---

## 小结：前五种误判

| 案例 | 表面症状 | 原因 |
| --- | --- | --- |
| ① 引号假失败 | 产物合格却判 fail | **输入约定与实现不一致** |
| ② union 兜底 | 91/91 满分实为假 | **「取不到」被兜成「有」** |
| ③ 集合过滤泄漏 | 搜 reference 返回 wiki | **「取错了」被当成「取到了」** |
| ④ blocked 算已调度 | 任务图死锁 | **两种状态被混为一谈** |
| ⑤ 只看主文件 mtime | 误判是否改动受保护文件 | **代理指标被当成结论**（被刷新/停住两个方向都会错） |

五条的修法可以合成一句：**不要让「取不到」「取错了」「分不清」「被代理指标替代」这些情况静默变成一个肯定结论**。
共同的修复方法：证据不全就拒绝通过（fail-closed），区分不同状态，并保留可独立复算的数据。

---

## 环境与证据：从路径解析到文件版本

案例 ⑥–⑪ 还要区分两个问题：**程序看到了什么，记录又保存了什么？** 路径、沙箱、文件摘要三个实验分别保留了 [路径探针](evidence/path_regex_probe.txt)、[隔离探针](evidence/sandbox_isolation_probe.txt) 和 [摘要探针](evidence/evidence_sha_probe.txt)。

<a name="path"></a>

## ⑥ 中文路径在读取文件前就被拒绝

**现象**
当时的验收串使用了旧路径（[现存档](archive/verification.md)）： `personal-agent-lab/docs/99-交付自检.md::min_bytes=2500::contains=pytest`。
部署时运行判定函数，得到以下原始输出：

```
中文路径（本单自己的验收串）
  -> verdict='fail'  acceptance_ok=False  reason='acceptance_invalid'
ASCII 路径（同目录、同判据结构）
  -> verdict='fail'  acceptance_ok=False  reason='artifact_missing'
```

两个 reason 不是一回事：`acceptance_invalid` = 判据本身非法，**文件根本没被读**；
`artifact_missing` = 判据合法，只是文件还没写。也就是说，路径一含中文，
「产物合不合格」这个问题**根本没被问到**。

**根因**
`ACCEPT_PATH_RE = r"^[A-Za-z0-9_\-./~]{1,200}$"`（`<HOME>/astrbot/data/tasks/acceptance_spec.py:91`），
`_check_path` 用 `re.match` 逐段校验路径（同文件 `:195-198`）。这个字符集只收 ASCII 字母数字与 `_ - . / ~`，
**中文字符一个都不收**。而本仓库（以及本机很多目录）的命名习惯就是中文文件名 ——
例如早期的[架构总览](architecture.md)和本文使用中文文件名，不能直接作为验收路径。

**如何修复**
当时有两种规避措施和一项上游建议：
1. **产物文件名用 ASCII**：以 [ASCII 正文](archive/verification.md) 为唯一验收对象。
   当时两份内容相同、用 md5sum 同步核对，但只有 ASCII 路径可通过，中文名仍会被拒。
   现在中文入口只做跳转，不再维护两份副本。
   **ASCII 路径已实跑复验通过**（2026-11-14，T-20261114-28；-27 被拦截）：`acceptance_ok=True`，
   命令与输出见[复验索引](archive/path-check.md)。
2. **派单规范**：验收路径段一律 ASCII 文件名；中文标题写在文档正文里（正文里有中文不影响判据，
   因为 `contains` 匹配的是**内容**不是路径）。
3. **上游建议**（未改动 `<HOME>/astrbot/data`）：路径正则放宽到允许非 ASCII。

**证据**
- 原始输出留档：[路径检查](evidence/path_regex_probe.txt)（含逐条原命令，可复跑）。
- 正则与校验函数：`<HOME>/astrbot/data/tasks/acceptance_spec.py:91`、`:195-198`。
- 判据非法时直接 fail 的位置：`<HOME>/astrbot/data/tasks/task_ledger.py:1584-1610`（`compute_verdict_detail`）。

<a name="sandbox"></a>

## ⑦ 沙箱里查不到，不代表宿主机上不存在

**现象**
在沙箱里核验一个「写在宿主 `/tmp` 的中间产物」，脚本报文件不存在；想用 `ps` 确认宿主上某个服务
进程活着，也查不到。两者都被脚本当成了「东西不存在」。

**根因**
实验环境的沙箱命令行是（`pgrep -af bwrap` 可复现）：

```
bwrap --ro-bind / / --dev /dev --unshare-pid --proc /proc --die-with-parent --tmpfs /tmp \
       --bind <WORKSPACE> <WORKSPACE>
```

三个 flag 各管一件事：`--ro-bind / /` 整机只读（cwd 之外写不了）；`--unshare-pid` PID 命名空间隔离
（宿主 PID 不可见）；`--tmpfs /tmp` 把 `/tmp` 换成**实验环境私有**的空 tmpfs —— 它排在 `--ro-bind / /` **之后**，
所以覆盖掉了根 bind 里宿主的那个 `/tmp`。于是「沙箱里看不到」的原因是**看不见**，不是**不存在**。

**如何修复**
1. 核验脚本的产物一律落在**会话 cwd 内**（示例保存在 `personal-agent-lab/` 下），不要写 `/tmp` 再指望别的脚本去读。
2. 要看宿主状态就走沙箱里读得到的只读文件（`journalctl`、日志文件），别在沙箱里 `ps` 宿主进程。
3. 确实要写 cwd 之外的路径，必须在任务卡里显式声明 `【permission】danger-full-access`（见案例 ⑧）。

**证据**
- 原始输出留档：[隔离实验](evidence/sandbox_isolation_probe.txt)（bwrap 命令行、`df -h /tmp`、`/proc/self/mountinfo`、
  `ps` 宿主 PID 返回 0 行 vs `journalctl` 显示同一 PID 活着，全部原始输出）。
- 实验环境实测：`df -h /tmp` → `tmpfs 7.7G`；`ls -A /tmp | wc -l` → `0`；`ps -o pid,cmd -p <宿主 astrbot PID>` → 0 行。

<a name="exit"></a>

## ⑧ 退出码为 0，文件却没有生成

**现象**
T-20261114-11：执行体 `rc=0`、`timed_out=false`，运行摘要写着「已完成实测与取证」，
但最终 `verdict=fail`、`acceptance_ok=false` —— 产物文件**根本没创建**。

**根因**
两个**互相独立**的结论被混成了一个「成功」：
`rc` 是执行体的退出码（脚本自己跑完了），`acceptance_ok` 是产物与内容判据的比对结果。
任务卡让产物写到 cwd 之外的绝对路径（`<HOME>/astrbot/data/...`），而权限档位是**默认**的 `workspace-write`
（`permission_declared=false`）→ bwrap 整机只读 → 写不进去。
执行体报告了写入错误，退出码却仍是 0 —— 写失败这件事只体现在 acceptance 那一侧。

**如何修复**
1. 判 verdict 时**同时**看 `rc` 与 `acceptance_ok`，任一不过即 fail（生产侧 `compute_verdict_detail`
   就是这么写的：`rc!=0 or timed_out → fail`；`acceptance` 存在但不过 → fail）。
2. 派单时把「产物要写 cwd 之外」和「需要整机权限」绑成一句话声明；否则任务可能像 T-20261114-11 那样
   `rc=0` 却没有产物，而运行摘要看起来像成功。
3. 任务卡里凡是要求写具体路径的，路径必须落在 cwd 内，或显式带 `【permission】danger-full-access`。

**证据**
- `<HOME>/astrbot/data/dsh_task_audit.jsonl` 中 T-20261114-11 的 `done` 事件：`rc: 0`、`timed_out: false`、
  `verdict: "fail"`、`acceptance_ok: false`；同任务的 `dispatch` 事件：`permission: "workspace-write"`、
  `permission_declared: false`。
- 同一 `done` 事件的 `answer_head` 原文：「目标文件**未能创建**」，并列出 4 路复现里都是
  `Read-only file system` + `[sandbox: file access denied under workspace-write mode]`。
- 判定逻辑位置：`<HOME>/astrbot/data/tasks/task_ledger.py:1584-1610`。

<a name="reload"></a>

## ⑨ 改了 Python 文件，插件为什么还用旧逻辑？

**现象**
14:28:50 改了 `<HOME>/astrbot/data/tasks/acceptance_spec.py`（mtime 可查），跑出来的结论**还是旧的**；
直到 astrbot 下一次重启（15:25:02）新逻辑才活。中间隔了将近一小时。

**根因**
插件 `main.py` 在**模块加载期**就把台账模块读进了内存：
`import importlib.util as _ilu`（`:57`）→ `spec_from_file_location` + `exec_module(task_ledger)`（`:76-80`）
→ 再取 `task_ledger.acceptance_spec`（`:89`）。进程启动那一刻读的是**当时**磁盘上的文件内容，
之后再改磁盘上的 `.py`，运行中的进程不会重读；插件 reload 也不可靠（改的是插件进程里的模块对象）。

**如何修复**
1. 改 `<HOME>/astrbot/data/tasks/` 下的模块 → 安排 agent 宿主服务单元（`<AGENT_SERVICE>`）重启，并**等待正在运行的 DSH 任务结束**。
2. 改插件自己的 `main.py` 同理。
3. 改本仓库 `packages/` 里的学习副本 → 不用重启（本仓库不参与生产判定，进程内 import 即生效）。

**证据**
- 加载方式：`<HOME>/astrbot/data/plugins/astrbot_plugin_dsh_task/main.py:57`、`:76-80`、`:89`。
- 文件 mtime vs 进程启动标记（`stat` + `journalctl -u <AGENT_SERVICE>`）：
  `task_ledger.py` 2026-11-14 13:24:31、`acceptance_spec.py` 2026-11-14 14:28:50；
  astrbot 进程启动标记 13:49:02（PID 3098446）与 15:25:02（PID 3116964）
  → 14:28 的改动**跨越了** 13:49 起的那个进程，只能在 15:25 那次重启后生效。

<a name="actual"></a>

## ⑩ contains 通过了，为什么 actual 仍是 None？

**现象**
foreman 侧那份验收实现的输出长这样：

```
contains: expected=结论 actual=None ok=True
```

`ok=True` 说明判据过了，但**没有任何命中证据** —— 读者拿不出「到底命中了什么」。

**根因**
`<HOME>/foreman-tasks/venv/lib/python3.10/site-packages/foreman_plane/acceptance.py:117-120`：

```python
elif key == "contains":
    actual = None
    passed = str(expected) in text
```

判断层是对的（`passed` 才是结论），`actual` 只是**展示层**的字段，对子串没有天然取值就留了 `None`。
问题不是「假通过」，而是**命中证据不可见** —— 与案例 ②「判定逻辑凭空造证据」同族：
那边是证据被凭空造出来，这边是证据被留成空白，两边都让复核者拿不住。

**如何修复**
1. 本仓库 `packages/acceptance` 统一回填 `matched` / `matched_value`，命中与否都显式留痕：
   `literal`（原样命中）/ `stripped_quotes`（剥引号命中）/ `none`（没命中）。
2. `parity_check.py` 把**命中级别**归一后与外部基准一起比（外部侧只在剥引号命中时给 `matched`，
   其余由「是否通过 + 期望值是否为空」反推），防止「多回填审计字段」悄悄变成「语义漂移」。
3. 新增的审计字段不影响 `ok` 和 `reason`。

**证据**
- 外部实现原文：`<HOME>/foreman-tasks/venv/lib/python3.10/site-packages/foreman_plane/acceptance.py:117-120`。
- 本仓库实现：`packages/acceptance/acceptance_spec.py` 的 `contains` 分支（三态回填）。
- 真实运行输出：`packages/acceptance/parity_output.txt`（18 样本、差异 0，含命中级别归一比对）。
- 单测断言：`packages/acceptance/test_acceptance_spec.py` 的
  `test_contains_literal_hit_reports_matched_literal`、
  `test_contains_stripped_quotes_reports_matched_value`、
  `test_contains_matched_value_non_empty_on_any_hit`、
  `test_contains_miss_reports_matched_none`。

<a name="digest"></a>

## ⑪ 文件名没变，验收时的 SHA-256 却失效了

**现象**
台账的 accepted 事件里记了 `evidence_sha256`。如果产物随后被别的动作补写一行，
sha 就变了 —— 台账里那个指针从此指向一份**不存在的内容**：
按指针回算 sha 对不上，而且**没有任何机制会提醒**。

**根因**
sha256 是**内容**指针，不是「文件在」的指针；而台账是 append-only 的，事件写进去就固定了。
产物与证据之间没有「冻结」约定 —— 验收那一刻的产物，和三天后复核时看到的产物，可能是两份东西。

**如何修复**
1. 验收时算一次 sha，**归档时再算一次**；两次不一致就说明产物被改过：要么重跑验收，
   要么在 `reason` 里写明「产物后续有修改，sha 已变，原始 sha 为 xxx」。
2. 引用产物时优先引**只读不可变**的位置（一次性产物目录、已归档的快照），
   别拿会被继续写的活文件当证据。
3. 若在验收串里写了 `sha256=`，等于**冻结**了那个版本 —— 产物再改就要重算。

**证据**
- 原始输出留档：[摘要实验](evidence/evidence_sha_probe.txt)（机制复现：写第一版 → 记 sha → 追加一行 → sha 变 →
  旧指针失效；并用过期摘要跑验收判据 → `ok=False, reason=acceptance_criterion_failed`）。
- 生产现状核查（**截至采样时尚未漂移**）：`<HOME>/astrbot/data/dsh_task_audit.jsonl` 第 147 行
  T-20261114-12 的 `evidence_sha256=43d4aa0c…a841`，与该证据文件当前 `sha256sum` 逐字一致。

---

## 小结：后六种误判

| 案例 | 表面症状 | 原因 |
| --- | --- | --- |
| ⑥ 路径含中文 | 判据非法，产物再合格也没用 | **判据的语法边界比产物的内容更早生效** |
| ⑦ 沙箱私有 /tmp | 查不到 → 被当成不存在 | **「看不见」被当成「没有」** |
| ⑧ rc=0 无产物 | 摘要显示成功，其实没写出东西 | **两个独立结论被合并成一个** |
| ⑨ 改了不重启 | 新逻辑不生效 | **加载期快照 vs 磁盘现状的错位** |
| ⑩ actual 恒为 None | 命中了却拿不出证据 | **展示层留白 = 证据不可见** |
| ⑪ 证据 sha 漂移 | 指针指向不存在的内容 | **指针指向可变对象** |

这 11 个案例的共同点：**结论可以来自不同层（判据语法 / 执行环境 / 退出码 /
进程生命周期 / 展示层 / 证据对象），任何一层的「查不到」都不能直接解释为「不存在」或「没问题」**。

**两轮 11 条的修法可以合成一句**：**凡是要下肯定结论的地方，都必须配一个可复算的量、一个能回本的指针，
和一个明确的「不知道」出口。**

### 比对样本为什么从 10 个变成 18 个？

早期案例 ① 的证据里写着「`packages/acceptance/parity_output.txt`（10 样本 0 差异）」。
后续将比对样本从 10 条**扩到 18 条**（新增：ASCII 单引号 / 中文双引号 / 中文单引号 /
空引号值 / 未命中 / min_bytes 正好达标 / min_bytes 超 1 字节 / sha 匹配），并把**命中级别**也纳入比对。
所以更新后的结果是 **18 样本 0 差异**；「10 样本」是旧数字，以 `packages/acceptance/parity_output.txt`
当前内容为准。

---

## 续篇：写入归属与迁移的 6 个故障案例

前面的 11 个案例讨论「结果看起来对，证据是否足够」。这里继续追问三个更靠近写入边界的问题：字节是谁写的，历史事件能否证明，以及审计记录能否支持补偿。六个案例都围绕同一个约束展开：**内容一致、时间吻合、权限已声明，都不能单独替代写者证明。**

| 你看到的现象 | 先看哪个案例 |
| --- | --- |
| final 与 stage 字节相同，却被拒绝归属 | [⑫ 同字节与写者](#writer-receipt) |
| 历史较长时，整本账变成 UNKNOWN | [⑬ 魔法数](#migration-limits) |
| 收紧闸门后，合法写入被整批拒绝 | [⑭ 交付通路](#fail-closed-path) |
| 新格式测试通过，旧账却无法读取 | [⑮ 真实形状](#real-ledger-shape) |
| 记录显示已采纳，却说不清作者和回滚能力 | [⑯ 审计能力](#audit-binding) |
| 凭证环境变量存在，写接口却拿不到凭证 | [⑰ fd 继承](#receipt-fd) |

<a name="writer-receipt"></a>

## ⑫ final 与 stage 的字节完全相同，为什么仍不能认定写者？

**现象**

一个外部 CLI 执行体在 stage 里生成了正确内容。任务运行期间，另一个进程把同样的字节写进 `<final>`。最终文件的内容摘要、stage 摘要和验收摘要完全一致，mtime 也落在执行窗口内，目标路径和权限均已声明。仅凭这些条件，系统仍不能证明 `<final>` 是执行体写的。

旧的兼容路径曾把「权限已声明、快照有可读差异、stat 落在窗口内、stage 与 live 字节一致」组合成直写采纳依据。这对普通交付很方便，却留下了一个冒名窗口：外部写手只要复制相同内容，就能满足全部条件。目录变更更明显地暴露了问题——即使没有可用于比对的 stage 字节，仅凭目录差异和窗口内 stat 也不足以确认作者。

**根因**

内容摘要回答的是「两份内容是否一样」，不是「谁执行了写入」。mtime、ctime 和 inode 等 stat 信息能把变更限定到某个时间窗口，也不能区分窗口内的两个进程。权限声明只说明允许谁写，不证明实际写者。把这些旁证合在一起，仍然只是旁证；条件数量增加不会把它们变成归属证明。

这里还要区分「作者已证」和「内容可验收」。一份文件可以完全满足内容判据，同时作者仍然未知。如果把两者合并，验收通过就会错误地放大成写入归属通过。

**如何修复**

对**直写 final** 的路径，只接受本次调用私有通道里的 writer receipt 作为作者证明。写接口在写入后记录目标路径、内容 sha256 和文件身份，治理层再把 receipt 与锁内重新采集的 digest、stat 逐项核对。没有 receipt 的变更保留为 `unattributed`，不进入 `authorized_direct_write`，也不因为 stage 字节相同而获得采纳或补偿权限。stage 匹配仍可留在诊断字段里，但它不再参与授权。

`foreman-plane write file` 和 `foreman-plane write tree` 把这套收据发射动作包装成普通文件、目录写入接口。无法发收据的执行体不直写 final，而是写入 stage，由正常的验收和发布路径处理。两条路都保留严格门槛，只是交付方式不同。

writer receipt 是协作式证明：它证明持有本次调用私有收据通道的进程树写入了这些字节，不是对机器上任意写者的密码学身份认证。明确这个边界，比把 receipt 描述成万能凭证更有用。

**可迁移的教训**

设计写入审计时，把「内容相等」「时间相符」「拥有权限」「实际写者」列成四个独立问题。至少加入一个反向用例：让执行体只生成 stage 内容，再由外部进程写相同字节到 final，系统必须拒绝归属。只测正常写入无法发现这类问题，因为正常路径下所有旁证本来就同时为真。

**证据与复现要点**

`tests/test_r28_cli_direct_attribution.py` 中的 `test_same_bytes_from_stage_written_externally_to_final_not_attributed` 构造了上述同字节外部写入；另有目录无收据、窗口外 mtime、无快照差异等反向用例。`src/foreman_plane/isolation.py` 的 `author_proven` 只检查 writer receipt，`attribution_record` 则把作者证明与字节采纳、补偿能力分开。

---

<a name="migration-limits"></a>

## ⑬ 为什么两个写死的上限会把整本账读成 UNKNOWN？

**现象**

迁移区同时存在旧事件和新事件。旧实现给迁移边界附近的混合区设了「最多 8 条」的宽限，又给 `retry_of_op_ids` 祖先数组设了「最多 1024 项」的限制。小规模新造账本很难碰到这两个数，真实历史却可能超过任意一个。超限后，即使每个事件都有匹配收据，整份收据域也会被读成 `UNKNOWN`，后续依赖判断、恢复和提交都失去可用证明。

这类故障的代价不在于某一条历史被判未知，而在于状态会扩散。为了不在证据不全时放行，消费者会 fail-closed；一个与实际证明无关的长度上限，因此可能变成全局停摆开关。

**根因**

两个上限把「证明是否成立」误绑到了「历史有多长」。混合区里第 9 条事件与前面 8 条遵循同样的证据规则，祖先列表第 1025 项也不会自动使前面的链接失效。固定数值没有提供额外安全性，只把合法形状排除在外。

与此同时，简单删除所有校验也不对。混合区里带 `op_id` 的事件仍需要精确收据；没有 `op_id`、却带 actor 或 detail 的旧 envelope 不能被迁移 marker 一并签绿；纯 session 观察行则不应被要求伪造写入收据。真正需要去掉的是与证明无关的魔法数，不是证据检查本身。

**如何修复**

混合区改为逐事件判定：从首个现代事件走到锚定的 migration boundary；带 `op_id` 的行按操作 ID 找精确收据，纯观察注记按事件类型豁免，其余旧 envelope 按原有复合键找匹配收据。任何必需收据缺失或键不匹配，仍然得到 `UNKNOWN`；但已经逐条证实的 9 条、45 条或更多事件，不再因为数量被拒绝。

祖先关系也不再依赖固定长度上限。读取时检查 `retry_of_op_ids` 的结构和元素类型，不用长度推断正确性。压缩前，沿 `replaces_op_id` 逐项重建祖先集合，并检查对应的 `superseded_by_op_id` 回链；只有重建结果与冗余数组完全一致，才删除数组，保留一项直接前驱。链条断裂或集合不一致时保留原字段，避免为了压缩丢掉审计信息。

如果部署确实需要资源预算，应把资源超限作为独立的运行诊断，并继续拒绝在证据不足时放行。不要把「读取预算不足」悄悄翻译成「历史已被证伪」，也不要为了避免 UNKNOWN 而默认通过。

**可迁移的教训**

迁移判据应从事件、收据和事件类型推导。测试数据不仅要覆盖空账和全新账，还要超过每一个曾经写死的边界：上限减一、等于上限、上限加一，以及远高于上限。压缩冗余数据前先证明信息能从保留字段完整重建；无法重建时，保留冗余比静默丢证据更安全。

**证据与复现要点**

`tests/test_r27_real_ledger_shape.py` 覆盖了无固定宽限的 9 条和 45 条混合事件、1025 与 4096 项祖先数组，以及 1025 层历史的读取、追加、压缩和跨实例复核。另有断链样本确认：无法重建祖先集合的记录不会被压缩。`src/foreman_plane/ledger.py` 的 `_mixed_zone_receipt`、`_chain_ancestors` 和 `_compact_receipt` 分别对应这三条规则。

---

<a name="fail-closed-path"></a>

## ⑭ fail-closed 门槛是对的，为什么合法任务仍被整批拒绝？

**现象**

撤销无收据回退后，直接写 final 的合法任务开始失败。有些交付物通过 emitter 写入并获得 `authorized_direct_write`，另一些仍用普通复制命令，结果被标为 `unattributed`。一项未归属变更进入 conflicts 后，整批提交不会成为 `published`，验收被强制置为不通过，下游也看不到已满足的依赖。

从安全语义看，拒绝是预期行为：没有 writer receipt，就不能证明作者。从部署结果看，合法工作却没有可用通路。操作者最容易做出的选择，是要求恢复旧回退，让系统重新接受同字节旁证。

**根因**

门槛变化和客户端迁移没有同时交付。执行体原来的写文件方式只会改变字节，不会发射 receipt；治理层提高了证明要求，却没有先给这些执行体一个足够简单的写接口。于是正确性约束变成了可用性事故。

把门槛放宽回去能消除眼前的拒绝，却会重新打开案例 ⑫ 的冒名窗口。问题不在 fail-closed，而在只有拒绝、没有合规交付路径。

**如何修复**

保留无收据直写拒绝，同时提供两条明确通路。收据 fd 可用时，用 `foreman-plane write file <source> <final>` 写单文件，或用 `foreman-plane write tree <source> <final>` 同步受管文件；每个文件都会产生对应 receipt。写接口先检查 fd 是否打开且可写，预检失败时目标保持不动。

收据 fd 不可用时，用 `foreman-plane stage-path <final> --json` 计算 stage 地址，只写返回的 staged 路径。该命令复用治理层的地址映射，不需要 receipt，不读取台账，也不写 final；后续仍由正常发布流程完成验收和清单核验。涉及受管文件删除、重命名的目录交付也优先走 stage，而不是在 final 上删完再尝试补收据。

部署时应先盘点所有直写点，再逐项选择 emitter 或 stage，并各跑一个正负样本：emitter 写入应被采纳，裸写 final 应继续保持 `unattributed`，stage 写入应能正常发布。不能只验证新工具本身可执行，还要验证它确实位于 receipt fd 可用的进程层。

**可迁移的教训**

收紧安全门槛时，把「拒绝旧路径」和「提供新路径」视为同一个变更。迁移完成的判据不是闸门测试通过，而是真实客户端能完成一次端到端交付。逃生路径必须仍然满足安全不变量；否则它不是部署修复，只是换了一个名字的绕过。

**证据与复现要点**

`tests/test_r30_writer_tool_and_ledger.py` 同时保留两类断言：使用 emitter 的文件和目录可以获证；同一批中混用普通复制时，无收据目录仍为 `unattributed`，整批不发布。`tests/test_r31_stage_path.py` 则覆盖工具 shell 丢失 fd 后改走 stage 的完整发布路径，并确认失败预检不会改动原 final。

---

<a name="real-ledger-shape"></a>

## ⑮ 新格式测试全过，为什么真实账本一上线就不可用？

**现象**

一次迁移边界判据改动后，依赖这本账的整站服务不可用了约一小时。问题没有出现在新写的事件上，而出现在升级前已经存在的历史形状上。全新账本、短小账本和单一格式账本都能通过，真实账本却同时含有多个时代的遗留结构。

这些结构包括：migration boundary 落在现代事件前缀内部；旧 envelope 有 actor、detail 却没有 `op_id`；边界之后仍夹着不带写入语义的 session 观察行；旧收据表按复合键只保留最后一次写入，早期事件的独立收据已经不在；部分历史带着很长的冗余祖先数组；收据表还残留旧格式行。任何一个简化假设都可能把其中一类误读成缺证。

**根因**

测试样本描述的是开发者预期中的格式，不是数据实际长成的样子。迁移代码面对的不是一份「旧格式文件」加一份「新格式文件」，而是一条经过多次写入、重试、压缩和补记的时间线。边界只是其中一个字段，不能替每条事件决定它是否需要收据。

只读查询也不是天然低风险。如果查询路径会顺手建立索引、修复 marker 或压缩收据，演练本身就可能改变证据对象。没有前后摘要对比，就无法证明演练没有副作用。

**如何修复**

先把真实形状固定成脱敏的合成 fixture，再改判据。fixture 不必复制业务内容，但必须保留字段有无、事件交错顺序、边界相对位置、收据保留策略和祖先链长度。混合区、旧 envelope、session 注记、孤立收据和超长历史分别建立正反用例，避免一个综合样本遮住多个失败原因。

在变更判据前做只读演练：读取事件与收据，检查 `receipt_state`、`source_proven`、migration boundary 和首个现代事件的位置，再用另一个实例重读并比较结论。对 ledger、receipts、同步锚点分别计算演练前后的 sha256，确认读取没有写入。需要验证压缩时另用可写副本，把只读兼容性与数据重写分开观察。

上线检查还应包含「旧版本读新数据」和「新版本读旧数据」两种方向，以及失败后的回退步骤。这样，边界判据错误会在副本或演练阶段暴露，而不是由所有在线消费者共同发现。

**可迁移的教训**

迁移测试的基本单位不是格式版本号，而是历史形状。样本里应保留那些「不合理但确实存在」的组合。对 append-only 证据做演练时，零写入本身也是验收判据；只比较查询结论，不足以证明查询安全。

**证据与复现要点**

`tests/test_r27_real_ledger_shape.py` 明确构造了新 writer 不会自然产生的历史形状。`tests/test_r30_writer_tool_and_ledger.py` 又加入真实形状的固定样本和只读 drill，检查收据状态、来源证明、边界位置以及三份证据文件的摘要不变。这里的复现要点是形状与零写入，不依赖任何私人账本内容。

---

<a name="audit-binding"></a>

## ⑯ 为什么一个 verified 布尔值不足以支持事后复盘？

**现象**

审计记录里出现「writer_verified=false，但字节已经进入发布结果」这类组合时，读者很难回答三个问题：系统是否证明了作者，最终是否采纳了字节，失败后能否安全补偿。如果只保存一个 verified 或 authorized 布尔值，这三种能力会被压成同一个含义。之后即使发现判断过宽，也无法从台账还原当时究竟授予了什么。

模糊归因还会影响补偿。对未知作者的字节执行回滚，可能把另一个进程刚写的内容覆盖掉。于是「有旧快照」也不等于「可以恢复旧快照」；是否拥有当前版本的归属证明必须先回答。

**根因**

审计模型把事实和能力混在了一起。作者证明是一种证据结论，字节采纳是一次提交决定，可补偿则是由两者共同约束的操作能力。它们可以出现不同组合，不能共用一个布尔值。即使当前策略只允许全为真的组合，也应分别持久化，否则未来策略变化或异常路径会丢失语义。

只在日志里临时打印这些字段也不够。日志可能与发布版本分离，事后无法证明字段对应哪一份 manifest，更无法发现记录后来被改动。

**如何修复**

按目标分别记录 `author_proven`、`bytes_adopted`、`compensatable`，并保留 `attribution_basis`。当前直写策略中，只有 writer receipt 能使 `author_proven=true`；`compensatable` 要求字节已采纳且作者已证。诊断可以保留 `writer_verified` 便于读取，但不能让它替代三项独立能力。

同一份 attribution 结构进入 `direct_write_authorized` 事件、`done.published_version` 和 authority sidecar。计算 `commit_id` 的版本对象也包含 attribution，使归因与发布内容一起被提交绑定。复核者从 commit 出发，既能定位被采纳的字节，也能定位当时采用的证据类型与补偿能力。

**可迁移的教训**

审计字段应围绕复核问题设计，而不是围绕当前分支方便设计。至少把「观察到了什么」「因此允许了什么」「事后能撤销什么」分开。字段进入内容寻址或提交摘要后，审计才与具体版本绑定；否则它只是一段可能脱离对象的注释。测试里应直接删除 attribution 再重算 commit，确认绑定确实生效。

**证据与复现要点**

`tests/test_r28_cli_direct_attribution.py` 检查了三种能力可以分离表示，并验证文件、目录的 attribution 在授权事件、done、published version 和 sidecar 中一致。相关用例还会去掉 attribution 后重算 `commit_id`，要求结果不同。`src/foreman_plane/runner.py` 负责把这些字段带入版本与提交绑定。

---

<a name="receipt-fd"></a>

## ⑰ 凭证环境变量明明存在，为什么子 shell 仍拿不到凭证？

**现象**

调度层通过继承的文件描述符传递 writer receipt 通道，并用 `FOREMAN_WRITE_RECEIPT_FD` 告诉直接子进程 fd 编号。直接子进程和包装脚本都能看到它，另一个 CLI agent 执行器启动的工具 shell 却只保留标准输入、输出和错误，非 stdio fd 被关闭。

结果是环境变量仍在，编号看起来也正确，真正执行 `os.fstat(fd)` 却得到 `Bad file descriptor`。上层以为凭证已经传到，下层实际上没有通道。如果写接口不预检，可能先改 final 再发现无法发 receipt；如果操作者只看环境变量，则会反复重试同一条必然失败的路径。

**根因**

环境变量和文件描述符遵循不同的继承规则。变量会随环境复制，fd 则需要在每次创建子进程时显式保留。Python 的 subprocess 默认还会关闭不需要的 fd；多一层执行器或工具 shell，就多一次丢失的可能。传递一个 fd 编号字符串，并不等于传递它引用的打开文件。

**如何修复**

先把诊断做成可发现的一步。可以运行 `python3 <repo>/scripts/check_receipt_fd_chain.py --json`，检查当前进程与祖先进程的 fd 状态；最小检查则是对变量给出的编号执行 `os.fstat`。诊断程序只读，不向 receipt 通道写调试内容。

对于自己创建的孙进程，显式使用 `pass_fds` 保留对应 fd。对于无法修改、会关闭非 stdio fd 的执行器，不绕过它的进程模型，也不裸写 final；改用 `foreman-plane stage-path <final> --json` 取得 stage 地址。写接口在打开目标前执行 `fstat` 和零字节写预检，确保 fd 不可用时原目标保持不动。

这条兜底路径不依赖伪造 receipt。stage 发布本来就有独立的验收和清单检查，因此可以承接无法直写的执行体，同时保持「无 writer receipt 不归属直写」的规则不变。

**可迁移的教训**

凡是依赖继承能力的协议，都要测试至少两跳进程，而不是只测父进程到直接子进程。错误信息应区分「变量未设置」「编号非法」「fd 已关闭」「通道不可写」，并紧邻给出下一步。诊断无法在当前层修复时，提供一条不依赖该能力的正式路径，比要求操作者反复调整 shell 更可靠。

**证据与复现要点**

`tests/test_r31_stage_path.py` 构造了两跳进程：第一跳持有 fd，第二跳只继承环境变量而不继承 fd；探针据此识别丢失位置。端到端用例还验证 emitter 预检失败不会碰 final，随后改走 stage 可以发布文件和目录。`scripts/check_receipt_fd_chain.py` 提供只读检查，`src/foreman_plane/cli.py` 提供 stage 地址计算。

---

<a name="stage-e2e-budget"></a>

## ⑱ 兜底通路单测全过，为什么大仓库与资源预算仍会卡住交付？

**现象**

stage 兜底（见案例 ⑭、⑰）上线后，单元测试都是绿的，但真实交付里接连碰到三个边界问题：

1. 一个目录因为先前留下未归属的字节而被标为 untrusted，stage 不再预填（seed）现物副本。小目录演练里，只把改动过的几个源码文件放进 stage 就能发布成功；换成带 `.git` 松散对象、数百个受管文件和大文件的真实仓库时，发布后现物里原有的受管文件与 stage 清单对不上，整批提交被清单核验拒绝。若在 stage 仓库里直接执行提交而不关掉自动打包，`.git` 内的受管文件集合也会跟着变。文档里还有一句「同步后清理字节码缓存」，让读者误以为非受管的缓存目录也必须清掉才算干净。
2. 案例 ⑬ 去掉了祖先数组的长度上限后，`retry_of_op_ids` 不再有任何资源上限。一旦出现异常超长的祖先数组，逐行解码和元素检查会消耗大量内存与处理时间。可是如果另加一个「资源超限」的新状态，下游大量只判断「是否等于 UNKNOWN」的拒单逻辑就会把它当成正常状态放行。
3. `write tree` 先把整棵目录的文件字节全部读进内存字典，再开始写目标目录并逐文件写收据。等收据通道总量超过 4 MiB 被采集端判为超限（`oversized`）时，目标目录已经被写入了一部分文件。

**根因**

- **端到端样本形状失真。** 已有 stage 测试只证明「改过的文件能进 final」，没有覆盖「untrusted 目录必须自产完整受管文件集合 + 真实版本控制松散对象 + 大文件」的组合。而目录发布器是只增写、不删除现物多余受管文件的：stage 里少放一个现物已有的受管文件，现物就多出一个 stage 清单里没有的文件，集合相等检查必然失败。这是测试样本与发布语义之间的缺口，不是把文件拷进 stage 的动作错了。
- **格式合法性与资源预算混为一谈。** 把数组长度写成格式合法性条件，会误伤真实存在的长历史；完全不设资源上限，又会给异常输入留下内存与解码开销的口子。与此同时，拒单安全性来自全链路统一的 fail-closed 状态：新增一个平行的枚举值，却不改所有消费者的判据，等于悄悄打开一条 fail-open 旁路。
- **预算检查排在副作用之后。** 收据通道的 4 MiB 上限本来是接收端的兜底防线，只有数据真的写进通道才会触发；写树工具把读文件、写目标、发收据串成一趟做完，事后防线触发时破坏已经造成。

**如何修复**

1. **补齐 untrusted 大仓库 stage 的端到端回归并修正文档口径。** 构造带真实 `.git` 松散对象、数百个受管文件和大文件的 untrusted 目录：在没有收据 fd 的孙进程里调用 `foreman-plane stage-path` 取 stage 地址，先从开局快照或已验证副本拷入完整目录树（保留备份子目录等其余受管文件与目录结构，不只拷顶层改动的文件），再覆盖改动文件；在 stage 仓库里用 `git -c gc.auto=0` 提交，避免自动打包改变受管文件集合，随后走完正常验收与发布。另加两个直接单测锁住边界：「stage 缺现物受管文件 + 发布只增写不删」必须因集合不等被拒，清单核验函数直接拒绝不等集合。文档同步说明字节码缓存是非受管文件，同步后存在属于正常现状，不影响清单、发布与归属，清理它只是可选动作。
2. **祖先数组上限采用「安全版」：保持 fail-closed，另加诊断字段。** 设独立的资源上限常量（默认 `10**6`，可在构造账本时配置），元素格式校验仍只检查类型，不改「格式本身不设固定长度上限」的约定。当某行祖先数组长度严格大于上限时，读取收据表在逐项扫描前直接拒绝并返回 `UNKNOWN`：收据状态为 `UNKNOWN`、来源证明为否，租约与提交准入继续按 `UNKNOWN` 拒单，写前意图同样拒绝写入。诊断则放在 `Ledger.resource_error_code`（固定值 `ledger_resource_limit`）和 `resource_error_reason`（记录实际长度、上限、行下标与操作 ID），并镜像到只读决策快照；表恢复正常后，下次读取自动把这两个字段清回空值。
3. **`write tree` 改用写前预扫描代替事后拦截。** 把写树拆成两阶段：第一阶段只遍历目录、筛出受管相对路径（排除缓存目录、符号链接与非普通文件），不读任何文件字节，按「受管文件数 × 约 250 字节」估算收据通道字节数；预估值超过共用的 4 MiB 上限常量时，在读取文件内容、创建或改写目标目录、写收据描述符之前直接报错退出（退出码 1），错误信息明确写出 `oversized`、预扫描估算值以及「目标未被改动」，并提示分批写入或改用 stage 路径。第二阶段才读取字节并写入目标。

**可迁移的教训**

- 兜底通路不能只靠「能发布一个小文件」的单测验收。涉及目录交付时，端到端测试要带上真实的未证明基线、版本控制内部对象、数百受管文件和大文件，并把「stage 少一个受管文件就整批拒发」写成显式负例。文档口径必须与受管集合的实现一致，非受管缓存不能写成验收条件。
- 给安全机制加「资源上限」时，把格式合法性与资源预算分开：格式按内容校验，预算超限走资源层保护。如果下游已经依赖一个统一的 fail-closed 状态做拒单，超限路径就必须继续返回那个状态，把「为什么被拒」放进独立的诊断字段，而不是新造一个状态枚举去考验所有消费者的覆盖面。
- 对有副作用的批量写操作，预算检查要做在副作用之前的纯只读预扫描里（只数路径、按经验常数估字节），不要等通道写爆或目标写了一半再事后报错。预检报错还应同时给出可行的下一步（拆批或换通路），否则安全拒绝又会变成操作者的新卡点。

**证据与复现要点**

`tests/test_r32_stage_and_resource_limits.py` 新增 12 个测试，覆盖 untrusted 大目录 stage 全链路发布、缺受管文件拒发与清单核验负例、祖先数组上限边界与恢复后诊断清零、超限仍按 `UNKNOWN` 拒单，以及 `write tree` 预扫描超限时目标与收据通道均未被触碰。

---

## 小结：把证明、判据和通路放在一起验收

| 案例 | 表面症状 | 真正需要修正的地方 |
| --- | --- | --- |
| ⑫ 同字节冒名 | 内容都对，作者却未知 | 内容摘要与 writer receipt 分工 |
| ⑬ 魔法数 UNKNOWN | 合法长历史被整本拒绝 | 逐事件取证，压缩前重建祖先链 |
| ⑭ 合法任务整批拒绝 | 严格门槛没有客户端通路 | 同时交付 emitter 与 stage 路径 |
| ⑮ 真实账本不可用 | 新格式样本覆盖不了旧形状 | 固定真实形状，先做零写入演练 |
| ⑯ 审计无法复盘 | 一个布尔值承载多种能力 | 分项持久化并进入 commit 绑定 |
| ⑰ 子 shell 丢凭证 | 环境变量存在，fd 实际关闭 | 可发现诊断、显式继承、stage 兜底 |
| ⑱ 大仓库与预算边界 | 兜底单测通过，真实大目录与超限仍出问题 | 完整受管集合 e2e、fail-closed 加诊断、写前预扫描 |

⑫–⑰ 这六个案例可以合成一条检查顺序：先问证据能证明什么，再问判据是否误伤合法形状，最后问操作者是否有一条仍然满足证明要求的交付路径。案例 ⑱ 接着检查这条交付路径在真实数据规模与资源边界下是否依然成立。相关修复横跨 R25–R32：R25–R31 把全量回归从 686 条增加到 775 条，R32 再增加 12 条；当前测试结果为 **787 passed**（另有 **68 subtests** 通过）。数量本身不是正确性的证明，真正重要的是新增用例把同字节外部写入、超限历史、断链压缩、混合交付、两跳 fd 丢失以及大目录集合完整性都变成了可重复检查的形状。
