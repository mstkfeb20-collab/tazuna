#!/usr/bin/env bash
# scripts/design/decisions.py（案を出す前に上流と前の決定を引く）の自己テスト
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
pass=0; fail=0; ok(){ pass=$((pass+1)); }; ng(){ fail=$((fail+1)); echo "NG: $1"; }
w=$(mktemp -d); mkdir -p "$w/docs/upstream" "$w/docs/design" "$w/docs/domain"
printf '# 要件\n\n## 2. 範囲\n\n| 含めないもの | 理由 |\n| --- | --- |\n| 社内の画面 | 結果は本システムに戻さない |\n\n## 5. 業務のルール\n\n- 取消は前日まで。\n\n## 8. 決定の記録\n\n| 日付 | 決定 |\n| --- | --- |\n| 2026-11-28 | 予約担当が返金し、本システムに戻さない |\n' > "$w/docs/upstream/01.md"
printf '# S-25-001 R-02\n\n## D-13005 出力の権限\n\n- [1] 予約担当が確かめる（山田 2026-12-20 決定）\n- [2] ただの行\n' > "$w/docs/design/S-25-001_R-02.md"
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" 本システム 戻さ)
grep -q '^\[上流の決定\]' <<<"$out" && ok || ng "決定の記録の行を引く: $out"
grep -q '^\[上流の範囲外\]' <<<"$out" && ok || ng "含めないものの行を引く: $out"
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" 予約担当)
grep -q 'S-25-001/D-13005/1' <<<"$out" && ok || ng "設計書の人の決定の行を引く: $out"
grep -q 'D-13005/2' <<<"$out" && ng "決定の印のない設計書の行は引かない: $out" || ok
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" 取消)
grep -q '^\[上流\].*業務のルール' <<<"$out" && ok || ng "業務のルールの行を引く: $out"
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" 存在しない言葉)
grep -q '当たりなし' <<<"$out" && ok || ng "当たりがないと言う: $out"
rm -rf "$w"
echo "decisions: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
