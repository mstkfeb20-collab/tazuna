#!/usr/bin/env bash
# PR の本文の未対応の理由に行き先があるか、設計書と実装を同じ PR で変えていないかを確かめる（COMMON-014）。PR の中でだけ見る。
source "$(dirname "$0")/../lib.sh"

python3 "$TAZUNA_ROOT/scripts/lint/common/pr_body.py" "$TAZUNA_ROOT" || TAZUNA_LINT_ERRORS=1
lint_finish
