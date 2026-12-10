#!/usr/bin/env bash
# scripts/design/transcribe.py の自己テスト。
# 転記・作り直し（冪等）・手書きの保持・テスト仕様のまとめ方・「要転記」と「手で直した」の見分けを確かめる。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/design/transcribe.py"; SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }

w=$(mktemp -d); mkdir -p "$w/docs/design"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|" "S-26-001|予約登録|S-22-001"
cat > "$w/docs/design/S-22-001_予約登録.md" <<'MD'
# S-22-001 処理設計書：予約登録

## D-03002 相関チェック

- [1] 大人人数と子供人数の合計が1人以上であること

## D-04009 例外的な業務判断

- [1] 10人以上の団体は窓口担当が個別に見積もる

## D-03001 単項目チェック

- [1] （廃止）画面設計書へ移した
MD
cat > "$w/docs/design/S-26-001_予約登録.md" <<'MD'
# S-26-001 テスト仕様書：予約登録

## D-15001 テスト観点・ケース

- [1] 同じ受付トークンで2回確定しても、予約は1件だけ登録される
- [2] 予約の状態は次のとおり移る
  ```mermaid
  stateDiagram-v2
    仮予約 --> 確定
  ```
MD
run() { TAZUNA_ROOT="$w" python3 "$PY" --design "$w/docs/design" --out "$w" "$@" >/dev/null 2>&1; }
status() { (cd "$ROOT/scripts/design" && python3 -c "import transcribe,sys; print(transcribe.status(sys.argv[1], sys.argv[2]).get(sys.argv[3]))" "$w/docs/design" "$w" "${1:-S-22-001}"); }
req="$w/docs/requirements/S-22-001_予約登録.md"

