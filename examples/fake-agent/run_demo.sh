#!/usr/bin/env bash
# run_demo.sh —— 把 fake-agent 的完整闭环真跑一遍，并把真实终端输出打出来。
#
#   闭环 = 派单 -> 依赖闸门 -> 执行 -> 产物 -> 验收判定 -> 台账事件
#
# 用法：bash run_demo.sh。每次只重建脚本旁的 out/ 和 .foreman-home/。
set -euo pipefail
HERE="$(realpath -e -- "${BASH_SOURCE[0]}")"; HERE="$(dirname -- "$HERE")"
# 不继承外部台账路径，也不复用上轮事件或产物。
export FOREMAN_HOME="$HERE/.foreman-home"
export PYTHONDONTWRITEBYTECODE=1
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

echo "== 0. 重置本地实验台账与产物 =="
for dir in "$HERE/out" "$FOREMAN_HOME"; do
  if [[ -L "$dir" || "$(realpath -m -- "$dir")" != "$dir" ]]; then
    echo "拒绝清理非实验目录：$dir" >&2
    exit 1
  fi
done
rm -rf -- "${HERE:?}/out" "${HERE:?}/.foreman-home"
mkdir -- "$HERE/out" "$FOREMAN_HOME"
cp "$HERE/agents.json" "$FOREMAN_HOME/agents.json"
echo "FOREMAN_HOME=$FOREMAN_HOME"

run() {   # run <label> <expected-rc> <args...>
  local label="$1"; local want="$2"; shift 2
  echo "== $label =="
  local rc=0
  "$FP" "$@" || rc=$?
  echo "[exit_code=$rc]"
  if [ "$rc" != "$want" ]; then
    echo "[UNEXPECTED] expected exit_code=$want got $rc" >&2
    return 1
  fi
  echo
}

run "配置" 0 config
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

run "6. 台账事件流：T-20261114-9001" 0 ledger show T-20261114-9001
run "7. 台账事件流：T-20261114-9003（只有 blocked，没有 dispatch）" 0 ledger show T-20261114-9003
run "8. 台账汇总" 0 ledger list
run "9. 独立验收判定（派单方视角，不看执行体回执）" 0 \
  verify --acceptance "out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环" --base-dir "$HERE"
echo "== 10. 产物落盘情况 =="
if [[ ! -s "$HERE/out/upstream_note.md" || ! -s "$HERE/out/analysis_note.md" || -e "$HERE/out/blocked_note.md" ]]; then
  echo "[UNEXPECTED] 缺少本轮上下游产物，或被拦任务产生了文件" >&2
  exit 1
fi
ls -l "$HERE/out/"
