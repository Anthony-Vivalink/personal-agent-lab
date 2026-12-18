#!/usr/bin/env bash
# run_all_checks.sh —— 本仓库自带的全部自检，一条命令跑完。
#
#   1) packages/acceptance 的判据单测（unittest，无第三方依赖）
#   2) 与外部实现逐样本比对（--reference 指向外部 acceptance_spec.py 时才跑）
#   3) examples/fake-agent 的完整闭环演示（真派单、真执行、真判定）
#
# 用法： bash run_all_checks.sh
# 依赖： python3；foreman-plane 的 CLI 用 FOREMAN_PLANE_CLI 或 PATH 指定。
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAIL=0

echo "########## 1) 判据实现单测 ##########"
# 说明：本机没装 pytest（真实报错见 docs/99-交付自检.md 第 2 节），且授权范围禁止装依赖，
#      所以用标准库 unittest 等价跑。测试类继承 unittest.TestCase、文件名 test_*.py，
#      将来装上 pytest，同一批用例可以被 pytest 直接收集，不需要改写。
( cd "$HERE/packages/acceptance" && python3 -m unittest discover -s . -p 'test_*.py' ) || FAIL=1
echo

echo "########## 2) 与外部实现逐样本比对 ##########"
REFERENCE="${ACCEPTANCE_REFERENCE:-${HOME:-/home/user}/astrbot/data/tasks/acceptance_spec.py}"
if [ -f "$REFERENCE" ]; then
  ( cd "$HERE/packages/acceptance" && python3 parity_check.py --reference "$REFERENCE" \
      --base-dir "$HERE/examples/fake-agent" ) || FAIL=1
else
  echo "[skip] 外部实现不存在，跳过：$REFERENCE"
fi
echo

echo "########## 3) fake-agent 闭环演示 ##########"
( cd "$HERE/examples/fake-agent" && bash run_demo.sh ) || FAIL=1
echo

echo "########## 结论 ##########"
if [ "$FAIL" = "0" ]; then echo "全部通过"; else echo "有失败项，见上"; fi
exit "$FAIL"
