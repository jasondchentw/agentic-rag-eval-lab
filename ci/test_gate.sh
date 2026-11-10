#!/usr/bin/env bash
# CI 檢查：品質閘門 gate.py 本身的行為（測你的測試）
# 用 p4/fixtures 的小型結果檔，確認三種 exit code 都正確
set -u
fail=0
check() {   # check <預期 exit code> <說明> <gate.py 的參數...>
  local want=$1 name=$2; shift 2
  python3 p4/gate.py "$@" > /dev/null 2>&1
  local got=$?
  if [ "$got" -eq "$want" ]; then echo "✓ $name (exit $got)"; else echo "✗ $name：預期 exit $want，實際 $got"; fail=1; fi
}
P="--provider v3-最小修正"
check 0 "全部通過 → 可以上版"                 p4/fixtures/all_pass.json    $P
check 2 "全部 ERROR → 測試無效"               p4/fixtures/all_errors.json  $P
check 2 "ERROR 20% 超過上限 5% → 測試無效"    p4/fixtures/some_errors.json $P
check 0 "ERROR 20%、上限放寬到 30% → 通過"    p4/fixtures/some_errors.json $P --max-error-rate 0.3
check 1 "門檻設成 101% → 品質不合格"          p4/fixtures/all_pass.json    $P --min-pass 1.01
check 1 "不存在的版本 → 錯誤"                 p4/fixtures/all_pass.json    --provider no-such-variant
exit $fail
