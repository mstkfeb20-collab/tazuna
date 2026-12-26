#!/usr/bin/env bash
# 画面の見た目の直書きと、静的なアクセシビリティを止める（COMMON-020）。中身は ui.py。決まりは .github/skills/base-screen-mock/SKILL.md
source "$(dirname "$0")/../lib.sh"
python3 "$(dirname "$0")/ui.py" "$TAZUNA_ROOT" || TAZUNA_LINT_ERRORS=1
lint_finish
