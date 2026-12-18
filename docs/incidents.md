# 11 个故障案例：结果看起来对，证据对吗？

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
