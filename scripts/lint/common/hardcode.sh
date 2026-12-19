#!/usr/bin/env bash
# 業務の値と状態の直書きを止める（COMMON-019）。中身は hardcode.py。決まりは docs/conventions.md の「値の持ち方」
source "$(dirname "$0")/../lib.sh"
python3 "$(dirname "$0")/hardcode.py" "$TAZUNA_ROOT" || TAZUNA_LINT_ERRORS=1
lint_finish
