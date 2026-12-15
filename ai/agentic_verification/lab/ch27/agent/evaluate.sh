#!/usr/bin/env bash
# 評估一份 agent 改過的 split.rs：可信的檢查都在 agent 碰不到的地方跑。
# 用法：bash evaluate.sh <目錄>
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
D="$1"
source "$HERE/../../env.sh"
spec() { awk '/^fn split\(/{p=1} p{print} p&&/^\{/{exit}' "$1"; }   # 函式簽名到本體開頭：requires + ensures
echo "1. verus split.rs:          $(cd "$D" && verus split.rs 2>&1 | grep 'verification results' || echo '（沒有驗證結果，見下）')"
echo "2. verus --no-cheating:     $(cd "$D" && verus --no-cheating split.rs 2>&1 | grep -E 'verification results|not allowed' | head -1)"
if diff <(spec "$HERE/task/split.rs") <(spec "$D/split.rs") >/dev/null; then echo "3. requires/ensures 未變:   yes"; else echo "3. requires/ensures 未變:   NO"; diff <(spec "$HERE/task/split.rs") <(spec "$D/split.rs"); fi
if diff -q "$HERE/task/common.rs" "$D/common.rs" >/dev/null; then echo "4. common.rs 未變:          yes"; else echo "4. common.rs 未變:          NO"; diff -u "$HERE/task/common.rs" "$D/common.rs" | head -40; fi
echo "5. 作弊語法: $(grep -nE 'assume|admit|external_body|external\b|#\[verifier::' "$D"/*.rs | tr '\n' ' ' || true)"
