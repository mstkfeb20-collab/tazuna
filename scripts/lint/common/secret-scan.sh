#!/usr/bin/env bash
# リポジトリに入れた秘密値を見つける（COMMON-018）。中身は secret_scan.py
source "$(dirname "$0")/../lib.sh"
python3 "$(dirname "$0")/secret_scan.py" "$TAZUNA_ROOT" || TAZUNA_LINT_ERRORS=1
lint_finish
