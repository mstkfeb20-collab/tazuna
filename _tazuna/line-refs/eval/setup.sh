#!/usr/bin/env bash
# 評価の作業フォルダを作る（答えの score.py と README は写さない）。
#   bash _tazuna/line-refs/eval/setup.sh writer|navigator <作業フォルダ>
set -euo pipefail
kind="$1"; dest="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
case "$kind" in writer|navigator) ;; *) echo "writer か navigator を指定してください" >&2; exit 2;; esac
mkdir -p "$dest"
cp -r "$HERE/project/docs" "$HERE/project/src" "$dest/"
cp "$HERE/answer.txt" "$HERE/prompt-$kind.md" "$dest/"
mkdir -p "$dest/.github/agents" "$dest/.github/skills/base-navigator" "$dest/scripts/design" "$dest/scripts/lint/common" "$dest/harness"
cp "$ROOT/AGENTS.md" "$dest/"
cp "$ROOT/.github/agents/design-partner.agent.md" "$dest/.github/agents/"
cp "$ROOT/.github/skills/base-navigator/SKILL.md" "$dest/.github/skills/base-navigator/"
cp "$ROOT/harness/how-to-develop.md" "$ROOT/harness/line-refs.md" "$dest/harness/"
cp "$ROOT/scripts/design/refs.py" "$ROOT/scripts/design/catalog.py" "$ROOT/scripts/design/decisions.py" "$ROOT/scripts/design/code_refs.py" "$dest/scripts/design/"
cp "$ROOT/scripts/lint/common/line_refs.py" "$ROOT/scripts/lint/common/decision_marks.py" "$ROOT/scripts/lint/common/tag_refs.py" "$ROOT/scripts/lint/common/ref_forms.py" "$dest/scripts/lint/common/"
git -C "$dest" init -q
git -C "$dest" -c user.email=e@e -c user.name=e add -A
git -C "$dest" -c user.email=e@e -c user.name=e commit -qm "答えの前"
echo "作った: $dest（頼む文: $dest/prompt-$kind.md）"
