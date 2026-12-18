#!/usr/bin/env bash
# reverify_run.sh —— ASCII 路径的真实机器门复验脚本（T-20261114-27）
#
# 用法： bash docs/evidence/reverify_run.sh
#
# 做四件事，全部是**只读**地调用生产判定链（不写上游、不装依赖、不 push）：
#   1) 直接 import 生产侧判定函数（默认 $HOME/astrbot/data/tasks/acceptance_spec.py，
#      可用 ACCEPTANCE_SPEC 覆盖），
#      对 ASCII 路径与中文路径各跑一次，原始输出落 reverify_acceptance_spec.txt
#   2) foreman-plane CLI（生产包）verify ASCII 路径 → reverify_foreman_plane_ascii.json
#   3) foreman-plane CLI verify 中文路径（反面对照）→ reverify_foreman_plane_chinese.json
#   4) 本仓库全套自检 run_all_checks.sh → reverify_run_all_checks.log
#
# 退出码：0 = ASCII 路径两条链都判通过；非 0 = 有失败项，看下面的 rc 打印。
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
BASE="$(cd "$REPO/.." && pwd)"
FP="${FOREMAN_PLANE_CLI:-$HOME/foreman-tasks/venv/bin/foreman-plane}"
SPEC="${ACCEPTANCE_SPEC:-$HOME/astrbot/data/tasks/acceptance_spec.py}"

ACC_EN="personal-agent-lab/docs/99-delivery-selfcheck.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照"
ACC_CN="personal-agent-lab/docs/99-交付自检.md::min_bytes=2500::contains=pytest::contains=全部通过::contains=踩坑::contains=对照"

FAIL=0

echo "########## 1) 生产侧判定函数 acceptance_spec.verify ##########"
python3 - "$SPEC" "$BASE" "$ACC_EN" "$ACC_CN" > "$HERE/reverify_acceptance_spec.txt" 2>&1 <<'PY'
import hashlib, json, os, sys
spec_path, base, acc_en, acc_cn = sys.argv[1:5]
sys.path.insert(0, os.path.dirname(spec_path))
import acceptance_spec as spec

print("判定源 module file :", spec.__file__)
print("ACCEPT_PATH_RE     :", spec.ACCEPT_PATH_RE)
print("判定源 sha256      :", hashlib.sha256(open(spec.__file__, "rb").read()).hexdigest())
for label, acc in (("ASCII 路径", acc_en), ("中文路径（反面对照）", acc_cn)):
    res = spec.verify(acc, exit_code=None, base_dir=base)
    print("=" * 20, label, "=" * 20)
    print("acceptance 串 :", acc)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print("acceptance_ok =", res["ok"], "| reason =", res["reason"])
    p = res.get("path") or ""
    if p and os.path.isfile(p):
        print("产物路径  =", p)
        print("产物字节  =", os.path.getsize(p))
        print("产物 sha256 =", hashlib.sha256(open(p, "rb").read()).hexdigest())
PY
rc1=$?
echo "rc=$rc1"
cat "$HERE/reverify_acceptance_spec.txt"
[ "$rc1" = "0" ] || FAIL=1

echo
echo "########## 2) foreman-plane verify · ASCII 路径 ##########"
"$FP" verify --acceptance "$ACC_EN" --base-dir "$BASE" --json > "$HERE/reverify_foreman_plane_ascii.json" 2>&1
rc2=$?
echo "rc=$rc2"
cat "$HERE/reverify_foreman_plane_ascii.json"
[ "$rc2" = "0" ] || FAIL=1

echo
echo "########## 3) foreman-plane verify · 中文路径（反面对照） ##########"
"$FP" verify --acceptance "$ACC_CN" --base-dir "$BASE" --json > "$HERE/reverify_foreman_plane_chinese.json" 2>&1
rc3=$?
echo "rc=$rc3"
cat "$HERE/reverify_foreman_plane_chinese.json"
echo "（中文路径预期 rc=3 / acceptance_invalid；rc=3 不算失败，见复验文件第 4 节）"

echo
echo "########## 4) 本仓库全套自检 run_all_checks.sh ##########"
( cd "$REPO" && bash run_all_checks.sh ) > "$HERE/reverify_run_all_checks.log" 2>&1
rc4=$?
echo "rc=$rc4"
tail -n 30 "$HERE/reverify_run_all_checks.log"
[ "$rc4" = "0" ] || FAIL=1

echo
echo "########## 结论 ##########"
echo "ASCII 链 rc: spec=$rc1 foreman-plane=$rc2 | 中文路径 rc=$rc3 | 自检 rc=$rc4"
if [ "$FAIL" = "0" ]; then echo "全部通过"; else echo "有失败项，见上"; fi
exit "$FAIL"
