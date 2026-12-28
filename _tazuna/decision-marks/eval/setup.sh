#!/usr/bin/env bash
# 評価の作業フォルダを作る（答えの score.py と README は写さない）。
#   bash _tazuna/decision-marks/eval/setup.sh writer|navigator <作業フォルダ>
set -euo pipefail
kind="$1"; dest="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
mkdir -p "$dest"
cp -r "$HERE/$kind/docs" "$dest/"
cp "$HERE/answer.txt" "$HERE/prompt-$kind.md" "$dest/"
mkdir -p "$dest/.github/agents" "$dest/.github/skills/base-navigator" "$dest/scripts/design" "$dest/scripts/lint/common"
cp "$ROOT/.github/agents/design-partner.agent.md" "$dest/.github/agents/"
cp "$ROOT/.github/skills/base-navigator/SKILL.md" "$dest/.github/skills/base-navigator/"
cp "$ROOT/scripts/design/decisions.py" "$dest/scripts/design/"
cp "$ROOT/scripts/lint/common/decision_marks.py" "$dest/scripts/lint/common/"
git -C "$dest" init -q
git -C "$dest" -c user.email=e@e -c user.name=e add -A
git -C "$dest" -c user.email=e@e -c user.name=e commit -qm "PR #12 の答えの前"
echo "作った: $dest（頼む文: $dest/prompt-$kind.md）"
