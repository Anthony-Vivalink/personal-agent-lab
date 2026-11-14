# 99-reverify · ASCII 路径的真实机器门复验（T-20261114-28）

> **任务**：T-20261114-28 —— 上一单（T-20261114-26）机器门 verdict=fail，
> **勘误（2026-11-14 20:26，主脑抽验时发现）**：本文初稿把本单号写成 `T-20261114-27`，
> 那是 20:03:53 被闸门挡下、**未执行**的首次派单尝试（台账 phase=blocked）；
> 实际执行本单的是 **T-20261114-28**（20:04:47 running → 20:07:38 done，acceptance_ok=True / verdict=pass）。
> 只改任务号，**未动任何实测数字与输出**。
> 根因是**验收判据的路径段含中文**被契约正则判成 `acceptance_invalid`，产物本身合格。
> 本单把判据换成 ASCII 路径后，做一次**真跑**的复验，并把真命令与真输出原样留档。
> **复验时间**：2026-11-14 20:06:52 CST
> **口径**：本文所有输出**逐字来自实跑**，原始输出在 `docs/evidence/`（由
> `docs/evidence/reverify_run.sh` 生成，可原样复跑）；**没有一条结论是手写代替实跑的**。

---

## 0. 一句话结论

ASCII 路径的判据串在**两条互相独立的生产判定链**上都判通过：

| 判定链 | 入口 | 结论 | 退出码 |
| --- | --- | --- | --- |
| 生产侧判定函数 | `import acceptance_spec`（`/root/astrbot/data/tasks/acceptance_spec.py`） | `acceptance_ok = True`，`reason = None` | **0** |
| 生产包 CLI | `foreman-plane verify --acceptance ... --json` | `{"ok": true, "reason": null}` | **0** |

**产物指纹**：路径 `/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md`，字节 **22089**，sha256 `81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f`。

反面对照（同一判据串，只把路径换成中文）→ 两个链都判 `acceptance_invalid`，
foreman-plane CLI 退出码 **3** —— 这正是上一单假失败的成因：
**文件一个字节都没读，产物合不合格这个问题压根没被问到**。

---

## 1. 判定源与判据串（先读语义，再实跑，不臆造字段）

| 事实 | 值 | 来源 |
| --- | --- | --- |
| 判定模块 | `/root/astrbot/data/tasks/acceptance_spec.py` | 本机生产侧（只读引用，未修改） |
| 该模块 sha256 | `d2fb34f9292bce2e9a5e32448ee7b15daeb998b0ed8936ff8b40ce83eaf571f9` | 实测 |
| 路径白名单正则 | `^[A-Za-z0-9_\-./~]{1,200}$` | `acceptance_spec.py:91`（`ACCEPT_PATH_RE`） |
| 判定入口 | `verify(acceptance, exit_code=None, base_dir=None)` → `{"ok","path","checks","reason"}` | `acceptance_spec.py`（`verify` / `_verify_impl`） |
| 判据串（本次） | `personal-agent-lab/docs/99-delivery-selfcheck.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照` | 本单任务卡【验收】 |
| `contains` 值 | **一律不带引号**：`pytest` / `全部通过` / `踩坑` / `对照` | 本仓库派单规范（README §4.1） |

`base_dir` = `/root/Documents/deepseek-harness/default-workspace`（判据串里的路径是**相对路径**，按任务 workdir 解析）。

---

## 2. 复验一 · 生产侧判定函数实跑

### 2.1 真命令（可原样复制）

```bash
bash docs/evidence/reverify_run.sh          # 一条命令跑完本单全部复验
# 或只跑判定函数：
python3 - "$SPEC" "$BASE" "$ACC_EN" "$ACC_CN" <<'PY'   # 见 docs/evidence/reverify_run.sh 第 1 段
```

### 2.2 真实输出（逐字，`docs/evidence/reverify_acceptance_spec.txt`）

