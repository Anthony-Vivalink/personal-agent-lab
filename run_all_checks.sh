#!/usr/bin/env bash
# run_all_checks.sh —— 本仓库自带的全部自检，一条命令跑完。
#
# 先生成新产物，再比对，避免两边同时报 artifact_missing 却被当成一致。
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
trap 'echo "有失败项，见上" >&2' ERR

echo "########## 1) 判据与执行体单测 ##########"
python3 -m unittest discover -s "$HERE/packages/acceptance" -p 'test_*.py'

echo "########## 2) fake-agent 闭环演示 ##########"
bash "$HERE/examples/fake-agent/run_demo.sh"

echo "########## 3) 与外部实现逐样本比对 ##########"
REFERENCE="${ACCEPTANCE_REFERENCE:-$(python3 -c 'from pathlib import Path; print(Path.home())')/astrbot/data/tasks/acceptance_spec.py}"
if [ -f "$REFERENCE" ]; then
  python3 "$HERE/packages/acceptance/parity_check.py" --reference "$REFERENCE" \
      --base-dir "$HERE/examples/fake-agent"
else
  echo "[skip] 外部实现不存在，跳过：$REFERENCE"
fi
echo "########## 结论 ##########"
echo "全部通过"
