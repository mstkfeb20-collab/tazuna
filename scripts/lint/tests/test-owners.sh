#!/usr/bin/env bash
# 設計書の担当（scripts/design/owners.py）の自己テスト。
# CODEOWNERS の区画、（案）の確認する人への割り当て、【業務の確認】の issue の作り直し（GitHub・GitLab の読み書きはまねで代える）。
# GitLab の読み書きそのものは test-gitlab.sh で確かめる。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; pass=0; fail=0
SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
check() { if grep -qF -- "$2" <<<"$3"; then ok; else ng "$1（「$2」がない）"; echo "$3" | sed 's/^/    /' | head -20; fi; }
nocheck() { if grep -qF -- "$2" <<<"$3"; then ng "$1（「$2」がある）"; else ok; fi; }

w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir -p "$w/docs/design" "$w/.github" "$w/.gitlab"
python3 "$SNAP" "$w/docs/design/ID設計.md" \
  "S-15-001|コード定義書||書く|@lead|@kato" \
  "S-22-001|予約登録||書く|yamada、@suzuki|@sato" \
  "S-22-002|ログイン||書く||" \
  "S-26-001|予約登録|S-22-001|書く||" \
  "S-25-001|R-02入金不一致リスト||書かない|@x|@y"
printf '# S-15-001 コード定義書：コード定義書\n\n## D-05005 区分値\n\n- [1] （案）返金理由に「出発日後の入金」を足す（S-22-001/D-03002/2 の場面）\n- [2] （案）性別は男性・女性・回答しない\n' > "$w/docs/design/S-15-001_コード定義書.md"
printf '# S-22-001 処理設計書：予約登録\n\n## D-03002 相関チェック\n\n- [1] （案）大人は1人以上\n- [2] （案）大人は9人まで\n' > "$w/docs/design/S-22-001_予約登録.md"
printf '# S-22-002 処理設計書：ログイン\n\n## D-03002 相関チェック\n\n- [1] （案）ログインIDは必須\n' > "$w/docs/design/S-22-002_ログイン.md"
printf '# 既定\n*  @your-org/project-lead\n' > "$w/.github/CODEOWNERS"
printf '# 既定\n*  @group/lead\n' > "$w/.gitlab/CODEOWNERS"
export TAZUNA_ROOT="$w"
py() { python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts/design'); $1"; }

# --- CODEOWNERS ---
python3 "$ROOT/scripts/design/owners.py" codeowners --check >/dev/null 2>&1 && ng "区画がないと食い違いとして止める" || ok
python3 "$ROOT/scripts/design/owners.py" codeowners >/dev/null
co=$(cat "$w/.github/CODEOWNERS")
check "書く人と確認する人を並べる" "/docs/design/S-22-001_*" "$co"
check "@ を付けて、重ねずに並べる" "@yamada @suzuki @sato" "$co"
nocheck "担当のない書類は書かない" "S-22-002" "$co"
nocheck "書かない書類は書かない" "S-25-001" "$co"
check "既定の行は残す" "@your-org/project-lead" "$co"
check "GitLab の CODEOWNERS にも書く" "/docs/design/S-15-001_*" "$(cat "$w/.gitlab/CODEOWNERS")"
check "機能の書類は中心の書類の担当を引き継ぐ" "/docs/design/S-26-001_*" "$co"
out=$(python3 "$ROOT/scripts/design/owners.py" codeowners --check 2>&1) && ng "分担しているのに確認する人のいない書類があれば止める" || ok
check "確認する人のいない書類を名指しする" "確認する人が決まっていない書類があります: S-22-002 ログイン" "$out"
nocheck "引き継いだ書類は名指ししない" "S-26-001 予約登録" "$out"
python3 "$ROOT/scripts/design/owners.py" codeowners >/dev/null
[ "$(grep -c '設計書の担当ここまで' "$w/.github/CODEOWNERS")" = 1 ] && ok || ng "作り直しても区画は1つ"

# --- 書き出し: 担当がどの行もなければ列を省く ---
out=$(py "import catalog; d=catalog.read_snapshot('$w/docs/design/ID設計.md'); print(catalog.render_snapshot(d).split('## 書類の種類')[0])")
check "担当がある書き出しは列を持つ" "| 書く人 | 確認する人 |" "$out"
out=$(py "import catalog; d=catalog.read_snapshot('$w/docs/design/ID設計.md'); [r.update({'書く人': '', '確認する人': ''}) for r in d['書類一覧']]; print(catalog.render_snapshot(d).split('## 書類の種類')[0])")
nocheck "担当がどこにもなければ列を省く（取り込んだだけの案件で食い違わない）" "書く人" "$out"

# --- （案）の割り当て ---
out=$(python3 "$ROOT/scripts/design/owners.py" proposals)
check "書類の確認する人に回し、ほかの書類の行IDを指す（案）はその書類の確認する人に回す" "@sato: 3 行" "$out"
check "指していない（案）は書類の確認する人" "@kato: 1 行" "$out"
check "確認する人のいない書類は未割り当てとして見せる" "未割り当て: 1 行" "$out"
out=$(python3 "$ROOT/scripts/design/owners.py" proposals --apply 2>&1) && ng "未割り当てがあれば issue を作らない" || ok
check "未割り当ての書類を名指しして止める" "確認する人が決まっていない書類の（案）があるので、issue を作りません: S-22-002" "$out"
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/report/next.py" --local)
check "案内役が担当を決めさせる" "確認する人が決まっていない書類 1 件に担当を決める" "$out"
# ここからは S-22-002 にも担当を決めた状態
python3 "$SNAP" "$w/docs/design/ID設計.md" \
  "S-15-001|コード定義書||書く|@lead|@kato" \
  "S-22-001|予約登録||書く|yamada、@suzuki|@sato" \
  "S-22-002|ログイン||書く||@ito" \
  "S-26-001|予約登録|S-22-001|書く||" \
  "S-25-001|R-02入金不一致リスト||書かない|@x|@y"
python3 "$ROOT/scripts/design/owners.py" codeowners >/dev/null
python3 "$ROOT/scripts/design/owners.py" codeowners --check >/dev/null 2>&1 && ok || ng "全部の書類に確認する人がいれば通す"
out=$(py "
import owners
g = owners.assign(owners.review_record.pending_proposals('$w/docs/design'), owners.owners('$w/docs/design'))
print({k: [l for l, _, _ in v] for k, v in sorted(g.items())})")
check "共通の書類の（案）を業務の担当へ" "'@sato': ['S-15-001/D-05005/1', 'S-22-001/D-03002/1', 'S-22-001/D-03002/2']" "$out"
check "残りは書類の確認する人" "'@kato': ['S-15-001/D-05005/2']" "$out"

# --- issue の作り直し（まねの Hub） ---
cat > "$w/fake.py" <<'EOF'
import json, sys
sys.path.insert(0, sys.argv[1])
import owners
class Fake:
    def __init__(self, have): self.have, self.log = have, []
    def issues(self): return self.have
    def save(self, num, who, body, due=""):
        self.log.append(("save", num, who, due, body)); return num or 99
    def close(self, num): self.log.append(("close", num))
old = "<!-- tazuna:proposals @sato -->\n- [x] `S-22-001/D-03002/1` 相関チェック: 大人は1人以上\n- [ ] `S-22-001/D-03002/9` 消えた行\n"
h = Fake([{"num": 5, "who": "@sato", "body": old, "due": "2026-12-20"},
          {"num": 6, "who": "@gone", "body": "<!-- tazuna:proposals @gone -->\n", "due": ""}])
owners.cmd_proposals(True, "", sys.argv[2], h)
for e in h.log:
    print(json.dumps(e, ensure_ascii=False))
print(owners.status([{"num": 5, "who": "@sato", "body": old, "due": "2026-12-01"},
                     {"num": 7, "who": "@kato", "body": "- [x] `a`\n", "due": "2026-12-01"}], today="2026-12-05"))
EOF
out=$(python3 "$w/fake.py" "$ROOT/scripts/design" "$w/docs/design")
check "既存の issue は更新する（期限は前のまま）" '["save", 5, "@sato", "", ' "$out"
check "答えたチェックは残す" '- [x] `S-22-001/D-03002/1`' "$out"
nocheck "（案）が外れた行は消す" "S-22-001/D-03002/9" "$out"
check "新しい担当の issue を作る" '["save", null, "@kato"' "$out"
check "引き継ぎで決まった担当にも issue を作る" '["save", null, "@ito"' "$out"
nocheck "未割り当ての issue は作らない" '"未割り当て"' "$out"
check "（案）がなくなった人の issue は閉じる" '["close", 6]' "$out"
check "答え方を書く" "直す: 行ID 正しい内容" "$out"
check "期限切れで残りのある人を先に" "[('@sato', 1, '2026-12-01', True, 5), ('@kato', 0, '2026-12-01', False, 7)]" "$out"

# --- 分担しない案件（担当がどこにもない）: issue を作らず、Lint も止めない ---
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-001|予約登録||書く||"
out=$(python3 "$ROOT/scripts/design/owners.py" proposals --apply 2>&1); rc=$?
[ $rc = 0 ] && ok || ng "分担しない案件では --apply は何もせず成功"
check "分担しない案件では PR のコメントで答える" "issue は作りません" "$out"
python3 "$ROOT/scripts/design/owners.py" codeowners >/dev/null
python3 "$ROOT/scripts/design/owners.py" codeowners --check >/dev/null 2>&1 && ok || ng "分担しない案件では区画を消して通す"
nocheck "担当がなくなれば区画を消す" "設計書の担当" "$(cat "$w/.github/CODEOWNERS")"
python3 "$SNAP" "$w/docs/design/ID設計.md" \
  "S-22-001|予約登録||書く|yamada、@suzuki|@sato" "S-22-002|ログイン||書く||"

# --- PR レポート: 変えた設計書の担当 ---
cd "$w" && git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm base && cd "$ROOT"
printf -- '- [3] 子供は大人と一緒\n' >> "$w/docs/design/S-22-001_予約登録.md"
(cd "$w" && git add -A && git -c user.name=t -c user.email=t@t commit -qm change)
out=$(cd "$w" && TAZUNA_PR_BODY="対象要件: なし" python3 "$ROOT/scripts/report/report.py" pr --base HEAD~1 2>&1)
check "変えた書類の担当を名指しする" "| S-22-001 予約登録 | @yamada @suzuki | @sato |" "$out"
printf -- '- [2] （案）ログインIDは英数字\n' >> "$w/docs/design/S-22-002_ログイン.md"
(cd "$w" && git add -A && git -c user.name=t -c user.email=t@t commit -qm change2)
out=$(cd "$w" && TAZUNA_PR_BODY="対象要件: なし" python3 "$ROOT/scripts/report/report.py" pr --base HEAD~1 2>&1)
check "担当のない書類は担当なしと出す" "| S-22-002 ログイン | — | **担当なし**" "$out"

echo "owners: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
