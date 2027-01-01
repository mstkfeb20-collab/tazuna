#!/usr/bin/env bash
# scripts/design/review_record.py（COMMON-011）の自己テスト。
# 点検の記録がない・古い・止める種別が残る・質問が issue になっていない、を PR では止め、手元とドラフトでは警告にする。
set -u
unset TAZUNA_BRANCH GITHUB_HEAD_REF CI_MERGE_REQUEST_SOURCE_BRANCH_NAME CI_COMMIT_BRANCH DESIGN_BASE_REF TAZUNA_IS_PR TAZUNA_PR_DRAFT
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

# 直した: コミット（#55）。根拠の行がそのコミットで変わったかを確かめる。人が確かめた差分は stamp --confirmed-by で残す
w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/review"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|"
D="$w/docs/design/S-22-001_予約登録.md"; rec="$w/docs/review/設計書の点検.tsv"; tech="$w/docs/review/技術の点検.tsv"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 大人人数と子供人数の合計が1人以上であること\n\n## D-03003 単項目チェック\n\n- [1] 大人人数は数字であること\n\n## D-03004 上限チェック\n\n- [1] 上限を超えたら受け付けない\n' > "$D"
printf '種別\t根拠の行ID\t指摘\t扱い\n' > "$tech"
printf '種別\t根拠の行ID\t指摘\t扱い\n食い違い\tS-22-001/D-03002/1\t人数の下限が画面と違う\t\n未定義\tS-22-001/D-03004/1\t上限の人数がない\t\n' > "$rec"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
st >/dev/null 2>&1
g init -q -b main && g add -A && g commit -qm base && g checkout -q -b fix
c() { out=$(cd "$w" && env TAZUNA_ROOT="$w" TAZUNA_IS_PR=1 DESIGN_BASE_REF=main "$@" python3 "$PY" check 2>&1); rc=$?; }
want() { if { [ "$1" = ok ] && [ $rc -eq 0 ]; } || { [ "$1" = ng ] && [ $rc -ne 0 ]; }; then ok; else ng "$2（rc=$rc）: $out"; fi; }
sed -i 's/大人人数は数字/大人人数は半角数字/' "$D"; g commit -qam other; other=$(g rev-parse --short HEAD)
sed -i 's/1人以上であること/2人以上であること/' "$D"; g commit -qam fix1; fix1=$(g rev-parse --short HEAD)
printf -- '- [2] 合計は9人以下であること\n' >> "$D"; g commit -qam fix2; fix2=$(g rev-parse --short HEAD)
# 差分の点検: 点検役が直ったと確かめた行に「直した」を書き、stamp --diff で記録を付ける（前の記録の古さも消える）
c; want ng "直した後、記録を付け直すまでは古い記録として止める"
sed -i "s/画面と違う\t$/画面と違う\t直した: $fix1/; s/人数がない\t$/人数がない\t直した: $fix2/" "$rec"
(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --diff main >/dev/null 2>&1 && TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 --diff main >/dev/null 2>&1)
c; want ok "直した行のコミットで根拠の行が変わっていれば閉じる（同じ見出しに足した行も）"
sed -i "s/直した: $fix1/直した: $other/" "$rec"
c; want ng "直したコミットで根拠の行が変わっていなければ止める"
echo "$out" | grep -q "確かめられません: 根拠の行（S-22-001/D-03002/1）は .* で変わっていません" && ok || ng "変わっていないことを伝える: $out"
sed -i "s/直した: $other/直した: 0123abc/" "$rec"
c; want ng "見つからないコミットの直したは止める"
sed -i "s/直した: 0123abc/直した: $fix1（確かめ: Masato）/" "$rec"
c; want ng "確かめた人に日付がなければ止める"
sed -i "s/直した: $fix1（確かめ: Masato）/直した: $fix1（確かめ: Masato 2026-12-28）/" "$rec"
c; want ok "確かめた人と日付があれば通す"
printf '質問\tS-22-001/D-03002/1\t団体の上限は何人か\t直した: %s\n' "$fix1" >> "$rec"
c; want ng "質問は直したでは閉じない（issue で追う）"
sed -i '$d' "$rec"
g add -A; g commit -qm 'record'
# 人が確かめた差分: 点検役の代わりに人が差分を読んだ。範囲・人・日付を決まった形で残し、その後の変更はまた止める
sed -i 's/9人以下/8人以下/' "$D"; g commit -qam fix3; fix3=$(g rev-parse --short HEAD)
c; want ng "記録の後に設計書を直せば止める"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --range "$fix1..HEAD" 2>&1); rc=$?
[ $rc -ne 0 ] && ok || ng "--range は --confirmed-by と一緒でなければ使えない（rc=$rc）: $out"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --confirmed-by Masato --range "$fix3..HEAD" 2>&1); rc=$?
[ $rc -ne 0 ] && echo "$out" | grep -q '前の点検の記録（指紋 .*）と違います' && ok || ng "前の点検から範囲の始めまでに確かめていない変更があれば付けない（rc=$rc）: $out"
sed -i 's/8人以下/7人以下/' "$D"
out=$(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --confirmed-by Masato 2>&1); rc=$?
[ $rc -ne 0 ] && echo "$out" | grep -q 'の後に設計書が変わっています' && ok || ng "範囲の後の変更（コミット前も）があれば付けない（rc=$rc）: $out"
sed -i 's/7人以下/8人以下/' "$D"
for k in 整合 技術; do (cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp --kind $k --confirmed-by Masato >/dev/null) || ng "stamp --confirmed-by（$k）"; done
grep -q "^# 人が確かめた差分: [0-9a-f]\{7\}\.\.$fix3（確かめ: Masato [0-9-]\{10\}。変えた行 1: S-22-001/D-03004/2）$" "$rec" && ok || ng "人が確かめた差分の行を残す: $(head -3 "$rec")"
c; want ok "人が確かめた差分で記録を付ければ通す"
g commit -qam 'confirmed'
sed -i 's/^# 人が確かめた差分: \([0-9a-f]*\)\.\./# 人が確かめた差分: \1 から /' "$rec"
c; want ng "人が確かめた差分の行を手で崩せば止める"
g checkout -q -- "$rec"
sed -i 's/8人以下/6人以下/' "$D"
c; want ng "人が確かめた差分の後に設計書が変われば、また止める"
echo "$out" | grep -q '点検の後に設計書が変わっています' && ok || ng "古いことを伝える: $out"
g checkout -q -- "$D"
(cd "$w" && TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null 2>&1)
grep -q '^# 人が確かめた差分' "$rec" && ng "通常の stamp は人が確かめた差分の行を消す" || ok
g checkout -q -- "$rec"
# 以前の書き方（自由なコメントの「人の確かめ」・直したのに「受け入れる」）も通す。PR で足したときは新しい書き方を勧める
sed -i '3a # 人の確かめ: e7f0ee6〜88f9760 の差分は、点検し直しの代わりに Masato が確かめた（2026-12-28）' "$rec"
sed -i "s/直した: $fix1（確かめ: Masato 2026-12-28）/受け入れる: $fix1 で直し、Masato が差分を確かめた（Masato 2026-12-28）/" "$rec"
c; want ok "以前の書き方の記録も通す"
echo "$out" | grep -q '受け入れる」と書いています' && echo "$out" | grep -q 'stamp --confirmed-by 名前' && ok || ng "以前の書き方に新しい書き方を勧める: $out"
g commit -qam old; g branch -f main HEAD
c; want ok "向き先にある以前の書き方の記録も通す"
echo "$out" | grep -q 'WARN' && ng "向き先にある以前の書き方は警告しない: $out" || ok
c TAZUNA_PR_DRAFT=1 DESIGN_BASE_REF=; [ $rc -eq 0 ] && ok || ng "手元（比べる元なし）でも以前の書き方を通す: $out"
rm -rf "$w"