```
判定源 module file : /root/astrbot/data/tasks/acceptance_spec.py
ACCEPT_PATH_RE     : ^[A-Za-z0-9_\-./~]{1,200}$
判定源 sha256      : d2fb34f9292bce2e9a5e32448ee7b15daeb998b0ed8936ff8b40ce83eaf571f9
==================== ASCII 路径 ====================
acceptance 串 : personal-agent-lab/docs/99-delivery-selfcheck.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照
{
  "ok": true,
  "path": "/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md",
  "checks": [
    {
      "name": "exists",
      "expected": true,
      "actual": true,
      "ok": true
    },
    {
      "name": "min_bytes",
      "expected": 2500,
      "actual": 22089,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "pytest",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "全部通过",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "踩坑",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "对照",
      "actual": null,
      "ok": true
    }
  ],
  "reason": null
}
acceptance_ok = True | reason = None
产物路径  = /root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md
产物字节  = 22089
产物 sha256 = 81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f
==================== 中文路径（反面对照） ====================
acceptance 串 : personal-agent-lab/docs/99-交付自检.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照
{
  "ok": false,
  "path": "personal-agent-lab/docs/99-交付自检.md",
  "checks": [],
  "reason": "acceptance_invalid"
}
acceptance_ok = False | reason = acceptance_invalid
```

### 2.3 三条硬指标（从上面输出里读出来的实际值，不是结论复述）

| 指标 | 实际值 |
| --- | --- |
| `acceptance_ok` | **True** |
| `reason` | **None**（不是 `acceptance_invalid`，也不是 `acceptance_criterion_failed`） |
| 产物路径 | `/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md` |
| 产物字节 | 22089（判据要求 ≥ 2500） |
| 产物 sha256 | `81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f` |
| 逐条判据 | exists=True / min_bytes（期望 2500，实际 22089）=True / contains `pytest` / contains `全部通过` / contains `踩坑` / contains `对照` —— **4 条 contains 全部 ok=True** |

---

## 3. 复验二 · foreman-plane CLI 实跑（生产包，另一条独立链）

### 3.1 真命令

```bash
/root/foreman-tasks/venv/bin/foreman-plane verify \
  --acceptance "personal-agent-lab/docs/99-delivery-selfcheck.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照" \
  --base-dir "/root/Documents/deepseek-harness/default-workspace" \
  --json
echo "RC=$?"
```

### 3.2 真实输出（逐字，`docs/evidence/reverify_foreman_plane_ascii.json`）

```
{
  "ok": true,
  "path": "/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md",
  "checks": [
    {
      "name": "exists",
      "expected": true,
      "actual": true,
      "ok": true
    },
    {
      "name": "min_bytes",
      "expected": 2500,
      "actual": 22089,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "pytest",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "全部通过",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "踩坑",
      "actual": null,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "对照",
      "actual": null,
      "ok": true
    }
  ],
  "reason": null
}
```

退出码：**0**（`ok=true` 时返回 0）。

---

## 4. 反面对照 · 同一判据串、只把路径换成中文

### 4.1 真命令

```bash
/root/foreman-tasks/venv/bin/foreman-plane verify \
  --acceptance "personal-agent-lab/docs/99-交付自检.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照" \
  --base-dir "/root/Documents/deepseek-harness/default-workspace" \
  --json
echo "RC=$?"
```

### 4.2 真实输出（逐字，`docs/evidence/reverify_foreman_plane_chinese.json`）

```
{
  "ok": false,
  "path": "personal-agent-lab/docs/99-交付自检.md",
  "checks": [],
  "reason": "acceptance_invalid"
}
```

退出码：**3**。

### 4.3 这条对照说明什么

- `checks` 是**空数组**，`path` 只是原样回显 —— 说明**文件一个字节都没读**，
  「产物合不合格」根本没进入判定（`acceptance_invalid` 发生在读文件之前）。
- 中文那份文件**内容与 ASCII 那份逐字相同**（第 7 节 sha256 一致）——
  **内容合格救不了路径非法**：判据先看路径，再看内容。
- 结论落到仓库约定：**验收路径段必须全 ASCII**，中文名只作可读副本保留
  （已写死在本仓库 `README.md` §4.1 与 `docs/07-踩坑实录.md` ⑥）。

---

## 5. 交叉验证 · 仓库自带参考实现结论一致