[ "$(status)" = "未転記" ] && ok || ng "転記前は未転記（$(status)）"
run --check && ok || ng "転記前はエラーにしない（①と②の間は正常）"
run
grep -q '^## REQ-22001 予約登録' "$req" && grep -q '合計が1人以上であること（S-22-001/D-03002/1・相関チェック）' "$req" && ok || ng "要件の完了条件に転記される"
grep -q '10人以上の団体' "$req" && ok || ng "AIへの条件は要件ファイルの条件に入る"
grep -q '画面設計書へ移した' "$req" && ng "廃止の行は転記しない" || ok
grep -q '^## テスト仕様：予約登録（S-26-001）' "$req" && grep -q '同じ受付トークン' "$req" && ok || ng "テスト仕様書はテスト仕様の節に入る"
grep -q 'REQ-26001' "$req" && ng "テスト仕様書から別の要件は作らない" || ok
[ ! -e "$w/docs/requirements/S-26-001_予約登録.md" ] && ok || ng "テスト仕様書だけの要件ファイルは作らない"
grep -q '予約の状態は次のとおり移る（S-26-001/D-15001/2' "$req" && grep -q '^    仮予約 --> 確定' "$req" && grep -q '^  ```mermaid' "$req" && ok || ng "行に付けた図は、字下げして行と一緒に転記される"
[ "$(status)" = "済" ] && ok || ng "転記した後は済（$(status)）"
cp "$req" "$w/before"; run; cmp -s "$req" "$w/before" && ok || ng "作り直しても変わらない（冪等）"
printf '\n手で書いたメモ\n' >> "$req"; run; grep -q '手で書いたメモ' "$req" && ok || ng "目印の外の手書きは残る"
sed -i 's/合計が1人以上であること/合計が2人以上であること/' "$req"
run --check && ng "転記した部分を手で直すとエラー" || ok
run; grep -q '合計が1人以上' "$req" && ok || ng "転記し直すと設計書の内容に戻る"
sed -i 's/合計が1人以上であること/合計が1人以上9人以下であること/' "$w/docs/design/S-22-001_予約登録.md"
run --check && ok || ng "設計書だけ先に直したときはエラーにしない"
[ "$(status)" = "要転記" ] && ok || ng "設計書だけ先に直すと要転記（$(status)）"
run; grep -q '1人以上9人以下' "$req" && [ "$(status)" = "済" ] && ok || ng "転記し直すと済に戻る"
sed -i 's/仮予約 --> 確定/仮予約 --> 取消/' "$w/docs/design/S-26-001_予約登録.md"
[ "$(status S-26-001)" = "要転記" ] && ok || ng "図だけ直しても要転記（$(status S-26-001)）"
run; grep -q '仮予約 --> 取消' "$req" && ok || ng "図の変更も転記される"
grep -q '^### 未決（S-26-001 テスト仕様書）' "$req" && grep -q '^- 未決: 境界値・同値クラス（S-26-001/D-15003）' "$req" && ok || ng "必須の見出しが空なら、未決として要件に運ぶ"
grep -q '未決: テスト観点・ケース（S-26-001/D-15001）' "$req" && ng "行がある見出しは未決にしない" || ok
printf '\n## D-15003 境界値・同値クラス\n\n該当なし（入力に範囲を持つ項目がない）\n' >> "$w/docs/design/S-26-001_予約登録.md"
[ "$(status S-26-001)" = "要転記" ] && ok || ng "未決を「該当なし」にすると要転記（$(status S-26-001)）"
run; grep -q '未決: 境界値・同値クラス（S-26-001/D-15003）' "$req" && ng "「該当なし（理由）」は決定なので未決にしない" || ok
# 「（案）」の行は決定として運ばず、未決（案）として載せる
printf -- '- [2] （案）大人人数は9人まで\n' > /tmp/_prop && sed -i '/^- \[1\] 大人人数と子供人数の合計/r /tmp/_prop' "$w/docs/design/S-22-001_予約登録.md"
[ "$(status)" = "要転記" ] && ok || ng "（案）の行を足すと要転記（$(status)）"
run
grep -q '大人人数は9人まで（S-22-001/D-03002/2' "$req" && ng "（案）の行は完了条件に入れない" || ok
grep -q '^### 未決（S-22-001 処理設計書・案のまま）' "$req" && grep -q '^- 未決（案）: 相関チェック（S-22-001/D-03002/2）: 大人人数は9人まで' "$req" && ok || ng "（案）の行は未決（案）として載せる"
sed -i 's/^- \[2\] （案）大人人数は9人まで/- [2] 大人人数は9人まで/' "$w/docs/design/S-22-001_予約登録.md"; run
grep -q '大人人数は9人まで（S-22-001/D-03002/2' "$req" && ! grep -q '未決（案）' "$req" && ok || ng "（案）を外すと決定として運ぶ"
# 「（実装）」の行は決定として運び、印は外す
sed -i 's/^- \[2\] 大人人数は9人まで/- [2] （実装）大人人数は9人まで/' "$w/docs/design/S-22-001_予約登録.md"; run
grep -q '^  - 大人人数は9人まで（S-22-001/D-03002/2' "$req" && ! grep -q '（実装）' "$req" && ok || ng "（実装）の行は印を外して決定として運ぶ"
# 決まっていない部分がある行は【一部未決】を付けて運び、要件の「未決」にも載せる
sed -i 's/^- \[2\] （実装）大人人数は9人まで/- [2] 大人人数は9人まで。団体の上限は未決/' "$w/docs/design/S-22-001_予約登録.md"; run
grep -q '^  - 【一部未決】大人人数は9人まで。団体の上限は未決（S-22-001/D-03002/2' "$req" && ok || ng "一部未決の行に印を付けて運ぶ"
grep -q '^- 一部未決: 相関チェック（S-22-001/D-03002/2）: 大人人数は9人まで。団体の上限は未決' "$req" && grep -q '### 未決（S-22-001 処理設計書・一部未決）' "$req" && ok || ng "一部未決の行を要件の未決にも載せる"
sed -i 's/^- \[2\] 大人人数は9人まで。団体の上限は未決/- [2] 大人人数は9人まで/' "$w/docs/design/S-22-001_予約登録.md"; run
! grep -q '一部未決' "$req" && ok || ng "決まれば一部未決の印と節は消える"
# 点検で「実装へ」にした場面は、指す行の転記先に添える。書き戻したら添えない
mkdir -p "$w/docs/review"
printf '# 点検した設計書の指紋: 000000000000\n種別\t根拠の行ID\t指摘\t扱い\n実装へ\tS-22-001/D-03002/1\t大人0人・子供だけの入力で拒否される場面\t\n未記載\tS-22-001/D-03002\t上限を超えた団体の場面\t実装へ: S-22-001/D-03002/2（10人で拒否）\n実装へ\tS-22-001/D-03002/2\t書き戻し済みの場面\t書き戻した: S-26-001/D-15001/3\n' > "$w/docs/review/技術の点検.tsv"
sed -i 's/実装へ: S-22-001\/D-03002\/2（10人で拒否）/実装へ: S-26-001\/D-15001\/2（10人で拒否）/' "$w/docs/review/技術の点検.tsv"
printf '種別\t根拠の行ID\t指摘\t扱い\n実装へ\tS-22-001/D-03002\t見出しを指す場面\t\n' > "$w/docs/review/設計書の点検.tsv"; run
grep -A3 'S-22-001/D-03002/1・相関チェック' "$req" | grep -q '点検から（実装で確かめる）: 大人0人・子供だけの入力で拒否される場面' && ok || ng "実装へにした場面を指す行に添える"
grep -A3 'S-22-001/D-03002/1・相関チェック' "$req" | grep -q '点検から（実装で確かめる）: 見出しを指す場面' && ok || ng "見出しを指す場面は見出しの最初の行に添える"
! grep -q '書き戻し済みの場面' "$req" && ok || ng "書き戻した場面は添えない"
(cd "$ROOT/scripts/design" && TAZUNA_ROOT="$w" python3 -c "import review_record; print(sorted(review_record.impl_items('$w')))") | grep -q "S-26-001/D-15001/2" && ok || ng "扱いの実装へは、テストの観点の行を指す"
rm -rf "$w/docs/review"; run
! grep -q '点検から' "$req" && ok || ng "記録がなければ添えない"
# 業務承認が不要の見出しの「（案）」は、人に回さず決定として運ぶ（印は外す）
printf '\n## D-06007 ロックの順序\n\n- [1] （案）予約、在庫の順にロックする\n' >> "$w/docs/design/S-22-001_予約登録.md"; run
grep -q '予約、在庫の順にロックする（S-22-001/D-06007/1' "$req" && ! grep -q '未決（案）: ロックの順序' "$req" && ok || ng "不要の見出しの（案）は決定として運ぶ"
rm -rf "$w"