# PR ごとの記録（#51）: 記録は docs/review/<種類>/<ブランチ名>.tsv。指紋は変えた行と影響の範囲（参照する・される行）から取る
w=$(mktemp -d); mkdir -p "$w/docs/design"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|" "S-22-002|予約変更|" "S-22-003|予約照会|"
A="$w/docs/design/S-22-001_予約登録.md"; B="$w/docs/design/S-22-002_予約変更.md"; C="$w/docs/design/S-22-003_予約照会.md"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 合計は1人以上であること（上限は [2]）\n- [2] 合計は9人以下であること\n' > "$A"
printf '# S-22-002 処理設計書：予約変更\n\n## D-03002 相関チェック\n\n- [1] 人数の下限は登録と同じ（S-22-001/D-03002/1）\n' > "$B"
printf '# S-22-003 処理設計書：予約照会\n\n## D-03002 相関チェック\n\n- [1] 予約番号は必須\n' > "$C"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
R() { (cd "$w" && env TAZUNA_ROOT="$w" "$@"); }
g init -q -b main && g add -A && g commit -qm base
# 記録を付ける: begin が作ったファイルに表を書き、stamp する（整合と技術）
review() {
  for k in 整合 技術; do
    p=$(R python3 "$PY" path --kind $k)
    R python3 "$PY" begin --kind $k >/dev/null || ng "begin（$k）"
    printf '種別\t根拠の行ID\t指摘\t扱い\n' >> "$w/$p"
    R python3 "$PY" stamp --kind $k "$@" >/dev/null 2>&1 || ng "stamp（$k）"
  done
}
c() { out=$(cd "$w" && env TAZUNA_ROOT="$w" TAZUNA_IS_PR=1 DESIGN_BASE_REF=main "$@" python3 "$PY" check 2>&1); rc=$?; }
want() { if { [ "$1" = ok ] && [ $rc -eq 0 ]; } || { [ "$1" = ng ] && [ $rc -ne 0 ]; }; then ok; else ng "$2（rc=$rc）: $out"; fi; }
names=$(cd "$ROOT/scripts/design" && python3 -c "
import review_record as r
print(r.record_name('feature/a b:c'), r.record_name('過去'), r.record_name('.x'), len(r.record_name('a/' * 200)))")
[ "$names" = "feature_a_b_c 過去_ x 69" ] && ok || ng "ブランチ名をファイル名にする（/・空白・: は _、過去 は 過去_、頭の . は取る、長い名前は縮める）: $names"
g checkout -q -b feature/a
sed -i 's/1人以上/2人以上/' "$A"; g commit -qam a1
c; want ng "PR の記録がなければ止める"
echo "$out" | grep -q 'docs/review/設計書の点検/feature_a.tsv' && ok || ng "作る記録のファイルを示す: $out"
review --diff main
rec="$w/docs/review/設計書の点検/feature_a.tsv"
head -1 "$rec" | grep -q '^# 点検した範囲の指紋: [0-9a-f]\{12\}（比べる元 main。変えた行 1・範囲 3 行）$' && ok || ng "範囲の指紋を付ける（変えた行・参照する行・参照される行）: $(head -2 "$rec")"
[ ! -e "$w/docs/review/設計書の点検.tsv" ] && ok || ng "前の形のファイルは作らない"
g add -A; g commit -qm review
c; want ok "範囲の指紋が今と同じなら通す"
# ほかのブランチ（feature/b）が関係ない設計書を変え、その記録と一緒に main に入れる
g checkout -q main; g checkout -q -b feature/b
sed -i 's/必須/必須で、10桁/' "$C"; g commit -qam b1
review; g add -A; g commit -qm review-b
g checkout -q main; g merge -q --no-ff feature/b -m 'merge b'
g checkout -q feature/a
g merge -q --no-edit main >/dev/null 2>&1 && ok || ng "2つのブランチの記録はぶつからない（ファイルが分かれる）"
ls "$w/docs/review/設計書の点検/" | tr '\n' ' ' | grep -q 'feature_a.tsv feature_b.tsv' && ok || ng "記録が2つのファイルに分かれる: $(ls "$w/docs/review/設計書の点検/")"
c; want ok "関係ない設計書の変更を取り込んでも古くならない"
c DESIGN_BASE_REF=; want ok "手元（比べる元なし）では、記録に残した比べる元で比べる"
# 影響の範囲の行（変えた行を参照する行）を、ほかの PR が変えて main に入れた
g checkout -q main; sed -i 's/登録と同じ/登録と同じ。団体は別/' "$B"; g commit -qam c1
g checkout -q feature/a; g merge -q --no-edit main
c; want ng "影響の範囲の行をほかの人が変えたら古くなる"
echo "$out" | grep -q '影響の範囲' && ok || ng "影響の範囲が変わったことを伝える: $out"
# 点検し直して付け直せば通す。さらに、変えた行を指す行をほかの人が足しても古くなる
review; g add -A; g commit -qm re-review
c; want ok "点検し直せば通す"
g checkout -q main; printf -- '- [2] 照会の人数も登録と同じ（S-22-001/D-03002/1）\n' >> "$C"; g commit -qam c2
g checkout -q feature/a; g merge -q --no-edit main
c; want ng "変えた行を指す行をほかの人が足したら古くなる"
review; g add -A; g commit -qm re-review2
# （案）の印だけを付け外ししても古くならない
sed -i 's/2人以上/（案）2人以上/' "$A"; c "TAZUNA_PR_BODY=設計の段階: 土台"; want ok "範囲の行の（案）の印だけなら古くならない"; g checkout -q -- "$A"
# 人が確かめた差分（範囲の指紋のとき）: 前の点検のコミットを範囲の指紋で探す
sed -i 's/2人以上/3人以上/' "$A"; g commit -qam a2
c; want ng "記録の後に自分の変えた行を直せば古くなる"
for k in 整合 技術; do R python3 "$PY" stamp --kind $k --confirmed-by Masato >/dev/null 2>&1 || ng "stamp --confirmed-by（範囲の指紋・$k）"; done
grep -q '^# 人が確かめた差分: [0-9a-f]\{7\}\.\.[0-9a-f]\{7\}（確かめ: Masato ' "$rec" && ok || ng "範囲の指紋でも人が確かめた差分を残す: $(head -3 "$rec")"
c; want ok "人が確かめた差分で範囲の指紋を付け直せば通す"
g add -A; g commit -qm confirmed
# ほかの記録に閉じていない行があっても、この PR は止めない（警告で数える）
printf '食い違い\tS-22-003/D-03002/1\t桁が画面と違う\t\n' >> "$w/docs/review/設計書の点検/feature_b.tsv"; g commit -qam 'b open'
g checkout -q main; g merge -q --no-edit feature/a >/dev/null 2>&1; g checkout -q feature/a
g checkout -q -b feature/d; sed -i 's/9人以下/8人以下/' "$A"; g commit -qam d1; review; g add -A; g commit -qm review-d
c; want ok "ほかの記録の閉じていない行では止めない"
echo "$out" | grep -q 'WARN.*ほかの設計書の点検の記録に、閉じていない止める指摘・質問が 1 件' && ok || ng "ほかの記録の閉じていない行を数える: $out"
sed -i 's/画面と違う\t$/画面と違う\t受け入れる: 次の版で直す（Masato 2026-12-30）/' "$w/docs/review/設計書の点検/feature_b.tsv"
printf '質問\tS-22-003/D-03002/1\t桁は何桁か\t\n' >> "$w/docs/review/設計書の点検/feature_b.tsv"
c; want ng "この PR で変えたほかの記録の閉じていない行は止める"
g checkout -q -- docs/review
# 全体の点検: 設計書全体の指紋。この PR で足した全体の記録は、設計書のどこを変えても古くなる
g checkout -q main; g merge -q --no-edit feature/d >/dev/null 2>&1; g checkout -q -b review/full
sed -i 's/必須で、10桁/必須で、12桁/' "$C"; g commit -qam fix-by-full
for k in 整合 技術; do
  R python3 "$PY" begin --full --kind $k >/dev/null
  p=$(ls "$w"/docs/review/全体/*_$([ $k = 整合 ] && echo 設計書の点検 || echo 技術の点検).tsv)
  printf '種別\t根拠の行ID\t指摘\t扱い\n' >> "$p"; R python3 "$PY" stamp --full --kind $k >/dev/null 2>&1 || ng "stamp --full（$k）"
done
full=$(ls "$w"/docs/review/全体/*_設計書の点検.tsv)
basename "$full" | grep -q '^[0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\}_設計書の点検.tsv$' && head -1 "$full" | grep -q '^# 点検した設計書の指紋: ' && ok || ng "全体の記録は日付の名前で、設計書全体の指紋: $full $(head -1 "$full")"
g add -A; g commit -qm full
c; want ok "この PR で足した全体の点検が今の設計書に対するものなら、PR ごとの記録は要らない"
fr() { (cd "$ROOT/scripts/design" && python3 -c "
import review_record as r
st = r.read_record('$full')[0]
print(r.fresh('$w', '$w/docs/design', st))"); }
[ "$(fr)" = True ] && ok || ng "全体の記録は今の設計書に対するもの"
printf -- '- [3] 予約番号は英数字\n' >> "$C"; g commit -qam c3
[ "$(fr)" = False ] && ok || ng "全体の記録は、設計書のどこを変えても古くなる"
c; want ng "PR で足した全体の記録が古ければ止める"
rm -rf "$w"

# 質問を決定の記録の番号で閉じる（#69）。「決定: DR-xxxx」は、その番号が記録にあり、形が正しく、点検を始めた日より前でなければ通す
w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/review"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 大人人数と子供人数の合計が1人以上であること\n' > "$w/docs/design/S-22-001_予約登録.md"
rec="$w/docs/review/設計書の点検.tsv"; tech="$w/docs/review/技術の点検.tsv"
printf '種別\t根拠の行ID\t指摘\t扱い\n' > "$tech"
printf '| 番号 | 日付 | 決めた人 | 決めたこと | 根拠（PR・issue・会話） |\n| --- | --- | --- | --- | --- |\n| DR-0001 | 2026-12-20 | Masato | 取消は前日まで | 会話 2026-12-20 |\n| DR-0002 | 2027-01-01 | Masato | 団体の上限は20人 | 会話 2027-01-01 |\n| DR-0003 | 2027-01-01 | Masato | 団体の上限は20人 | |\n' > "$w/docs/design/decisions.md"
printf '種別\t根拠の行ID\t指摘\t扱い\n' > "$rec"
TAZUNA_ROOT="$w" python3 "$PY" begin >/dev/null
sed -n 2p "$rec" | grep -q "^# 点検を始めた日: $(date +%F)$" && ok || ng "begin は点検を始めた日を書く: $(cat "$rec")"
sed -i "s/^# 点検を始めた日: .*/# 点検を始めた日: 2027-01-01/" "$rec"
TAZUNA_ROOT="$w" python3 "$PY" begin >/dev/null
grep -q '^# 点検を始めた日: 2027-01-01$' "$rec" && [ "$(grep -c '^# 点検を始めた日' "$rec")" = 1 ] && ok || ng "begin をやり直しても、最初に始めた日のまま: $(cat "$rec")"
printf '質問\tS-22-001/D-03002/1\t団体の上限は何人か\t決定: DR-0002\n' >> "$rec"
TAZUNA_ROOT="$w" python3 "$PY" stamp >/dev/null 2>&1; TAZUNA_ROOT="$w" python3 "$PY" stamp --kind 技術 >/dev/null 2>&1
sed -n 2p "$rec" | grep -q '^# 点検を始めた日: 2027-01-01$' && ok || ng "stamp は点検を始めた日を残す: $(cat "$rec")"
check ok "質問を、記録にある決定の番号で閉じれば通す" $PR
sed -i 's/決定: DR-0002$/決定: DR-0009/' "$rec"
check ng "記録にない番号で閉じれば止める" $PR
echo "$out" | grep -q 'DR-0009 が決定の記録にありません' && echo "$out" | grep -q '決定: DR-xxxx' && ok || ng "記録にない番号と、書き方を伝える: $out"
sed -i 's/決定: DR-0009$/決定: DR-0001/' "$rec"
check ng "点検を始めた日より前の決定で閉じれば止める" $PR
echo "$out" | grep -q 'DR-0001 の日付 2026-12-20 が、点検を始めた日 2027-01-01 より前です' && ok || ng "日付が前であることを伝える: $out"
sed -i 's/決定: DR-0001$/決定: DR-0002・DR-0003/' "$rec"
check ng "いくつかの番号のうち1つでも形が違えば止める" $PR
echo "$out" | grep -q 'DR-0003 の行の形が違います' && ok || ng "形の違う記録の行を伝える: $out"
sed -i 's/| DR-0003 | 2027-01-01 | Masato | 団体の上限は20人 | |/| DR-0003 | 2027-01-01 | Masato | 団体の上限は20人 | 会話 2027-01-01 |/' "$w/docs/design/decisions.md"
check ok "いくつかの番号がどれも記録にあれば通す" $PR
sed -i 's/決定: DR-0002・DR-0003$/決定: 上限は20人/' "$rec"
check ng "番号のない「決定:」では閉じない" $PR
sed -i 's/決定: 上限は20人$/issue: #12/' "$rec"
check ok "以前の書き方（issue: #番号）も通す" $PR
sed -i '/^# 点検を始めた日/d' "$rec"; sed -i 's/issue: #12$/決定: DR-0001/' "$rec"
check ok "点検を始めた日が分からない記録では、番号があるかだけを見る" $PR
rm "$w/docs/design/decisions.md"
check ng "決定の記録がなければ止める" $PR
rm -rf "$w"

# 移し替え（migrate）: 前の形の1つのファイルを …/過去.tsv に移す。中身はそのまま。移した後も読み、止める扱いは変えない
w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/review"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|"
A="$w/docs/design/S-22-001_予約登録.md"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 合計は1人以上であること\n' > "$A"
printf '# 点検した設計書の指紋: 529cf0593b62\n# 人の確かめ: e7f0ee6〜88f9760 の差分は Masato が確かめた（2026-12-28）\n種別\t根拠の行ID\t指摘\t扱い\n実装へ\tS-22-001/D-03002/1\t境界の場面\t\n食い違い\tS-22-001/D-03002/1\t画面と違う\t受け入れる: 次の版（Masato 2026-12-05）\n' > "$w/docs/review/設計書の点検.tsv"
printf '# 点検した設計書の指紋: 529cf0593b62\n種別\t根拠の行ID\t指摘\t扱い\n' > "$w/docs/review/技術の点検.tsv"
g init -q -b main && g add -A && g commit -qm base
c; want ok "移す前（前の形）も設計書を変えていない PR は止めない"
out=$(R python3 "$PY" check 2>&1); echo "$out" | grep -q 'migrate で' && ok || ng "手元では前の形の記録に移し替えを勧める: $out"
before=$(cat "$w/docs/review/設計書の点検.tsv")
R python3 "$PY" migrate >/dev/null
[ -f "$w/docs/review/設計書の点検/過去.tsv" ] && [ -f "$w/docs/review/技術の点検/過去.tsv" ] && [ ! -e "$w/docs/review/設計書の点検.tsv" ] && ok || ng "migrate は …/過去.tsv に移す"
[ "$(cat "$w/docs/review/設計書の点検/過去.tsv")" = "$before" ] && ok || ng "migrate は中身を変えない"
g status --short | grep -q '^R' && ok || ng "git で追っているファイルは git mv で移す: $(g status --short)"
g commit -qm migrate
n=$(cd "$ROOT/scripts/design" && python3 -c "import review_record as r; print(sorted(r.impl_items('$w').items()))")
echo "$n" | grep -q "境界の場面" && ok || ng "移した記録の「実装へ」も転記に添える: $n"
g checkout -q -b feature/x; sed -i 's/1人以上/2人以上/' "$A"; g commit -qam x
c; want ng "移した後の設計の PR は、PR ごとの記録がなければ止める（過去の記録では足りない）"
review; g add -A; g commit -qm review
c; want ok "移した後の設計の PR は、PR ごとの記録で通す（過去の記録の以前の書き方は向き先にあるので止めない）"
rm -rf "$w"

echo "review-record: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
