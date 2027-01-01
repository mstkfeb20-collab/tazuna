#!/usr/bin/env bash
# 評価の作業フォルダを作る（答えの score.py と README は写さない）。
#   bash _tazuna/decision-marks/eval/setup.sh writer|navigator|navigator-scope <作業フォルダ>
# navigator-scope は、main（答えの前）と PR のブランチ design/m00005（書き手が答えを反映した後）の2つのコミットを作る
set -euo pipefail
kind="$1"; dest="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
mkdir -p "$dest"
g() { git -C "$dest" -c user.email=e@e -c user.name=e "$@"; }
if [ "$kind" = navigator-scope ]; then
  cp -r "$HERE/$kind/base/docs" "$dest/"
  cp "$HERE/$kind/answer.txt" "$dest/"
else
  cp -r "$HERE/$kind/docs" "$dest/"
  cp "$HERE/answer.txt" "$dest/"
fi
cp "$HERE/prompt-$kind.md" "$dest/"
mkdir -p "$dest/.github/agents" "$dest/.github/skills/base-navigator" "$dest/scripts/design" "$dest/scripts/lint/common"
cp "$ROOT/.github/agents/design-partner.agent.md" "$dest/.github/agents/"
cp "$ROOT/.github/skills/base-navigator/SKILL.md" "$dest/.github/skills/base-navigator/"
# decisions.py marks が読む refs.py・catalog.py・code_refs.py も写す
cp "$ROOT/scripts/design/decisions.py" "$ROOT/scripts/design/refs.py" "$ROOT/scripts/design/catalog.py" "$ROOT/scripts/design/code_refs.py" "$dest/scripts/design/"
cp "$ROOT/scripts/lint/common/decision_marks.py" "$dest/scripts/lint/common/"
g init -q -b main
g add -A
g commit -qm "$([ "$kind" = navigator-scope ] && echo "答えの前（main）" || echo "PR #12 の答えの前")"
if [ "$kind" = navigator-scope ]; then
  g checkout -q -b design/m00005
  cp -r "$HERE/$kind/pr/docs" "$dest/"
  g add -A
  g commit -qm "点検の記録（質問1）と、書き手が人の答えを S-13-001/D-10001/20 に反映"
fi
echo "作った: $dest（頼む文: $dest/prompt-$kind.md）"
