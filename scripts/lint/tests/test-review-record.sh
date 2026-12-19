#!/usr/bin/env bash
# scripts/design/review_record.py（COMMON-011）の自己テスト。
# 点検の記録がない・古い・止める種別が残る・質問が issue になっていない、を PR では止め、手元とドラフトでは警告にする。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/design/review_record.py"; SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }

w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/review"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 大人人数と子供人数の合計が1人以上であること\n' > "$w/docs/design/S-22-001_予約登録.md"
rec="$w/docs/review/設計書の点検.tsv"; tech="$w/docs/review/技術の点検.tsv"
printf '種別\t根拠の行ID\t指摘\t扱い\n' > "$tech"
# 整合と技術の両方に今の指紋を付ける
st() { TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null; TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 >/dev/null; }
# check <期待 ok|ng> <名前> [環境変数...]
check() {
  local want="$1" name="$2"; shift 2
  out=$(env TAZUNA_ROOT="$w" "$@" python3 "$PY" check 2>&1); rc=$?
  if { [ "$want" = ok ] && [ $rc -eq 0 ]; } || { [ "$want" = ng ] && [ $rc -ne 0 ]; }; then ok; else ng "$name（rc=$rc）: $out"; fi
}
PR="TAZUNA_IS_PR=1"

check ok "手元では記録がなくても止めない"
echo "$out" | grep -q 'WARN  \[COMMON-011\].*点検の記録がありません' && ok || ng "手元では警告を出す"
check ng "設計書を変えた PR で記録がなければ止める" $PR
check ok "ドラフトの PR では止めない" $PR TAZUNA_PR_DRAFT=1
printf '種別\t根拠の行ID\t指摘\t扱い\n食い違い\tS-22-001/D-03002/1\t人数の上限が画面と違う\t\n質問\tS-22-001/D-03002/1\t団体の上限は何人か\t\n' > "$rec"
st
head -1 "$rec" | grep -q '^# 点検した設計書の指紋: [0-9a-f]\{12\}$' && ok || ng "stamp は1行目に指紋を書く"
check ng "止める種別が残っていれば止める" $PR
echo "$out" | grep -q '受け入れる: 理由' && echo "$out" | grep -q '後で決める: #issue' && echo "$out" | grep -q '実装へ: 行ID' && echo "$out" | grep -q 'issue: #番号' && ok || ng "直し方（受け入れる・後で決める・実装へ・issue）を示す"
# 後で決める: issue と関門がそろわなければ閉じない
sed -i 's/画面と違う\t$/画面と違う\t後で決める: そのうち/; s/何人か\t$/何人か\tissue: #12/' "$rec"
check ng "後で決めるに issue と関門がなければ止める" $PR
sed -i 's/後で決める: そのうち/後で決める: #20（設計工程の出口）/' "$rec"
check ok "後で決めるに issue と関門があれば通す" $PR
sed -i 's/後で決める: #20（設計工程の出口）/実装へ: 上限の確かめ方は実装で/' "$rec"
check ng "実装へにテストの観点の行IDがなければ止める" $PR
sed -i 's/実装へ: 上限の確かめ方は実装で/実装へ: S-26-001\/D-15003\/2（上限の境界）/' "$rec"
check ok "実装へにテストの観点の行IDがあれば通す" $PR
sed -i 's/実装へ: S-26-001\/D-15003\/2（上限の境界）/受け入れる: 画面側を次の版で直す（案件リーダー 2026-12-04）/' "$rec"
check ok "受け入れるに理由があれば通す" $PR
sed -i 's/受け入れる: 画面側を次の版で直す（案件リーダー 2026-12-04）\t/\t/' "$rec"
sed -i 's/画面と違う\t$/画面と違う\t残す: 画面側を次の版で直す/; s/何人か\t$/何人か\tissue: #12/' "$rec"
check ok "残す理由と issue があれば通す" $PR
sed -i 's/1人以上/2人以上/' "$w/docs/design/S-22-001_予約登録.md"
check ng "点検の後に設計書を変えたら止める" $PR
echo "$out" | grep -q '点検の後に設計書が変わっています' && ok || ng "設計書が変わったことを伝える"
st
# begin と stamp: 点検を始めたあとに設計書が変わったら、記録を付けない
TAZUNA_ROOT="$w" python3 "$PY" begin >/dev/null
head -1 "$rec" | grep -q '^# 点検を始めた設計書の指紋: ' && ok || ng "begin は点検を始めたときの指紋を控える"
sed -i 's/2人以上/3人以上/' "$w/docs/design/S-22-001_予約登録.md"
out=$(TAZUNA_ROOT="$w" python3 "$PY" stamp 2>&1); rc=$?
[ $rc -ne 0 ] && grep -q '点検を始めたときと今とで、設計書が違います' <<<"$out" && ok || ng "begin のあとに設計書が変わったら stamp しない（rc=$rc）: $out"
TAZUNA_ROOT="$w" python3 "$PY" begin >/dev/null
out=$(TAZUNA_ROOT="$w" python3 "$PY" stamp 2>&1); rc=$?
[ $rc -eq 0 ] && ! grep -q '点検を始めた設計書の指紋' "$rec" && ok || ng "begin と同じ設計書なら stamp し、控えの行を消す（rc=$rc）: $out"
sed -i 's/3人以上/2人以上/' "$w/docs/design/S-22-001_予約登録.md"
st
check ok "点検し直して stamp すれば通す" $PR
[ "$(grep -c '^# 点検した設計書の指紋' "$rec")" = 1 ] && ok || ng "stamp を繰り返しても指紋の行は1つ"
# 業務承認が要の見出しに「（案）」が残っていたら止める
printf -- '- [2] （案）大人人数は9人まで\n' >> "$w/docs/design/S-22-001_予約登録.md"
st
check ng "業務承認が要の見出しに（案）が残っていれば止める" $PR
echo "$out" | grep -q 'S-22-001/D-03002/2（相関チェック）（案）大人人数は9人まで' && ok || ng "（案）の行を示す: $out"
check ok "ドラフトでは（案）が残っていても止めない" $PR TAZUNA_PR_DRAFT=1
check ok "「設計の段階: 土台」の PR では（案）を止めない" $PR "TAZUNA_PR_BODY=対象要件: なし
設計の段階: 土台"
echo "$out" | grep -q "土台の PR なので" && ok || ng "土台の PR では（案）を警告として伝える"
check ng "PR テンプレートの説明（コメント）だけでは土台にしない" $PR "TAZUNA_PR_BODY=$(cat "$ROOT/.github/pull_request_template.md")"
grep -q '設計の段階: 土台' "$ROOT/.github/pull_request_template.md" && ok || ng "PR テンプレートに「設計の段階: 土台」の書き方がある"
sed -i 's/^- \[2\] （案）/- [2] /' "$w/docs/design/S-22-001_予約登録.md"
check ok "（案）の印を外しただけなら点検し直しにならない（指紋に（案）を含めない）" $PR
st
check ok "（案）を外せば通す" $PR
sed -i 's/^- \[2\] 大人人数は9人まで/- [2] 大人人数は9人まで（年1回の見直し）（案）/' "$w/docs/design/S-22-001_予約登録.md"
check ng "文の途中に置いた（案）も止める" $PR
sed -i 's/（年1回の見直し）（案）//' "$w/docs/design/S-22-001_予約登録.md"; st
# v0.36.0 より前の記録（（案）の印を含めて取った指紋）も、設計書が同じなら古いとみなさない
printf -- '- [3] 見直しの手順（案の段階で決めた）（案）\n' >> "$w/docs/design/S-22-001_予約登録.md"; st
legacy=$(cd "$w" && python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts/design'); import review_record as r; print(r.fingerprint('docs/design', legacy=True))")
for f in "$rec" "$tech"; do sed -i "1s/^\(# [^0-9a-f]*\)[0-9a-f]\{12\}/\1$legacy/" "$f"; done
grep -q "$legacy" "$rec" && ok || ng "古い形の指紋に書き換えられた"
check ng "（案）が残っているので止まるが、記録が古いとは言わない" $PR
echo "$out" | grep -q '点検の後に設計書が変わっています' && ng "古い形の指紋を古いとみなした: $out" || ok
sed -i '/見直しの手順（案の段階で決めた）/d' "$w/docs/design/S-22-001_予約登録.md"; st
# 「（実装）」の行は止めずに抜き取りの対象として数える。業務の混入は止める種別
sed -i 's/^- \[2\] 大人人数は9人まで/- [2] （実装）大人人数は9人まで/' "$w/docs/design/S-22-001_予約登録.md"; st
check ok "（実装）の行は（案）として止めない" $PR
n=$(cd "$ROOT/scripts/design" && python3 -c "import review_record; print(review_record.implemented_lines('$w/docs/design'))")
[ "$n" = "[('S-22-001/D-03002/2', '相関チェック', '大人人数は9人まで')]" ] && ok || ng "（実装）の行を数える: $n"
cp "$rec" "$w/rec.bak"
printf '業務の混入\tS-22-001/D-03002/2\t上限の人数を変えると受け付ける団体が変わる\t\n' >> "$rec"; st
check ng "業務の混入が残っていれば止める" $PR
cp "$w/rec.bak" "$rec"; sed -i 's/^- \[2\] （実装）/- [2] /' "$w/docs/design/S-22-001_予約登録.md"; st
check ok "業務の混入を片付ければ通す" $PR
# 技術の点検（base-tech-review）: 記録がない・止める種別（欠陥・容量の不足・未記載）が残るなら止める
rm "$tech"
check ng "技術の点検の記録がなければ止める" $PR
echo "$out" | grep -q '技術の点検の記録がありません' && echo "$out" | grep -q 'stamp --kind 技術' && ok || ng "技術の点検の頼み方を示す: $out"
printf '種別\t根拠の行ID\t指摘\t扱い\n欠陥\tS-22-001/D-03002/1\t人数の検査が画面だけで、サーバーにない\t\nリスク\tS-22-001/D-03002/1\t上限の桁が小さい\t\n' > "$tech"
TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 >/dev/null
head -1 "$tech" | grep -q '^# 点検した設計書の指紋: [0-9a-f]\{12\}$' && ok || ng "stamp --kind 技術 は技術の記録に指紋を書く"
check ng "技術の点検の欠陥が残っていれば止める" $PR
echo "$out" | grep -q '技術の点検.tsv' && echo "$out" | grep -q '（欠陥）' && ok || ng "技術の点検の欠陥を示す: $out"
echo "$out" | grep -q '（リスク）' && ng "リスクは止めない" || ok
sed -i 's/サーバーにない\t$/サーバーにない\t残す: 共通部品で検査する（S-17 に足す）/' "$tech"
check ok "技術の点検の欠陥に残す理由があれば通す" $PR
sed -i 's/2人以上/3人以上/' "$w/docs/design/S-22-001_予約登録.md"
TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null
check ng "整合だけ点検し直して技術が古ければ止める" $PR
echo "$out" | grep -q '技術の点検の後に設計書が変わっています' && ok || ng "技術の記録が古いことを伝える: $out"
rm -rf "$w"

# 差分の点検: 日本語のファイル名の設計書を変えた PR を見落とさない。scope が変えた行と参照を出し、stamp --diff が範囲を残す
w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/review" "$w/docs/tasks"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 大人人数と子供人数の合計が1人以上であること\n' > "$w/docs/design/S-22-001_予約登録.md"
printf -- '- [ ] 合計が1人以上（S-22-001/D-03002/1・相関チェック）\n' > "$w/docs/tasks/S-22-001_予約登録.md"
printf '種別\t根拠の行ID\t指摘\t扱い\n' > "$w/docs/review/設計書の点検.tsv"; cp "$w/docs/review/設計書の点検.tsv" "$w/docs/review/技術の点検.tsv"
TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null; TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 >/dev/null
git -C "$w" init -q -b main && git -C "$w" add -A && git -C "$w" -c user.email=t@t -c user.name=t commit -qm base
git -C "$w" checkout -q -b change
printf -- '- [2] 合計は9人以下であること\n' >> "$w/docs/design/S-22-001_予約登録.md"
sed -i 's/1人以上であること/1人以上であること（[2]の上限も見る）/' "$w/docs/design/S-22-001_予約登録.md"
git -C "$w" -c user.email=t@t -c user.name=t commit -qam change
out=$(cd "$w" && TAZUNA_ROOT="$w" TAZUNA_IS_PR=1 DESIGN_BASE_REF=main python3 "$PY" check 2>&1); rc=$?
[ $rc -ne 0 ] && echo "$out" | grep -q '差分の点検' && ok || ng "日本語のファイル名の設計書を変えた PR は止め、差分の点検を案内する（rc=$rc）: $out"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" scope --base main 2>&1)
echo "$out" | grep -q '## S-22-001/D-03002/1（変えた）' && echo "$out" | grep -q '## S-22-001/D-03002/2（足した）' && ok || ng "scope は足した・変えた行を出す: $out"
echo "$out" | grep -q 'docs/tasks/S-22-001_予約登録.md:1' && ok || ng "scope は転記先の参照を出す: $out"
echo "$out" | sed -n '/D-03002\/2（足した）/,$p' | grep -q 'docs/design/S-22-001_予約登録.md:5' && ok || ng "scope は同じ書類の中の [n] の参照を出す: $out"
(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --diff main >/dev/null && TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 --diff main >/dev/null)
sed -n 2p "$w/docs/review/設計書の点検.tsv" | grep -q '^# 差分の点検: main..HEAD（変えた行 2: S-22-001/D-03002/1・S-22-001/D-03002/2）' && ok || ng "stamp --diff は範囲を残す: $(head -3 "$w/docs/review/設計書の点検.tsv")"
out=$(cd "$w" && TAZUNA_ROOT="$w" TAZUNA_IS_PR=1 DESIGN_BASE_REF=main python3 "$PY" check 2>&1) && ok || ng "差分の点検で記録を付ければ通す: $out"
TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null
grep -c '^# 差分の点検' "$w/docs/review/設計書の点検.tsv" | grep -q '^0$' && ok || ng "通常の stamp は古い範囲の行を消す"
rm -rf "$w"

echo "review-record: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
