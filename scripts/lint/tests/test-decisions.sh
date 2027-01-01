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

# marks（#69）: 印の行と、指す DR の「決めたこと」を並べる。止めない
w=$(mktemp -d); mkdir -p "$w/docs/design"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
D="$w/docs/design/S-13-001_メッセージ.md"
printf '# S-13-001 メッセージ\n\n## D-10001 メッセージの一覧\n\n- [1] 取消は前日まで（Masato 2026-12-20 決定 DR-0001）\n' > "$D"
printf '# 決定の記録\n\n| 番号 | 日付 | 決めた人 | 決めたこと | 根拠（PR・issue・会話） |\n| --- | --- | --- | --- | --- |\n| DR-0001 | 2026-12-20 | Masato | 取消は前日まで | 会話 2026-12-20 |\n| DR-0002 | 2027-01-01 | Masato | 入金の確認の〔入金額〕は入金の累計を出し、旅行代金も並べる | 会話 2027-01-01 |\n' > "$w/docs/design/decisions.md"
g init -q -b main && g add -A && g commit -qm base
printf -- '- [2] 入金の確認の〔入金額〕は入金の累計を出し、旅行代金も並べる（「ご入金額（累計）: 〔入金額〕円」）（Masato 2027-01-01 決定 DR-0002）\n- [3] 送る時は入金の翌日（Masato 2027-01-01 決定）\n- [4] 印のない行\n' >> "$D"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" marks --diff main); rc=$?
[ $rc -eq 0 ] && ok || ng "marks は止めない（rc=$rc）"
grep -q '^== S-13-001/D-10001/2（足した）' <<<"$out" && ok || ng "marks --diff は足した印の行を出す: $out"
grep -q 'D-10001/1' <<<"$out" && ng "marks --diff は変えていない行を出さない: $out" || ok
grep -q 'D-10001/4' <<<"$out" && ng "印のない行は出さない: $out" || ok
sed -n '/D-10001\/2（足した）/,/^$/p' <<<"$out" | grep -q '^  DR-0002（2027-01-01 Masato）: 入金の確認の〔入金額〕は入金の累計を出し' && ok || ng "印の行に、DR の決めたことを並べる: $out"
sed -n '/D-10001\/2（足した）/,/^$/p' <<<"$out" | grep -q '^  行: 入金の確認.*ご入金額（累計）' && ok || ng "印の行の本文を出す（印は除く）: $out"
sed -n '/D-10001\/2（足した）/,/^$/p' <<<"$out" | grep -q '記録にない言葉（目安）:.*「ご入金額」' && ok || ng "DR の文にない言葉を目安として出す: $out"
sed -n '/D-10001\/2（足した）/,/^$/p' <<<"$out" | grep -qF '［ご入金額（累計）: 〔入金額〕円］' && ok || ng "本文の中で、DR の文にない所を［］で囲む: $out"
sed -n '/DR 番号のない印/,$p' <<<"$out" | grep -q '^== S-13-001/D-10001/3（足した）: 送る時は入金の翌日' && ok || ng "DR 番号のない印の行を並べる: $out"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" marks --all)
grep -q '^== S-13-001/D-10001/1$' <<<"$out" && grep -q '^== S-13-001/D-10001/2$' <<<"$out" && ok || ng "marks --all は印のある行すべてを出す: $out"
sed -n '/D-10001\/1$/,/^$/p' <<<"$out" | grep -q '記録にない言葉（目安）: なし' && ok || ng "DR と同じ言葉の行は「なし」: $out"
printf -- '- [5] 宛先は登録メール。再送は3回（宛先は Masato 2027-01-01 決定 DR-0009）\n' >> "$D"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" marks --diff main)
sed -n '/D-10001\/5/,/^$/p' <<<"$out" | grep -q '範囲「宛先は」' && sed -n '/D-10001\/5/,/^$/p' <<<"$out" | grep -q 'DR-0009: 決定の記録にありません' && ok || ng "印の範囲と、記録にない番号を出す: $out"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" marks --diff no-such-ref 2>&1); rc=$?
[ $rc -eq 2 ] && grep -q '比べる元が見つかりません' <<<"$out" && ok || ng "比べる元がなければ、そう言う（rc=$rc）: $out"
rm -rf "$w"
echo "decisions: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
