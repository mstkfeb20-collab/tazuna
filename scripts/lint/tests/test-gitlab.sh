#!/usr/bin/env bash
# GitLab で運用するときの道具（scripts/report/gitlab.py と、案内役 next.py の GitLab の読み取り）の自己テスト。
# GitLab の API は、手元で動かすまね（gitlab-mock.py）で代える。
set -u
unset TAZUNA_BRANCH  # 点検の記録の名前（CI の Lint が export する）を、自己テストの中の別のリポジトリに効かせない
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; pass=0; fail=0
w=$(mktemp -d)
python3 "$ROOT/scripts/lint/tests/gitlab-mock.py" "$w/port" "$w/writes" &
mock=$!
trap 'kill $mock 2>/dev/null; rm -rf "$w"' EXIT
for _ in $(seq 50); do [ -s "$w/port" ] && break; sleep 0.1; done
export CI_API_V4_URL="http://127.0.0.1:$(cat "$w/port")/api/v4" CI_PROJECT_ID=42 TAZUNA_GITLAB_TOKEN=t
export no_proxy="127.0.0.1,localhost" NO_PROXY="127.0.0.1,localhost"
unset GITHUB_ACTIONS

check() { if grep -qF -- "$2" <<<"$3"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: $1（「$2」がない）"; echo "$3" | sed 's/^/    /'; fi; }
nocheck() { if grep -qF -- "$2" <<<"$3"; then fail=$((fail + 1)); echo "NG: $1（「$2」がある）"; else pass=$((pass + 1)); fi; }

# --- 案内役 ---
mkdir -p "$w/p/docs/requirements"
printf '## REQ-22001 予約取消\n' > "$w/p/docs/requirements/S-22-001_予約取消.md"
printf '## REQ-22002 取消一覧\n' > "$w/p/docs/requirements/S-22-002_取消一覧.md"
out=$(cd "$w/p" && TAZUNA_ROOT="$w/p" TAZUNA_PLATFORM=gitlab python3 "$ROOT/scripts/report/next.py" 2>&1)
check "MR と issue の数" "開いている MR 6 件・issue 5 件" "$out"
check "下書きの MR は待つ" "MR !1 は作業中（下書き）" "$out"
check "CI が落ちた MR" "MR !2 の CI が失敗している" "$out"
check "答えていない質問だけ数える" "MR !3 の質問に答える（1 件）" "$out"
check "通った MR はレビューしてマージ" "MR !4 をレビューしてマージする" "$out"
check "パイプラインのない MR" "MR !5 の CI が動いていない" "$out"
check "ドラフトのときのパイプラインのまま外した MR は、やり直させる" "MR !6 は、ドラフトのときの CI のまま" "$out"
nocheck "ドラフトのときの CI ではレビューに進ませない" "MR !6 をレビューしてマージする" "$out"
check "担当者のいない要件の issue" "issue #8 の担当者を決める" "$out"
nocheck "MR が閉じる issue は担当者を求めない" "issue #7 の担当者を決める" "$out"
nocheck "担当者のいる issue は求めない" "issue #9 の担当者を決める" "$out"
nocheck "issue のある要件は issue を作らせない" "REQ-22002 を実装する issue を作る" "$out"
nocheck "GitHub の承認の手順を出さない" "Approve and run workflows" "$out"
check "最後の転記のジョブが失敗した統合先を案内する" "転記のジョブが失敗している（main）" "$out"
check "転記の失敗はトークンの設定を案内する" "TAZUNA_GITLAB_TOKEN" "$out"
nocheck "あとで成功した統合先は案内しない" "転記のジョブが失敗している（develop）" "$out"
check "業務の確認が期限切れの担当を出す" "@sato の業務の確認が期限（2026-01-01）を過ぎている（残り 1 行・#10）" "$out"
check "担当ごとの残りを出す" "業務の確認（担当ごとの残り）: @sato 1 行（期限切れ）、田中 1 行" "$out"
check "担当者のない業務の確認は手で割り当てさせる" "#11（田中 の業務の確認）に担当者を手で割り当てる" "$out"
# 担当ごとの（案）の issue を作る・更新する（GitLab は担当者を ID、期限を due_date で渡す）
: > "$w/writes"
(cd "$w/p" && TAZUNA_ROOT="$w/p" TAZUNA_PLATFORM=gitlab python3 -c "
import sys; sys.path.insert(0, '$ROOT/scripts/design')
import owners
h = owners.Hub('$w/p')
print(h.save(None, owners.Who('@suzuki', account='@suzuki'), 'body', '2026-12-20'), h.save(10, owners.Who('@sato', account='@sato'), 'body2'))")
wr=$(cat "$w/writes")
check "GitLab に issue を作る" '"method": "POST", "path": "/api/v4/projects/42/issues"' "$wr"
check "担当者は ID で渡す" '"assignee_ids": [7]' "$wr"
check "期限は due_date" '"due_date": "2026-12-20"' "$wr"
check "既存の issue は更新する" '"method": "PUT", "path": "/api/v4/projects/42/issues/10"' "$wr"
# 複数人の進み具合: MR が触っている設計書は、下書きなら執筆中、そうでなければレビュー中
out=$(cd "$ROOT/scripts/report" && TAZUNA_PLATFORM=gitlab python3 -c '
import changes
for i, prs in sorted(changes.by_document(changes.open_changes("'"$w/p"'")).items()):
    print(i, *changes.state_of(prs))' 2>&1)
check "下書きの MR が触る設計書は執筆中" "S-22-001 執筆中 !1 user1（ドラフト）" "$out"
check "下書きでない MR が触る設計書はレビュー中" "S-22-002 レビュー中 !3 user3" "$out"
out=$(cd "$w/p" && TAZUNA_ROOT="$w/p" TAZUNA_PLATFORM=gitlab TAZUNA_GITLAB_TOKEN=x python3 "$ROOT/scripts/report/next.py" 2>&1)
check "読めないときはトークンを案内する" "GitLab: 見られません" "$out"

# --- origin の URL からプロジェクトを決める ---
out=$(cd "$w/p" && git init -q && unset CI_API_V4_URL CI_PROJECT_ID && for u in \
  https://gitlab.example.co.jp/grp/sub/proj.git git@gitlab.example.co.jp:grp/proj.git ssh://git@git.example.co.jp:2222/grp/proj.git; do
  git remote remove origin 2>/dev/null; git remote add origin "$u"
  python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts/report'); import gitlab; print(*gitlab.where('.'))"; done)
check "https の URL" "https://gitlab.example.co.jp/api/v4 grp/sub/proj" "$out"
check "ssh の短い URL" "https://gitlab.example.co.jp/api/v4 grp/proj" "$out"
check "ssh:// とポート" "https://git.example.co.jp/api/v4 grp/proj" "$out"
out=$(cd "$w/p" && git remote set-url origin git@git.example.co.jp:grp/proj.git && unset TAZUNA_PLATFORM && git config tazuna.platform gitlab \
  && TAZUNA_ROOT="$w/p" python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts/report'); import next; print(next.platform())")
check "git の設定で GitLab と決める" "gitlab" "$out"

# --- MR の説明 ---
out=$(CI_MERGE_REQUEST_IID=3 python3 "$ROOT/scripts/report/gitlab.py" mr-body)
check "MR の説明は API の今のものを読む" "取消料の端数は？" "$out"
out=$(CI_MERGE_REQUEST_IID=3 TAZUNA_GITLAB_TOKEN= CI_MERGE_REQUEST_DESCRIPTION="対象要件: なし" python3 "$ROOT/scripts/report/gitlab.py" mr-body)
check "トークンがなければ CI の変数を読む" "対象要件: なし" "$out"

# --- レポートを書く ---
echo "レポートの本文" > "$w/r.md"
CI_MERGE_REQUEST_IID=3 python3 "$ROOT/scripts/report/gitlab.py" mr-note "$w/r.md"
check "前のレポートのメモ（2ページ目）を更新する" '"method": "PUT", "path": "/api/v4/projects/42/merge_requests/3/notes/101"' "$(cat "$w/writes")"
check "目印を付けて書く" '<!-- tazuna:pr-report -->\nレポートの本文' "$(cat "$w/writes")"
: > "$w/writes"
python3 "$ROOT/scripts/report/gitlab.py" issue-note "日次レポート（develop）" "$w/r.md" "説明"
check "issue がなければ作る" '"method": "POST", "path": "/api/v4/projects/42/issues", "data": {"title": "日次レポート（develop）"' "$(cat "$w/writes")"
check "作った issue にメモを足す" '"path": "/api/v4/projects/42/issues/50/notes"' "$(cat "$w/writes")"
: > "$w/writes"
python3 "$ROOT/scripts/report/gitlab.py" issue-note "REQ-22001 予約取消" "$w/r.md"
check "同じ題の issue があればそこに足す" '"path": "/api/v4/projects/42/issues/7/notes"' "$(cat "$w/writes")"
out=$(TAZUNA_GITLAB_TOKEN=x CI_MERGE_REQUEST_IID=3 python3 "$ROOT/scripts/report/gitlab.py" mr-note "$w/r.md" 2>&1); rc=$?
check "書けなくても CI は止めない（理由だけ出す）" "注意: GitLab に書けません" "$out"
[ "$rc" -eq 0 ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 書けないときも終了コードは 0"; }

# --- MR のテンプレートは PR のテンプレートと同じ中身（PR → MR だけ違う）---
want=$(sed -e 's/ PR\([（ ]\)/ MR\1/g; s/PR の本文/MR の説明/g' "$ROOT/.github/pull_request_template.md")
if [ "$want" = "$(cat "$ROOT/.gitlab/merge_request_templates/Default.md")" ]; then pass=$((pass + 1))
else fail=$((fail + 1)); echo "NG: .gitlab/merge_request_templates/Default.md が PR のテンプレートとずれている（PR のテンプレートから作り直す）"; fi

# 転記の MR: 作業ツリーの変更を API で1コミットにし、MR を出す（開いていれば更新）
t="$w/tr"; mkdir -p "$t/docs/requirements"; git -C "$t" init -q
echo a > "$t/docs/requirements/A.md"; git -C "$t" add -A; git -C "$t" -c user.name=t -c user.email=t@t commit -qm init
echo b > "$t/docs/requirements/A.md"; echo c > "$t/docs/requirements/S-22-002_予約取消.md"; echo "本文" > "$w/body.md"
: > "$w/writes"
out=$(cd "$t" && TAZUNA_ROOT="$t" python3 "$ROOT/scripts/report/gitlab.py" transcribe-mr release/1 "$w/body.md" 2>&1); rc=$?
check "転記の MR を出せた" "転記の MR" "$out"
[ $rc -eq 0 ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 出せたら 0 で終わる（$rc）"; }
commit=$(grep '"repository/commits"\|/repository/commits' "$w/writes")
check "base から作り直すブランチにコミットする" '"branch": "tazuna/transcribe-release-1", "start_branch": "release/1", "force": true' "$commit"
check "変えたファイルは update" '{"action": "update", "file_path": "docs/requirements/A.md", "content": "b\n"}' "$commit"
check "新しいファイルは create（日本語のファイル名もそのまま）" '{"action": "create", "file_path": "docs/requirements/S-22-002_予約取消.md"' "$commit"
git -C "$t" stash -q -u
out=$(cd "$t" && TAZUNA_ROOT="$t" python3 "$ROOT/scripts/report/gitlab.py" transcribe-mr main "$w/body.md" 2>&1)
check "変わるものがなければ何もしない" "転記で変わるものはありません" "$out"
git -C "$t" stash pop -q
out=$(cd "$t" && TAZUNA_GITLAB_TOKEN= GITLAB_TOKEN= TAZUNA_ROOT="$t" python3 "$ROOT/scripts/report/gitlab.py" transcribe-mr main "$w/body.md" 2>&1); rc=$?
[ $rc -ne 0 ] && grep -q "手元で python3 scripts/design/transcribe.py" <<<"$out" && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 出せなければジョブを失敗にし、手元での転記を案内する（$rc）: $out"; }

# 点検の記録（#51）: GitLab の MR のパイプラインでも、向き先のブランチの名前とソースのブランチの名前から GitHub と同じ判定になる
r="$w/rv"; mkdir -p "$r/docs/design"
python3 "$ROOT/scripts/lint/tests/snapshot-for-test.py" "$r/docs/design/ID設計.md" "S-22-001|予約登録|" "S-22-002|予約変更|" "S-22-003|予約照会|"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] 合計は1人以上であること\n' > "$r/docs/design/S-22-001_予約登録.md"
printf '# S-22-002 処理設計書：予約変更\n\n## D-03002 相関チェック\n\n- [1] 下限は登録と同じ（S-22-001/D-03002/1）\n' > "$r/docs/design/S-22-002_予約変更.md"
printf '# S-22-003 処理設計書：予約照会\n\n## D-03002 相関チェック\n\n- [1] 予約番号は必須\n' > "$r/docs/design/S-22-003_予約照会.md"
rg() { git -C "$r" -c user.email=t@t -c user.name=t "$@"; }
RR="$ROOT/scripts/design/review_record.py"
rg init -q -b main && rg add -A && rg commit -qm base && rg checkout -q -b feature/a
sed -i 's/1人以上/2人以上/' "$r/docs/design/S-22-001_予約登録.md"; rg commit -qam a
for k in 整合 技術; do
  (cd "$r" && TAZUNA_ROOT="$r" python3 "$RR" begin --kind $k >/dev/null && p=$(TAZUNA_ROOT="$r" python3 "$RR" path --kind $k) \
    && printf '種別\t根拠の行ID\t指摘\t扱い\n' >> "$p" && TAZUNA_ROOT="$r" python3 "$RR" stamp --kind $k >/dev/null 2>&1)
done
rg add -A; rg commit -qm review
# GitHub: PR の CI はソースを向き先にマージしたコミット（HEAD は名前なし）。GitLab（Free）: ソースのブランチの先頭（名前なし）
judge() {  # judge <名前>: GitHub と GitLab の両方で check し、結果を「GitHub=rc GitLab=rc」で返す
  rg update-ref refs/remotes/origin/main main
  rg checkout -q --detach feature/a; rg merge -q --no-edit origin/main >/dev/null 2>&1
  (cd "$r" && env -u CI_MERGE_REQUEST_IID TAZUNA_ROOT="$r" TAZUNA_IS_PR=1 DESIGN_BASE_REF=origin/main GITHUB_WORKSPACE="$r" GITHUB_HEAD_REF=feature/a \
    python3 "$RR" check >/dev/null 2>&1); gh_rc=$?
  rg checkout -q --detach feature/a
  (cd "$r" && export CI_PROJECT_DIR="$r" CI_MERGE_REQUEST_TARGET_BRANCH_NAME=main CI_MERGE_REQUEST_SOURCE_BRANCH_NAME=feature/a CI_MERGE_REQUEST_IID=9 && \
    TAZUNA_ROOT="$r" TAZUNA_IS_PR=1 DESIGN_BASE_REF="origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME" python3 "$RR" check >/dev/null 2>&1); gl_rc=$?
  rg checkout -q feature/a
  echo "GitHub=$gh_rc GitLab=$gl_rc"
}
got=$(judge); [ "$got" = "GitHub=0 GitLab=0" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 点検した記録は GitHub でも GitLab でも通る: $got"; }
rg checkout -q main; sed -i 's/必須/必須で10桁/' "$r/docs/design/S-22-003_予約照会.md"; rg commit -qam unrelated; rg checkout -q feature/a
got=$(judge); [ "$got" = "GitHub=0 GitLab=0" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 関係ない変更が main に入っても、どちらも古くしない: $got"; }
rg checkout -q main; sed -i 's/登録と同じ/登録と同じ。団体は別/' "$r/docs/design/S-22-002_予約変更.md"; rg commit -qam related; rg checkout -q feature/a
got=$(judge); [ "$got" = "GitHub=1 GitLab=0" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 範囲の行が main で変わったとき、GitHub はマージした中身で止め、GitLab（Free）はリベースの前はまだ気づかない: $got"; }
rg rebase -q main >/dev/null 2>&1
got=$(judge); [ "$got" = "GitHub=1 GitLab=1" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: リベースしてからパイプラインを流せば、GitLab でも GitHub と同じく止める: $got"; }

echo "gitlab: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
