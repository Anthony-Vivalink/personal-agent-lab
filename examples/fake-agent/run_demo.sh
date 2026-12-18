#!/usr/bin/env bash
# run_demo.sh —— 把 fake-agent 的完整闭环真跑一遍，并把真实终端输出打出来。
#
#   闭环 = 派单 -> 依赖闸门 -> 执行 -> 产物 -> 验收判定 -> 台账事件
#
# 用法：
#   bash run_demo.sh                # 清空本地实验台账后重跑（默认）
#   KEEP_LEDGER=1 bash run_demo.sh  # 保留上一次台账
#
# 前置：foreman-plane 的 CLI 必须在 PATH 上，或用 FOREMAN_PLANE_CLI 指定。
#   本机示例：<HOME>/foreman-tasks/venv/bin/foreman-plane（用 FOREMAN_PLANE_CLI 指定即可）
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export FOREMAN_HOME="${FOREMAN_HOME:-$HERE/.foreman-home}"
export FOREMAN_ACTOR="${FOREMAN_ACTOR:-lab}"
# 找 foreman-plane 的 CLI：显式指定 -> PATH 上的 foreman-plane/gongtou ->
# 常见 venv 位置的自动发现。找到哪个就用哪个，并在输出里说明用的是哪个。
resolve_cli() {
  if [ -n "${FOREMAN_PLANE_CLI:-}" ]; then echo "$FOREMAN_PLANE_CLI"; return 0; fi
  for name in foreman-plane gongtou; do
    if command -v "$name" >/dev/null 2>&1; then command -v "$name"; return 0; fi
  done
  local cand
  for cand in "$HERE"/../../*/venv/bin/foreman-plane "${HOME:-/home/user}"/*/venv/bin/foreman-plane  "${HOME:-/home/user}"/.local/bin/foreman-plane "$HERE"/../../.venv/bin/foreman-plane; do
    if [ -x "$cand" ]; then echo "$cand"; return 0; fi
  done
  return 1
}

if ! FP="$(resolve_cli)"; then
  echo "foreman-plane CLI not found" >&2
  echo "装好 foreman-plane，或用 FOREMAN_PLANE_CLI=/path/to/foreman-plane 指定路径" >&2
  exit 127
fi
echo "foreman-plane CLI: $FP"

if [ "${KEEP_LEDGER:-0}" != "1" ]; then
  echo "== 0. 重置本地实验台账（$FOREMAN_HOME）=="
  rm -rf "$FOREMAN_HOME"
fi
mkdir -p "$FOREMAN_HOME"
cp "$HERE/agents.json" "$FOREMAN_HOME/agents.json"
echo "FOREMAN_HOME=$FOREMAN_HOME"
"$FP" config
echo

run() {   # run <label> <expected-rc> <args...>
  local label="$1"; local want="$2"; shift 2
  echo "== $label =="
  "$FP" "$@"
  local rc=$?
  echo "[exit_code=$rc]"
  if [ "$rc" != "$want" ]; then
    echo "[UNEXPECTED] expected exit_code=$want got $rc" >&2
  fi
  echo
}

run "1. 上游任务 T-20261114-9002（无依赖，应放行并通过）" 0 \
  dispatch --file "$HERE/task_card_upstream.md" --agent fake --workdir "$HERE"

run "2. 下游任务 T-20261114-9001（依赖 9002，闸门放行后执行并通过）" 0 \
  dispatch --file "$HERE/task_card.md" --agent fake --workdir "$HERE"

run "3. 重复派单 T-20261114-9001（应被 duplicate_task 拦下）" 2 \
  dispatch --file "$HERE/task_card.md" --agent fake --workdir "$HERE"

run "4. 依赖不存在的 T-20261114-9003（应被依赖闸门拦下）" 2 \
  dispatch --file "$HERE/task_card_blocked.md" --agent fake --workdir "$HERE"

run "5. 再派一次 T-20261114-9003（注意：不是 duplicate_task —— blocked 不算已派单）" 2 \
  dispatch --file "$HERE/task_card_blocked.md" --agent fake --workdir "$HERE"

echo "== 6. 台账事件流：T-20261114-9001 =="
"$FP" ledger show T-20261114-9001
echo
echo "== 7. 台账事件流：T-20261114-9003（只有 blocked，没有 dispatch）=="
"$FP" ledger show T-20261114-9003
echo
echo "== 8. 台账汇总 =="
"$FP" ledger list
echo
echo "== 9. 独立验收判定（派单方视角，不看执行体回执）=="
"$FP" verify --acceptance "out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环" --base-dir "$HERE"
echo "[exit_code=$?]"
echo
echo "== 10. 产物落盘情况 =="
ls -l "$HERE/out/"