本仓库 `packages/acceptance/acceptance_spec.py`（与生产侧同语义实现）跑**同一条判据串**，
退出码 **0**，输出：

```
{
  "ok": true,
  "path": "/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md",
  "checks": [
    {
      "name": "exists",
      "expected": true,
      "actual": true,
      "ok": true
    },
    {
      "name": "min_bytes",
      "expected": 2500,
      "actual": 22089,
      "ok": true
    },
    {
      "name": "contains",
      "expected": "pytest",
      "actual": null,
      "ok": true,
      "matched": "literal",
      "matched_value": "pytest"
    },
    {
      "name": "contains",
      "expected": "全部通过",
      "actual": null,
      "ok": true,
      "matched": "literal",
      "matched_value": "全部通过"
    },
    {
      "name": "contains",
      "expected": "踩坑",
      "actual": null,
      "ok": true,
      "matched": "literal",
      "matched_value": "踩坑"
    },
    {
      "name": "contains",
      "expected": "对照",
      "actual": null,
      "ok": true,
      "matched": "literal",
      "matched_value": "对照"
    }
  ],
  "reason": null
}
acceptance_ok = True | reason = None
```

与第 2、3 节两条生产链结论一致，无分歧。

---

## 6. 仓库全套自检实跑（`run_all_checks.sh`）

### 6.1 真命令

```bash
cd /root/Documents/deepseek-harness/default-workspace/personal-agent-lab && bash run_all_checks.sh; echo "RC=$?"
```

### 6.2 真实输出（尾部，逐字；完整日志 `docs/evidence/reverify_run_all_checks.log`）

```
论", "acceptance_unparsed": false, "detail": {"reason": "dependency_unknown", "missing": ["T-20261114-9009"], "notes": ["dependency T-20261114-9009 is not present in the ledger"], "depends_on": ["T-20261114-9009"], "depends_on_unparsed": false, "needs_api": [], "needs_api_unparsed": false, "acceptance": "out/blocked_note.md::min_bytes=200::contains=结论", "acceptance_unparsed": false}}

== 8. 台账汇总 ==
T-20261114-9001	done	pass
T-20261114-9002	done	pass
T-20261114-9003	blocked	None

== 9. 独立验收判定（派单方视角，不看执行体回执）==
ok: True
path: /root/Documents/deepseek-harness/default-workspace/personal-agent-lab/examples/fake-agent/out/analysis_note.md
  exists: expected=True actual=True ok=True
  min_bytes: expected=400 actual=449 ok=True
  contains: expected=结论 actual=None ok=True
  contains: expected=闭环 actual=None ok=True
[exit_code=0]

== 10. 产物落盘情况 ==
total 8
-rw-r--r-- 1 root root 449 Nov 14 20:06 analysis_note.md
-rw-r--r-- 1 root root 368 Nov 14 20:06 upstream_note.md

########## 结论 ##########
全部通过
```

退出码：**0**，末行结论「**全部通过**」。
（本机**没有 pytest**，自检用标准库 `unittest` 等价跑；详见 `docs/99-交付自检.md` 第 1 节。
本单**没有安装任何依赖**。）

---

## 7. 产物指纹与孪生一致性

```
$ md5sum docs/99-交付自检.md docs/99-delivery-selfcheck.md
383e79b07e4e80277a0df7e5e62baf4c  docs/99-交付自检.md
383e79b07e4e80277a0df7e5e62baf4c  docs/99-delivery-selfcheck.md
```

| 项 | 值 |
| --- | --- |
| 交付产物（ASCII，验收串指向它） | `/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-delivery-selfcheck.md` |
| 字节数 | 22089 |
| sha256 | `81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f` |
| 中文孪生 | `/root/Documents/deepseek-harness/default-workspace/personal-agent-lab/docs/99-交付自检.md` |
| 中文孪生字节数 | 22089 |
| 中文孪生 sha256 | `81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f` |
| 两份是否逐字一致 | **是**（sha256 相同即内容相同） |

> 约定：两份 99 文件**改一份就同步另一份**，改完用 `md5sum docs/99-*.md` 复核。

---

## 8. 本单 git commit

