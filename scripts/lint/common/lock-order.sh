#!/usr/bin/env bash
# ロックの共通順（方式設計書の D-06007）と DDL の外部キーの連鎖（ON DELETE CASCADE / SET NULL）が逆順でないかを確かめる（COMMON-013）。
# db/schema/ や設計書がない案件では何もしない。
source "$(dirname "$0")/../lib.sh"

[ -d "$TAZUNA_ROOT/db/schema" ] || lint_finish
python3 "$TAZUNA_ROOT/scripts/lint/common/lock_order.py" "$TAZUNA_ROOT" || TAZUNA_LINT_ERRORS=1
lint_finish
