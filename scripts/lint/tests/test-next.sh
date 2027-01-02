#!/usr/bin/env bash
# scripts/report/next.py（案内役）の自己テスト。GitHub は見ない（--local）。
set -u
unset TAZUNA_BRANCH  # 点検の記録の名前（CI の Lint が export する）を、自己テストの中の別のリポジトリに効かせない
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/report/next.py"; SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"; pass=0; fail=0
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
check() { if grep -qF -- "$2" <<<"$3"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: $1（「$2」がない）"; echo "$3" | sed 's/^/    /'; fi; }
run() { TAZUNA_ROOT="$w" python3 "$PY" "$@" 2>&1; }
mkdir -p "$w/docs/design" "$w/docs/requirements" "$w/src/test"
# 関門の単位は「機能ごと」で試す（一括の関門は下で別に試す）
mkdir -p "$w/harness" && printf '関門: 機能ごと\n' > "$w/harness/design-gate.txt"

python3 "$SNAP" "$w/docs/design/ID設計.md"
# 案件のリポジトリでは機能一覧が書いてあるので、空にしてから始める
python3 - "$w/docs/design/ID設計.md" "$ROOT" <<'EOF2'
import sys
sys.path.insert(0, sys.argv[2] + "/scripts/design"); import catalog
d = catalog.read_snapshot(sys.argv[1]); d["機能一覧"] = []; catalog.write_snapshot(d, sys.argv[1])
EOF2
check "機能一覧が空なら、分かっている範囲で書くよう案内する" "**機能一覧を、分かっている範囲で書く**（社員）" "$(run --local)"

python3 - "$w/docs/design/ID設計.md" "$ROOT" <<'EOF'
import sys
sys.path.insert(0, sys.argv[2] + "/scripts/design"); import catalog
d = catalog.read_snapshot(sys.argv[1])
d["機能一覧"] = [{"機能": "予約取消", "画面": "予約取消画面", "ジョブ": "", "IF": "", "帳票": "", "説明": ""}]
catalog.write_snapshot(d, sys.argv[1])
EOF
out=$(run --local)
check "機能一覧と書類一覧がずれていれば、書類一覧を作り直す" "**書類一覧を作り直す**（社員）" "$out"
check "書類一覧がまだなければ段階は準備" "## 今の段階: 準備" "$out"

python3 "$SNAP" "$w/docs/design/ID設計.tmp" "S-22-001|予約取消|"
python3 - "$w/docs/design/ID設計.md" "$w/docs/design/ID設計.tmp" "$ROOT" <<'EOF'
import sys
sys.path.insert(0, sys.argv[3] + "/scripts/design"); import catalog
d = catalog.read_snapshot(sys.argv[1]); d["書類一覧"] = catalog.read_snapshot(sys.argv[2])["書類一覧"]
catalog.write_snapshot(d, sys.argv[1])
EOF
rm "$w/docs/design/ID設計.tmp"
out=$(run --local)
check "ファイルのない書類は、設計の相棒にドラフトを頼む" "**設計の相棒に、設計書のドラフトを頼む（ファイルのない書類 1 件）**" "$out"
check "初めてなら土台として頼む" "全体を「土台」として1本の PR で頼む" "$out"
check "ひな形だけの PR はマージしない" "ひな形だけの PR はマージしない" "$out"

printf '## REQ-22001 予約取消\n\n- 完了条件:\n\n### 未決（S-22-001 処理設計書）\n\n- 未決: 相関チェック（S-22-001/D-03002）\n' > "$w/docs/requirements/S-22-001_予約取消.md"
no() { if grep -qF -- "$2" <<<"$3"; then fail=$((fail + 1)); echo "NG: $1（「$2」がある）"; else pass=$((pass + 1)); fi; }
no "未決しかない要件は、実装の issue を勧めない" "REQ-22001 を実装する issue を作る" "$(run --local)"
printf '## REQ-22001 予約取消\n\n- 完了条件:\n  - 取り消せる\n\n### 未決（S-22-001 処理設計書）\n\n- 未決（案）: 相関チェック（S-22-001/D-03002/1）: 大人は1人以上\n' > "$w/docs/requirements/S-22-001_予約取消.md"
no "（案）の未決が残る要件（土台のあと）は、実装の issue を勧めない" "REQ-22001 を実装する issue を作る" "$(run --local)"
printf '## REQ-22001 予約取消\n\n- 完了条件:\n  - 取り消せる\n' > "$w/docs/requirements/S-22-001_予約取消.md"
out=$(run --local)
check "テストのない要件は、issue を作る" "**REQ-22001 を実装する issue を作る" "$out"
# 関門の単位が一括なら、設計工程の出口を通るまで実装の issue を勧めない
printf '関門: 一括\n出口:\n' > "$w/harness/design-gate.txt"
out=$(run --local)
no "一括では、出口の前は実装の issue を勧めない" "REQ-22001 を実装する issue を作る" "$out"
check "一括では、出口までの残りを出す" "**設計工程の出口まで" "$out"
check "一括で出口の前なら、段階は設計" "## 今の段階: 設計（設計工程の出口の前）" "$out"
printf '関門: 一括\n出口: 2026-12-20 承認 山田\n' > "$w/harness/design-gate.txt"
check "出口を記録したら、実装の issue を勧める" "**REQ-22001 を実装する issue を作る" "$(run --local)"
printf '# 見出し\nsrc/main/java/A.java\tRESERVED\t#150\nsrc/main/java/B.java\tACTIVE\t#150\tほか\nsrc/main/java/C.java\tPAID\t#151\t受け入れる: 外の形式（山田・2026-12-20）\n' > "$w/harness/hardcode-allow.txt"
out=$(run --local)
check "直書きの許可を、issue ごとの件数で案内する（受け入れた行は数えない）" "直書きの許可を減らす：#150 2 件" "$out"
no "直書きの許可が残るあいだは、結合テストへの引き渡しにしない" "単体テストまで完了（結合テストへ引き渡す）" "$out"
rm -f "$w/harness/hardcode-allow.txt"
rm "$w/harness/design-gate.txt"
no "ファイルがなければ一括（出口の前は実装を勧めない）" "REQ-22001 を実装する issue を作る" "$(run --local)"
printf '関門: 機能ごと\n' > "$w/harness/design-gate.txt"
out=$(cd "$ROOT/scripts/report" && python3 -c "
import next
t, hold = next.gate_todos('一括', '', {'S-11-001': ('方式設計書', '完了'), 'S-22-001': ('予約取消', '書かない')}, [])
print(hold, t[0].what)
t, hold = next.gate_todos('一括', '', {'S-11-001': ('方式設計書', '（案）あり')}, ['S-11-001'])
print(hold, t[0].what)
print(next.gate_todos('機能ごと', '', {'S-11-001': ('方式設計書', '（案）あり')}, []))" 2>&1)
check "全部そろったら、出口の判定と記録を案内する" "True 設計工程の出口を判定して記録する" "$out"
check "残りは状態ごとの件数と転記待ちで出す" "True 設計工程の出口まで：（案）あり 1 件・転記待ち 1 件" "$out"
check "機能ごとでは関門を置かない" "([], False)" "$out"
out=$(cd "$ROOT/scripts/report" && python3 -c "
import next
t, hold = next.gate_todos('一括', '', {'S-11-001': ('方式設計書', '完了')}, [], [20, 21])
print(t[0].what, t[0].how)" 2>&1)
check "後で決める（設計工程の出口）の issue を出口の判定で数える" "点検で「後で決める（設計工程の出口）」にした issue（#20・#21）も閉じる" "$out"

# 点検役の頼み方: 設計の PR に @copilot で頼まない（書き手のセッションが点検役を呼ぶと、別の目にならない）
out=$(cd "$ROOT/scripts/report" && python3 -c "
import next
print(next.ask_checker('design-check', 'copilot/x'))" 2>&1)
check "点検役は新しく頼む（ベースブランチは設計の PR のブランチ）" "エージェントに design-check、ベースブランチに copilot/x（設計の PR のブランチ） を選ぶ" "$out"
check "設計の PR に @copilot で頼まない" "設計の PR に @copilot とコメントして頼まない" "$out"

out=$(run --issue REQ-22001)
check "issue の下書きに対象要件の行" "対象要件: REQ-22001" "$out"
check "issue の下書きに要件のファイル" '`docs/requirements/S-22-001_予約取消.md`（完了条件' "$out"
check "ない要件の下書き" "REQ-99999 は docs/requirements/ にありません" "$(run --issue REQ-99999)"
echo '@Tag("REQ-22001")' > "$w/src/test/ATest.java"
out=$(run --local)
[ -z "$(grep -F 'REQ-22001 を実装する issue' <<<"$out")" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: テストのある要件は issue を求めない"; }

no() { if grep -qF -- "$2" <<<"$3"; then fail=$((fail + 1)); echo "NG: $1（「$2」がある）"; else pass=$((pass + 1)); fi; }

# 案内の順: ファイルのない書類（もとになる設計書）に書けとは言わない。先に相棒にドラフトを頼む
python3 "$SNAP" "$w/docs/design/ID設計.tmp" "S-20-001|データモデル設計書|"
python3 - "$w/docs/design/ID設計.md" "$w/docs/design/ID設計.tmp" "$ROOT" <<'PY'
import sys
sys.path.insert(0, sys.argv[3] + "/scripts/design"); import catalog
d = catalog.read_snapshot(sys.argv[1]); d["書類一覧"] += catalog.read_snapshot(sys.argv[2])["書類一覧"]
catalog.write_snapshot(d, sys.argv[1])
PY
rm "$w/docs/design/ID設計.tmp"
out=$(run --local)
check "もとになる設計書のファイルがなければ、相棒へのドラフトの依頼を先に案内する" "**設計の相棒に、設計書のドラフトを頼む（ファイルのない書類 2 件）**" "$out"
no "ファイルのない設計書のテーブル一覧は案内しない" "テーブル一覧」を書く" "$out"

# 立ち上げ: テンプレートのままのファイルがあれば、最初に案内する
printf '# [プロジェクト名]\n' > "$w/AGENTS.md"
out=$(run --local)
check "AGENTS.md が見本のままなら立ち上げ" "## 今の段階: 立ち上げ" "$out"
check "AGENTS.md を書き換える案内" "**AGENTS.md をこの案件のものにする**（案件リーダー）" "$out"
rm "$w/AGENTS.md"; mkdir -p "$w/_tazuna"
no "origin のない _tazuna は tazuna 本体として扱う" "_tazuna/ を消す" "$(run --local)"
git -C "$w" init -q && git -C "$w" remote add origin https://example.com/org/my-project.git
check "案件のリポジトリに _tazuna が残っていれば消す" "**tazuna 本体専用のフォルダ _tazuna/ を消す**" "$(run --local)"
rm -rf "$w/_tazuna" "$w/.git"

# PR の質問: 人のコメントの「回答: n」「保留: n」で答えたものとする（本文は人が編集しない）
out=$(cd "$ROOT/scripts/report" && python3 -c '
import next as n
b = "## レビュアーに判断してほしいこと\n- 取消料は税込か\n- 返金の日付\n1. 窓口からの取消\n- 端数（保留）\n\n## ハーネスへのフィードバック\n- なし"
print(n.open_questions(b, ["回答: 1, 3"]))
print(n.open_questions(b, ["回答：１", "> 保留: 2", "回答: 3"]))')
check "コメントで答えていない質問が残る" "[(2, '返金の日付')]" "$out"
check "全角の番号・保留も答えとして扱う" "[]" "$out"
out=$(cd "$ROOT/scripts/report" && python3 -c '
import next as n
b = "## レビュアーに判断してほしいこと\n- （案）取消料は税込\n- （案）料率\n- 端数\n- 日付\n"
print(n.open_questions(b, ["@copilot 回答: 1 それでよい", "回答: 2 21日前は0%"]))')
check "@copilot を付けた回答も答えとして扱い、答えの本文の数字（21）は番号にしない" "[(3, '端数'), (4, '日付')]" "$out"

# 不具合の issue: 原因区分で行き先を変える
out=$(cd "$ROOT/scripts/report" && python3 -c '
import next as n
i = {"title": "【不具合】取消料がずれる", "labels": [{"name": "不具合"}]}
print(n.is_bug(i), n.is_bug({"title": "x", "labels": ["不具合"]}), n.is_bug({"title": "REQ-1"}))
for b in ["原因区分: （設計・転記・実装・ハーネスのどれか。分からなければ空）", "原因区分: 設計", "原因区分: 実装"]:
    print([t.what for t in n.bug_todos(i, 7, b, False, "割り当てる")])
print(n.bug_todos(i, 7, "原因区分: 実装", True, "割り当てる"))')
check "不具合を見分ける" "True True False" "$out"
check "原因が決まっていなければ切り分ける" "不具合 #7 の原因を切り分ける" "$out"
check "設計の誤りは設計書を直す" "不具合 #7 の設計書を直す" "$out"
check "実装の誤りは割り当てる" "不具合 #7 の修正を割り当てる" "$out"
check "割り当て済みの実装の誤りは何も出さない" "[]" "$out"

# 単体テストまで終わったら、結合テストへの引き渡しを出す
w2=$(mktemp -d); trap 'rm -rf "$w" "$w2"' EXIT
mkdir -p "$w2/docs/design" "$w2/docs/requirements" "$w2/src/test" "$w2/harness"
printf '関門: 一括\n出口: 2026-12-20 承認 山田\n' > "$w2/harness/design-gate.txt"   # 設計工程の出口を通ったあと
python3 "$SNAP" "$w2/docs/design/ID設計.md"
python3 - "$w2/docs/design" "$ROOT" <<'PY'
import os, sys
sys.path.insert(0, sys.argv[2] + "/scripts/design"); import catalog, id_design
p = os.path.join(sys.argv[1], "ID設計.md")
d = catalog.read_snapshot(p)
d["機能一覧"] = [{"機能": "予約取消", "画面": "", "ジョブ": "", "IF": "", "帳票": "", "説明": ""}]
names = {t["書類ID"]: t["書類名"] for t in d["書類の種類"]}
d["書類一覧"] = [{"書類実体ID": f"{doc}-{k:03d}", "書類ID": doc, "書類名": names[doc], "名前": name, "機能": "",
                 "作成": "書かない", "理由": "テスト"}
                for k, (doc, name, _) in enumerate(id_design.derive(d, sys.argv[1]), 1)]
catalog.write_snapshot(d, p)
PY
printf '## REQ-22001 予約取消\n\n- 完了条件:\n  - 取り消せる\n\n## テスト仕様\n\n- 前日は取り消せる（S-26-001/D-15001/1・正常系）\n- 手配会社の検証環境で通しで確かめる（S-26-001/D-15008/1・結合・総合テストの観点）\n' \
  > "$w2/docs/requirements/S-22-001_予約取消.md"
printf '@Tag("REQ-22001")\n@Tag("S-26-001/D-15001/1")\n' > "$w2/src/test/ATest.java"
out=$(TAZUNA_ROOT="$w2" python3 "$PY" --local 2>&1)
check "全要件にテストがあれば、単体テストまで完了" "## 今の段階: 単体テストまで完了（結合テストへ引き渡す）" "$out"
check "単体で確かめていない行を引き渡す" "S-26-001/D-15008/1 手配会社の検証環境で通しで確かめる" "$out"
check "確かめた行を数える" "テスト仕様 2 行のうち、単体テストで確かめた 1 行" "$out"

# 設計書の点検の記録（docs/review/設計書の点検.tsv）
mkdir -p "$w/docs/review"; rec="$w/docs/review/設計書の点検.tsv"
ls "$w"/docs/design/S-*.md >/dev/null 2>&1 || printf '# S-22-001 処理設計書：予約取消\n\n## D-01002 処理の目的・利用者\n\n- [1] 予約を取り消す\n' > "$w/docs/design/S-22-001_予約取消.md"
printf '種別\t根拠の行ID\t指摘\t扱い\n質問\tS-22-001/D-01002/1\t団体の上限は何人か\t\n未定義\tS-22-001/D-01002/1\t区分値がない\t\n★\tS-11-001/D-06003\t共通に書く\t\n' > "$rec"
TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" begin >/dev/null; TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" stamp >/dev/null
out=$(run --local)
check "点検の質問と止める種別が残っていれば、レビューの前に片付けるよう案内する" "**設計書の点検の質問 1 件を issue にする・止める種別 1 件を直すか理由を書く**（書き手）" "$out"
check "ドラフトの間は CI が警告だけなことを伝える" "ドラフトのままでは CI は警告だけ" "$out"
sed -i 's/団体の上限は何人か\t$/団体の上限は何人か\tissue: #3/; s/区分値がない\t$/区分値がない\t残す: 次の版で足す/' "$rec"
grep -q '設計書の点検の' <<<"$(run --local)" && { fail=$((fail + 1)); echo "NG: issue と残す理由があれば案内しない"; } || pass=$((pass + 1))
f=$(ls "$w"/docs/design/S-*.md | head -1); echo "- [99] 足した行" >> "$f"
check "点検の後に設計書が変われば、点検し直すよう案内する" "**設計書を点検し直す**（書き手）" "$(run --local)"
# 技術の点検の記録（docs/review/技術の点検.tsv）
TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" begin >/dev/null; TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" stamp >/dev/null
check "整合の点検だけなら、技術の点検を案内する" "**技術の点検をして記録を付ける**（書き手）" "$(run --local)"
tech="$w/docs/review/技術の点検.tsv"
printf '種別\t根拠の行ID\t指摘\t扱い\n容量の不足\tS-22-001/D-01002/1\t2 台 × 50 本 > 上限 80 本\t\n試験へ\tS-22-001/D-01002/1\t応答時間は性能試験で\t\n' > "$tech"
TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" begin --kind 技術 >/dev/null; TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/review_record.py" stamp --kind 技術 >/dev/null
out=$(run --local)
check "技術の点検の止める種別を案内する" "**技術の点検の止める種別 1 件を直すか理由を書く**（書き手）" "$out"
check "技術の判断は案件リーダー" "（技術の判断は案件リーダー）" "$out"
echo "- [100] また足した行" >> "$f"
check "技術の点検の後に設計書が変われば、点検し直すよう案内する" "**設計書を点検し直す（技術）**（書き手）" "$(run --local)"

# 設計書の（案）
f=$(ls "$w"/docs/design/S-22-*.md | head -1)
inst=$(basename "$f" | cut -c1-8)
printf '\n## D-03002 相関チェック\n\n- [1] （案）大人は1人以上\n' >> "$f"
out=$(run --local)
check "業務承認が要の見出しの（案）を確かめるよう案内する" "**設計書の（案）1 行を確かめる**（社員）" "$out"
check "（案）は書類ごとの行数で示す" "（書類ごとの行数: S-22-" "$out"
check "開いている PR がなければ、相棒に（案）を確かめる PR を頼む" "設計の相棒に「（案）を確かめる PR」を頼む" "$out"
check "共通の書類を先にする" "共通の書類（方式・コード定義・データモデルなど）を先に" "$out"

# GitHub: 最後の「転記」のワークフローが失敗した統合先を案内する（gh のまね）
mkdir -p "$w/bin"
cat > "$w/bin/gh" <<'EOF2'
#!/usr/bin/env bash
case "$*" in
  *"pulls?state=open"*) echo '[{"number":5,"title":"転記","head":{"ref":"tazuna/transcribe-develop","sha":"abc"},"assignees":[],"draft":false,"user":{"login":"bot"}}]' ;;
  *"issues?state=open"*) echo '[]' ;;
  *"tazuna-transcribe.yml/runs"*) echo '{"workflow_runs":[{"head_branch":"main","conclusion":"failure","html_url":"https://gh/run/1"},{"head_branch":"main","conclusion":"success"},{"head_branch":"develop","conclusion":"failure"}]}' ;;
  *) echo '[]' ;;
esac
EOF2
chmod +x "$w/bin/gh"
out=$(cd "$w" && TAZUNA_ROOT="$w" TAZUNA_PLATFORM=github PATH="$w/bin:$PATH" python3 "$ROOT/scripts/report/next.py" 2>&1)
check "最後の転記が失敗した統合先を案内する" "**転記のワークフローが失敗している（main）**" "$out"
check "PR を作る権限の設定を案内する" "Allow GitHub Actions to create and approve pull requests" "$out"
no "転記の PR が開いている統合先は案内しない" "転記のワークフローが失敗している（develop）" "$out"

# 「（実装）」と言い切った行は、抜き取りで確かめるよう案内する
printf '# S-22-001 処理設計書：予約取消\n\n## D-03002 相関チェック\n\n- [1] （実装）大人人数は1人以上\n' > "$w/docs/design/S-22-001_予約取消.md"
check "（実装）の行の抜き取りを案内する" "「（実装）」と言い切った 1 行を抜き取りで確かめる" "$(run --local)"

# issue に結んでいない未決の行は、相棒に片付けさせ、出口の残りにも数える
printf '# S-22-001 処理設計書：予約取消\n\n## D-03002 相関チェック\n\n- [1] 取消の期限は未決\n- [2] 取消料の端数は未決（後で決める: #37）\n' > "$w/docs/design/S-22-001_予約取消.md"
out=$(run --local)
check "結んでいない未決の行を相棒に片付けさせる" "issue に結んでいない未決の行 1 行を片付ける（まとまりと進め方の案を出す）" "$out"
check "頼み方を示す" "設計の相棒に「未決の行を片付けて」と頼む" "$out"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$w" python3 -c "
import next
t, hold = next.gate_todos('一括', '', {'S-11-001': ('方式設計書', '完了')}, [], [], 3)
print(hold, t[0].what)" 2>&1)
check "結んでいない未決が残れば出口に進まない" "True 設計工程の出口まで：結んでいない未決の行 3 行" "$out"
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/undecided.py" --all)
check "一覧は結んだ行に issue を添える" "S-22-001/D-03002/2 相関チェック（#37）" "$out"
check "一覧は数を出す" "未決の行 2 行（issue に結んでいない 1 行）" "$out"

# 「実装へ」の場面は、テスト仕様に書き戻すよう相棒に出す
mkdir -p "$w/docs/review"
printf '種別\t根拠の行ID\t指摘\t扱い\n実装へ\tS-22-001/D-03002/1\t場面A\t\n' > "$w/docs/review/技術の点検.tsv"
check "実装への場面を書き戻させる" "点検で「実装へ」にした場面 1 件を、次に設計書を直すときテスト仕様に書き戻す" "$(run --local)"
rm -rf "$w/docs/review"

# 実装の順: 土台（共通の作業一覧）を先に、機能はデータを作る機能・指される機能から
v=$(mktemp -d); mkdir -p "$v/docs/design" "$v/docs/requirements" "$v/docs/tasks" "$v/db/schema"
python3 "$SNAP" "$v/docs/design/ID設計.md" "S-11-001|方式設計書|" "S-22-001|予約登録|" "S-22-002|会員登録|" "S-22-003|予約照会|"
printf 'CREATE TABLE member (member_id BIGINT);\n' > "$v/db/schema/member.sql"
printf 'CREATE TABLE reservation (reservation_id BIGINT);\n' > "$v/db/schema/reservation.sql"
printf '# S-22-001 処理設計書：予約登録\n\n## D-05006 CRUD\n\n- [1] memberを参照し、reservationを作成する。\n' > "$v/docs/design/S-22-001_予約登録.md"
printf '# S-22-002 処理設計書：会員登録\n\n## D-05006 CRUD\n\n- [1] memberを作成する。\n' > "$v/docs/design/S-22-002_会員登録.md"
printf '# S-22-003 処理設計書：予約照会\n\n## D-05006 CRUD\n\n- [1] reservationを参照する（S-22-001/D-05006/1 で作った予約）。\n' > "$v/docs/design/S-22-003_予約照会.md"
printf '# 作業一覧\n\n- [ ] トランザクションの境界をそろえる（S-11-001/D-06001/1・トランザクション境界）\n' > "$v/docs/tasks/S-11-001_方式設計書.md"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next
o, need = next.req_order(['REQ-22001', 'REQ-22002', 'REQ-22003'])
print(o, need['REQ-22003'])
print(next.foundation_tasks())
for f in (None, 'open', 'closed'):
    print(f, [t.what for t in next.impl_todos(['REQ-22003', 'REQ-22001', 'REQ-22002'], False, f)])
print(next.issue_draft('土台'))" 2>&1)
check "データを作る機能・指される機能を先に並べる" "['REQ-22002', 'REQ-22001', 'REQ-22003'] ['REQ-22001']" "$out"
check "土台は共通の書類の作業一覧" "['docs/tasks/S-11-001_方式設計書.md']" "$out"
check "土台の issue がまだなら先頭に出す" "None ['土台（共通の作業一覧 1 件）を実装する issue を作る', 'REQ-22002 を実装する issue を作る（1 番目）'" "$out"
check "土台の issue が開いていれば機能の issue を出さない" "open ['機能の実装 3 件は、【土台】の issue が閉じてから']" "$out"
check "土台の issue が閉じたら依存の順に出す" "closed ['REQ-22002 を実装する issue を作る（1 番目）', 'REQ-22001 を実装する issue を作る（2 番目）', 'REQ-22003 を実装する issue を作る（3 番目）']" "$out"
check "土台の下書きは作業一覧と DDL を読ませる" "\`docs/tasks/S-11-001_方式設計書.md\`（作業一覧）" "$out"
check "土台の下書きのタイトル" "タイトル: 【土台】共通の作業一覧を実装する" "$out"
# 共通の書類の行を、前の PR がほかの機能に回したら、ほかの機能の下書きに「ほかの機能に回してある決まり」として載せる
mkdir -p "$v/docs/requirements"; printf '# 要件\n\n## REQ-22001 予約登録\n\n- 完了条件: 予約できる\n' > "$v/docs/requirements/S-22-001_予約登録.md"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next
next.merged_bodies = lambda: [(7, '未対応: S-11-001/D-06001/1（予約照会の機能 S-22-003 の範囲）'), (8, '未対応: S-11-001/D-06001/2（各機能で決める）')]
d = next.issue_draft('REQ-22001')
print(d[d.find('## ほかの機能に回してある決まり'):d.find('## 決まりごと')] if '## ほかの機能に回してある決まり' in d else d[:300])" 2>&1)
check "ほかの機能に回した共通の行を載せる" "S-11-001/D-06001/1\` 予約照会の機能 S-22-003 の範囲（PR #7 で決めた行き先）" "$out"
no "名指しのない「各機能で」は載せない" "D-06001/2" "$out"
rm -rf "$v"

# マージした PR の未対応を行き先ごとに拾う（テスト済み・issue に結んだ・あとで対応したものは外す）
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$w" python3 -c "
import next
merged = [(10, '- 未対応: S-14-001/D-11008/1（TLS は基盤の範囲）\n- 未対応: S-11-001/D-06001/4（カード決済の順序は機能 S-22-006 の範囲）\n未対応: S-13-001/D-10007/1（ログの保存は運用。#54）\n未対応: S-11-001/D-04012（あとで）\n未対応: S-20-001/D-05009/19（一部未決）'),
          (11, '対応: S-11-001/D-04012')]
left = next.open_unhandled(merged)
print(sorted((k, v[1]) for k, v in left.items()))
for t in next.unhandled_todos(left): print(t.what)")
check "行き先を理由で分ける" "[('S-11-001/D-06001/4', '機能'), ('S-14-001/D-11008/1', '運用'), ('S-20-001/D-05009/19', '未決')]" "$out"
check "基盤・運用は【運用】の issue に結ばせる" "基盤・運用に回した未対応 1 行を【運用】の issue に結ぶ" "$out"
no "issue 番号を書いた行・あとで対応した行は残りから外す" "S-13-001/D-10007/1" "$out"
out=$(cd "$ROOT/scripts/report" && python3 -c "
import report
print(report.unhandled('- 未対応: S-14-001/D-11008/1（基盤の範囲）\n* 未対応: S-11-001/D-04012（機能 S-22-006 の範囲）'))")
check "箇条書きの未対応も読む" "'S-14-001/D-11008/1': '基盤の範囲', 'S-11-001/D-04012': '機能 S-22-006 の範囲'" "$out"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$w" python3 -c "
import next
left = next.open_unhandled([(12, '未対応: S-12-001/D-02015/1（土台の範囲。セッション切れの仕組みがない）')])
print(sorted((k, v[1]) for k, v in left.items()))
for t in next.unhandled_todos(left): print(t.what)")
check "土台の範囲は土台に分ける" "[('S-12-001/D-02015/1', '土台')]" "$out"
check "土台に回した行は【土台】の issue に結ばせる" "土台に回した未対応 1 行を【土台】の issue に結ぶ" "$out"

# 標準化チームへの引き渡し: rule-log の「直す場所: 型」でまだ渡していない行を下書きにし、案内する
h=$(mktemp -d); mkdir -p "$h/harness"; echo v0.22.0 > "$h/harness/tazuna-version"
cat > "$h/harness/rule-log.md" <<'R'
# ルール違反の記録

| 日付 | 内容 | 原因 | 防ぐ層 | 直す場所 | 対応 | 記録者 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-01 | 案件の Lint で直した | 原因A | Lint | 案件 | scripts/lint/domain/a.sh | x |
| 2026-12-02 | 点検のスキルに場面がない（PR #5） | 原因B | 文章 | 型 |  | x |
| 2026-12-03 | 転記が候補に置いた | 原因C | 設計 | 型 | 標準化チームへ: https://example/issues/1 | x |
| 2026-12-04 | 日本語のファイル名 | 原因D | Lint | 型 | tazuna v0.20.0: review_record.py | x |
R
out=$(TAZUNA_ROOT="$h" python3 "$PY" --issue 型へ 2>&1)
check "型の行の下書き" "型（tazuna）で直してほしいこと 1 件" "$out"
check "下書きに版と内容" "v0.22.0" "$out"
echo "$out" | grep -q '点検のスキルに場面がない' && ! echo "$out" | grep -q '転記が候補に置いた\|日本語のファイル名\|案件の Lint' && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 渡した・直った・案件の行は載せない: $out"; }
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$h" python3 -c "
import next
for t in next.standard_todos(): print(t.what)
for t in next.feedback_todos([(5, '## ハーネスへのフィードバック\n- なし\n'), (7, '## ハーネスへのフィードバック\n- 点検で迷った\n## 次'), (9, '## ハーネスへのフィードバック\n<!-- 説明 -->\n')]): print(t.what, t.why)")
check "型の行を渡す案内" "型（tazuna）で直すこと 1 件を標準化チームに渡す" "$out"
check "rule-log にない PR のフィードバックを案内" "PR のハーネスへのフィードバック 1 件を rule-log に書く" "$out"
check "フィードバックの PR 番号" "#7 点検で迷った" "$out"
rm -rf "$h"

# 画面の見た目の案内（UI の4つの層）
u=$(mktemp -d); mkdir -p "$u/src/main/resources/templates/fragments" "$u/docs/design"
echo '<html lang="ja"><body><p>x</p></body></html>' > "$u/src/main/resources/templates/a.html"
echo '<div th:fragment="h">x</div>' > "$u/src/main/resources/templates/fragments/common.html"
ui() { (cd "$ROOT/scripts/report" && python3 -c "
import next, sys
for t in next.ui_todos(sys.argv[1]): print(t.what)
" "$u"); }
check "画面があってデザインシステムがなければ、入れる" "デザインシステムを入れる" "$(ui)"
mkdir -p "$u/docs/design-system"; echo '.ds-button { color: var(--c); } .ds-field {}' > "$u/docs/design-system/components.css"
printf '# S-21-001 予約入力\n\n## D-02018 画面の構成\n\n- [1] 合計金額を上に\n' > "$u/docs/design/S-21-001_予約入力.md"
out=$(ui)
check "雰囲気が決まっていなければ、決める" "色合い・雰囲気を決める" "$out"
check "承認のない画面の構成は、モックを作る・承認する" "画面モックを作る・承認する：1 画面（S-21-001）" "$out"
check "部品を使っていない画面は、見た目を反映する" "見た目を反映する：1 画面" "$out"
no "デザインシステムがあれば、入れるは出さない" "デザインシステムを入れる" "$out"
echo '{}' > "$u/docs/design/theme.json"; mkdir -p "$u/docs/design/mock"; echo '<html lang="ja"></html>' > "$u/docs/design/mock/SC-01.html"
printf '# S-21-001 予約入力\n\n## D-02018 画面の構成\n\n- [1] 合計金額を上に。モック docs/design/mock/SC-01.html（山田 2027-01-10 業務承認）\n' > "$u/docs/design/S-21-001_予約入力.md"
echo '<html lang="ja"><body><button class="ds-button">送る</button></body></html>' > "$u/src/main/resources/templates/a.html"
out=$(ui)
no "雰囲気を決めたら出さない" "色合い・雰囲気を決める" "$out"
no "承認とモックがそろえば出さない" "画面モックを作る・承認する" "$out"
no "部品を使えば出さない" "見た目を反映する" "$out"
rm -rf "$u"

# 実装の順（tazuna #75）: 互いに指し合う参照は依存にしない・ジョブの先行は依存にする・並べる対象にない機能は待たない
v=$(mktemp -d); mkdir -p "$v/docs/design" "$v/docs/requirements" "$v/src/test" "$v/src/main"
python3 "$SNAP" "$v/docs/design/ID設計.md" "S-22-001|予約取消|" "S-22-002|予約照会|" "S-22-031|振込取込|" "S-22-032|支払期限切れ取消|" "S-23-001|J110振込取込|S-22-031" "S-23-002|J120支払期限切れ取消|S-22-032" "S-22-009|予約登録|"
printf '# S-22-001 処理設計書：予約取消\n\n## D-03002 相関\n\n- [1] 照会（S-22-002/D-03002/1）から開く。登録（S-22-009/D-03002/1）の予約\n' > "$v/docs/design/S-22-001_予約取消.md"
printf '# S-22-002 処理設計書：予約照会\n\n## D-03002 相関\n\n- [1] 取消（S-22-001/D-03002/1）へ進む\n' > "$v/docs/design/S-22-002_予約照会.md"
printf '# S-23-001 J110\n\n## D-08003 先行・後続関係\n\n- [1] J110→J120の先行関係とする\n' > "$v/docs/design/S-23-001_J110振込取込.md"
printf '# S-23-002 J120\n\n## D-08003 先行・後続関係\n\n- [1] 先行はJ110、後続はJ130。\n' > "$v/docs/design/S-23-002_J120支払期限切れ取消.md"
printf '# S-22-009 予約登録\n' > "$v/docs/design/S-22-009_予約登録.md"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next
o, need, cy = next.req_order_full(['REQ-22001', 'REQ-22002', 'REQ-23001', 'REQ-23002'])
print('order', o); print('need', need['REQ-22001'], need['REQ-22002'], need['REQ-23002']); print('cycles', cy)" 2>&1)
check "互いに指し合う参照は依存にしない" "need [] [] ['REQ-23001']" "$out"
check "ジョブの先行は依存にする（頼られる J110 を先に）" "order ['REQ-23001', 'REQ-22001', 'REQ-22002', 'REQ-23002']" "$out"
check "並べる対象にない機能（予約登録）は待たず、循環もない" "cycles []" "$out"
# 片方向の依存が循環したら、循環した組を返し、案内に出す
printf '# S-22-002 処理設計書：予約照会\n\n## D-03002 相関\n\n- [1] 一覧\n' > "$v/docs/design/S-22-002_予約照会.md"
printf '# S-23-001 J110\n\n## D-08003 先行・後続関係\n\n- [1] 先行はJ120。\n' > "$v/docs/design/S-23-001_J110振込取込.md"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next
o, need, cy = next.req_order_full(['REQ-23001', 'REQ-23002'])
print('cycles', cy)
print([t.what for t in next.impl_todos(['REQ-23001', 'REQ-23002'], False, 'closed')])" 2>&1)
check "循環した組を返す" "cycles [['REQ-23001', 'REQ-23002']]" "$out"
check "循環を案内に出す" "実装の順が決まらない機能がある（互いに先に要る）" "$out"
# 作ってあるのに要件のタグがない要件は、issue を作る案内ではなく、タグを付ける案内にする
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next
print([t.what for t in next.impl_todos(['REQ-22001', 'REQ-22002'], False, 'closed', ['REQ-22002'])])" 2>&1)
check "付け忘れはタグを付ける案内" "作ってある要件のテストに要件のタグを付ける（1 件）" "$out"
no "付け忘れに issue を作る案内を出さない" "REQ-22002 を実装する issue を作る" "$out"
# issue の下書き: 先に要る機能にテストも issue もなければ注意、開いている issue と重なれば注意
printf '# 要件\n\n## REQ-22001 予約取消\n\n- 完了条件: 取り消せる\n' > "$v/docs/requirements/S-22-001_予約取消.md"
printf '# 要件\n\n## REQ-23001 J110振込取込（ジョブ設計書）\n\n- 完了条件: 取り込む\n\n## REQ-23002 J120支払期限切れ取消（ジョブ設計書）\n\n- 完了条件: 取り消す\n' > "$v/docs/requirements/S-23-001_J110.md"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$v" python3 -c "
import next, report
reqs, _ = report.requirements(next.ROOT)
print('A', next.prerequisite_notes('REQ-23002', ['REQ-23002'], reqs, issues=[]))
print('B', next.prerequisite_notes('REQ-23002', ['REQ-23002'], reqs, issues=[(201, 'J110 を作る', '')]))
print('C', next.prerequisite_notes('REQ-23002', ['REQ-23002'], reqs, issues=[(9, 'J120 の続き', ''), (10, '別', '範囲外: J120')]))
print('D', next.prerequisite_notes('REQ-23002', ['REQ-23002'], reqs, issues=None))" 2>&1)
check "先に要る機能にテストも issue もなければ注意" "A ['## 先に要る機能（注意）'" "$out"
check "先に要る機能の名前を出す" "- REQ-23001 J110振込取込（ジョブ設計書）" "$out"
check "題の ID で issue があれば注意しない" "B []" "$out"
check "重なる issue は題の ID で結ぶ" "REQ-23002 J120支払期限切れ取消（ジョブ設計書）（#9）" "$out"
check "issue を読めなければ注意を出さない" "D []" "$out"
rm -rf "$v"

echo "next: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