| 项 | 值 |
| --- | --- |
| 本单主提交 hash | `7aa37790b654025dd4594a13d303ccfee6780a11` |
| 该提交包含 | 本单全部改动：`README.md` / `docs/00-架构总览.md` / `docs/07-踩坑实录.md` / `docs/08-与手册对照.md` / `docs/99-交付自检.md` / `docs/99-delivery-selfcheck.md` / `docs/99-delivery-selfcheck-reverify.md` / `docs/evidence/*` / `NOTICE` / `packages/acceptance/*` / `run_all_checks.sh` |
| push | **没有 push**（`git remote` 为空，未 `git remote add`） |
| 改上游真源 | **没有**（`/root/astrbot/data`、`foreman-plane` 只读引用，未改） |
| 记录本 hash 的提交 | 本文件的 hash 回填提交（只改本文第 8 节这一处）：`git log --oneline -1` 可查。其 hash 不写回本文件（自我引用会无限循环），写在交付说明里 |

复核命令：

```bash
cd /root/Documents/deepseek-harness/default-workspace/personal-agent-lab
git log --oneline -3
git show --stat 7aa37790b654025dd4594a13d303ccfee6780a11
git remote -v        # 期望：空输出
```

---

## 9. 证据指针表

| # | 结论 | 证据 |
| --- | --- | --- |
| 1 | ASCII 路径判据通过，`acceptance_ok=True` | 本文第 2 节（原始输出 `docs/evidence/reverify_acceptance_spec.txt`） |
| 2 | foreman-plane CLI 独立复核同样通过，RC=0 | 本文第 3 节（`docs/evidence/reverify_foreman_plane_ascii.json`） |
| 3 | 中文路径恒判 `acceptance_invalid`，RC=3 | 本文第 4 节（`docs/evidence/reverify_foreman_plane_chinese.json`） |
| 4 | 路径白名单正则不含非 ASCII | `/root/astrbot/data/tasks/acceptance_spec.py:91`（`ACCEPT_PATH_RE`） |
| 5 | 仓库全套自检「全部通过」，RC=0 | `docs/evidence/reverify_run_all_checks.log`（本文第 6 节） |
| 6 | 两份 99 文件逐字一致 | 本文第 7 节 md5 / sha256 实测 |
| 7 | 产物字节 ≥ 2500 且 4 条 contains 全命中 | 本文第 2.3 节的 `checks` 明细 |
| 8 | 本单全部结论可一键复跑 | `docs/evidence/reverify_run.sh`（本单新增，已随提交入库） |

---

## 10. 本单没做的事（如实声明）

| 没做 | 原因 |
| --- | --- |
| 没有放宽生产侧路径正则 | `/root/astrbot/data` 不在本单授权范围内（只读引用） |
| 没有安装 pytest | 授权范围明令禁止装依赖；自检用标准库 `unittest` 等价跑 |
| 没有 push / 没有加 remote | 授权范围明令禁止；仓库定位是个人学习用 |
| 没有改 foreman-plane | 授权范围明令禁止；只做只读调用 |
| 没有伪造任何输出 | 全部命令可原样复跑，原始输出留档在 `docs/evidence/` |

---

## 11. 顺带修掉的一处文档不实描述（本单任务 2）

`docs/08-与手册对照.md` 组 4 原写「台账事件流（`data_v4.db`，append-only …）」——
**本机不存在这样的台账**：`/root/astrbot/data/data_v4.db` 是 AstrBot **平台库**
（实测 20 张表：`conversations` / `cron_jobs` / `api_keys` / `platform_sessions` /
`platform_message_history` / `personas` / `preferences` …），**没有任务事件表**。
真实台账是 append-only 的 JSONL：`/root/astrbot/data/dsh_task_audit.jsonl`
（实测 201 行，phase = dispatch / running / done / blocked / accepted / cancelled /
orphaned / rejected）与 `/root/foreman-tasks/home/ledger.jsonl`。
同组里属实的 `shared/qq_outbox.py`（32057 字节，真实存在）保留不动。
错因与教训（凭目录印象写路径、没打开看内容）已写进该组「差在哪」栏。
