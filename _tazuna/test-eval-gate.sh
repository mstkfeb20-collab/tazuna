#!/usr/bin/env bash
# _tazuna/eval-gate.sh の自己テスト。一時の git リポジトリで、評価の後に対象を変えたら止まることを確かめる。
set -euo pipefail
today=$(date -u +%Y-%m-%d); here=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
cd "$t"; git init -q; git config user.email t@example.invalid; git config user.name t
mkdir -p _tazuna .github/skills/base-design-review .github/skills/base-tech-review .github/agents docs/design scripts/design
cp "$here/_tazuna/eval-gate.sh" _tazuna/
for e in design-review tech-review id-design; do mkdir -p _tazuna/$e/eval/runs; echo a > _tazuna/$e/eval/expected.csv; done
echo s > .github/skills/base-design-review/SKILL.md; echo s > .github/skills/base-tech-review/SKILL.md
echo x > docs/design/ID設計.xlsx; echo c > scripts/design/catalog.py
git add -A; git commit -qm init
ok=0; ng(){ echo "not ok - $1"; ok=1; }; pass(){ echo "ok   - $1"; }
bash _tazuna/eval-gate.sh >/dev/null 2>&1 && ng "一度も回していなければ止まる" || pass "一度も回していなければ止まる"
c=$(git rev-parse HEAD)
for e in design-review tech-review id-design; do mkdir -p _tazuna/$e/eval/runs/$today; echo $c > _tazuna/$e/eval/runs/$today/commit.txt; done
git add -A; git commit -qm runs
bash _tazuna/eval-gate.sh >/dev/null 2>&1 && pass "回した後に変えていなければ通る" || ng "回した後に変えていなければ通る"
echo t >> _tazuna/tech-review/eval/README.md; git add -A; git commit -qm readme
bash _tazuna/eval-gate.sh >/dev/null 2>&1 && pass "README と runs だけの変更では止まらない" || ng "README と runs だけの変更では止まらない"
echo s2 >> .github/skills/base-tech-review/SKILL.md; git commit -qam skill
out=$(bash _tazuna/eval-gate.sh 2>&1) && ng "スキルを変えたら止まる" || { echo "$out" | grep -q "評価 tech-review: 最後の評価" && pass "スキルを変えたら止まる（どの評価かを出す）" || ng "止まる理由に評価の名前が出る"; }
TAZUNA_EVAL_GATE="skip: 急ぎ" bash _tazuna/eval-gate.sh >/dev/null 2>&1 && pass "skip: 理由 で飛ばせる" || ng "skip: 理由 で飛ばせる"
echo deadbeefdeadbeefdeadbeefdeadbeefdeadbeef > _tazuna/design-review/eval/runs/$today/commit.txt; git commit -qam lost
out=$(bash _tazuna/eval-gate.sh 2>&1 || true); [[ "$out" == *"評価 design-review: OK"* ]] && pass "commit.txt のコミットがなければ日付で比べる" || ng "commit.txt のコミットがなければ日付で比べる"
exit $ok
