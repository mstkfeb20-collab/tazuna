#!/usr/bin/env bash
# tazuna の新しいバージョンを出す（tazuna 本体だけで使う。案件では _tazuna/ ごと消える）。
#   _tazuna/release.sh v0.5.0
# harness/tazuna-version の書き換え・Lint と自己テスト・コミット・タグ・push を1回で行う。
# 手で打つと tazuna-version の書き換えが漏れるため（漏れたタグは CI「タグとバージョンの確認」が赤にする）。
set -euo pipefail
TAG="${1:-}"
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "使い方: _tazuna/release.sh vX.Y.Z" >&2; exit 2; }
cd "$(git rev-parse --show-toplevel)"
[ -d _tazuna ] || { echo "tazuna 本体で実行してください" >&2; exit 2; }
[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "main で実行してください" >&2; exit 2; }
git diff --quiet && git diff --cached --quiet || { echo "未コミットの変更があります" >&2; exit 2; }
git fetch -q origin main && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "origin/main と揃えてから実行してください" >&2; exit 2; }
git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && { echo "タグ $TAG はもうあります" >&2; exit 2; }

# 評価セットの関門: スキル・エージェント・評価セットを、最後に評価を回した後で変えていたらタグを打たない。
# 評価は AI の実行が要り CI で回せないため、タグの前に確かめる（回し方は各 eval/README.md）。
# どうしても先に出すときは TAZUNA_EVAL_GATE="skip: 理由" を付ける（理由はタグのメッセージに残る）
eval_gate() {
  local name="$1"; shift
  local runs="_tazuna/$name/eval/runs" last commit
  last=$(ls -1 "$runs" 2>/dev/null | grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}' | sort | tail -1)
  if [ -z "$last" ]; then echo "評価 $name: まだ一度も回していません（$runs）"; return 1; fi
  if [ -f "$runs/$last/commit.txt" ]; then
    commit=$(tr -d '[:space:]' < "$runs/$last/commit.txt")
    if ! git diff --quiet "$commit" HEAD -- "$@" "_tazuna/$name/eval" ":(exclude)$runs" ":(exclude)_tazuna/$name/eval/README.md"; then
      echo "評価 $name: 最後の評価（$last、$commit）の後に、次が変わっています。回し直してください:"; git diff --stat "$commit" HEAD -- "$@" "_tazuna/$name/eval" ":(exclude)$runs" ":(exclude)_tazuna/$name/eval/README.md" | tail -5; return 1
    fi
  else
    local changed; changed=$(git log -1 --format=%cs -- "$@" "_tazuna/$name/eval" ":(exclude)$runs" ":(exclude)_tazuna/$name/eval/README.md")
    if [[ "$changed" > "${last:0:10}" ]]; then echo "評価 $name: 最後の評価（$last）の後（$changed）に変わっています。回し直してください（runs に commit.txt も置く）"; return 1; fi
  fi
}
gate_ng=0
eval_gate design-review .github/skills/base-design-review .github/agents/design-check.agent.md || gate_ng=1
eval_gate tech-review .github/skills/base-tech-review .github/agents/tech-check.agent.md || gate_ng=1
eval_gate id-design docs/design/ID設計.xlsx scripts/design/catalog.py scripts/design/transcribe.py || gate_ng=1
if [ "$gate_ng" = 1 ]; then
  case "${TAZUNA_EVAL_GATE:-}" in
    skip:*) echo "評価の関門を飛ばします（${TAZUNA_EVAL_GATE}）";;
    *) echo "評価の関門で止めました。評価を回すか、TAZUNA_EVAL_GATE=\"skip: 理由\" を付けてください" >&2; exit 2;;
  esac
fi

bash scripts/lint/run-all.sh
for t in scripts/lint/tests/test-*.sh .github/hooks/tests/test-*.sh; do [ -f "$t" ] && bash "$t" >/dev/null; done
echo "$TAG" > harness/tazuna-version
git commit -qm "$TAG" -- harness/tazuna-version
if [ -n "${TAZUNA_EVAL_GATE:-}" ]; then git tag -a "$TAG" -m "$TAG（評価の関門: ${TAZUNA_EVAL_GATE}）"; else git tag "$TAG"; fi
git push -q origin main "refs/tags/$TAG"
echo "$TAG を出しました。案件では scripts/tazuna-update.sh $TAG で取り込めます"