# ひな形のまま（行も「該当なし」もない）の書類は転記しない。機能は、書類がすべてひな形のままのときだけ
w=$(mktemp -d); mkdir -p "$w/docs/design"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録|" "S-26-001|予約登録|S-22-001"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n' > "$w/docs/design/S-22-001_予約登録.md"
printf '# S-26-001 テスト仕様書：予約登録\n\n## D-15001 テスト観点・ケース\n\n' > "$w/docs/design/S-26-001_予約登録.md"
run
[ ! -e "$w/docs/requirements/S-22-001_予約登録.md" ] && ok || ng "ひな形のままの機能は転記しない（未決だらけの要件を作らない）"
s=$(TAZUNA_ROOT="$w" python3 -c "import sys; sys.path.insert(0,'$ROOT/scripts/design'); import transcribe; print(transcribe.status('$w/docs/design','$w').get('S-22-001'))")
[ "$s" = "—" ] && ok || ng "ひな形のままの書類は「—」（転記するものがない）（$s）"
printf -- '- [1] 同じ受付トークンで2回確定しても、予約は1件だけ登録される\n' >> "$w/docs/design/S-26-001_予約登録.md"
run
req="$w/docs/requirements/S-22-001_予約登録.md"
grep -q '^### 未決（S-22-001 処理設計書）' "$req" && ok || ng "同じ機能の書類を1枚でも書き始めたら、ひな形のままの書類も未決として載せる"
rm -rf "$w"

# 共通の書類の、業務の承認が要る振る舞いは、作業一覧の「全機能で守る決まり」に入る（候補にはしない）。
# 以前の版が docs/domain/candidates/ に転記したブロックは外し、空になったファイルは消す。手で直したとは数えない
w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/docs/domain/candidates"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-12-001|画面共通設計書|"
printf '# S-12-001 画面共通設計書：画面共通設計書\n\n## D-02015 セッション切れの挙動\n\n- [1] セッション切れ時は更新処理を実行せず、ログイン画面へ遷移する\n' > "$w/docs/design/S-12-001_画面共通設計書.md"
src=$(TAZUNA_ROOT="$w" python3 -c "import sys; sys.path.insert(0,'$ROOT/scripts/design'); import transcribe; print(transcribe.plan('$w/docs/design')[2]['S-12-001'])")
cand="$w/docs/domain/candidates/design-S-12-001_画面共通設計書.md"
printf '# 不変条件の候補：画面共通設計書\n\n> ID 設計から転記した、システム共通の業務ルールの候補。正本ではない。\n\n<!-- tazuna:design S-12-001 begin src=%s（scripts/design/transcribe.py が作る。手で直さない） -->\n- 古い候補　判定: 未\n<!-- tazuna:design S-12-001 end -->\n' "$src" > "$cand"
run --check && ok || ng "転記先が変わっただけのブロックは、手で直したとは数えない"
[ "$(status S-12-001)" = "要転記" ] && ok || ng "転記先が変わったら要転記（$(status S-12-001)）"
run
tasks="$w/docs/tasks/S-12-001_画面共通設計書.md"
grep -q '^## 全機能で守る決まり' "$tasks" && grep -q -- '- \[ \] セッション切れ時は更新処理を実行せず、ログイン画面へ遷移する（S-12-001/D-02015/1' "$tasks" && ok || ng "共通の業務の決まりは作業一覧の「全機能で守る決まり」に入る"
[ ! -e "$cand" ] && ok || ng "中身がなくなった候補ファイルは消す"
[ "$(status S-12-001)" = "済" ] && ok || ng "転記し直したら済（$(status S-12-001)）"
rm -rf "$w"

echo "design-transcribe: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
