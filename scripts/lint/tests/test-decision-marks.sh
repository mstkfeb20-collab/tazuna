#!/usr/bin/env bash
# decision_marks.py（COMMON-021 人の決定の印と決定の記録）の自己テスト。一時的な git リポジトリに設計書と記録を置いて確かめる。
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
PY="$ROOT/scripts/lint/common/decision_marks.py"
pass=0; fail=0
w=$(mktemp -d); mkdir -p "$w/docs/design"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
head='| 番号 | 日付 | 決めた人 | 決めたこと | 根拠（PR・issue・会話） |
| --- | --- | --- | --- | --- |'
rec() { printf '# 決定の記録\n\n%s\n%s\n' "$head" "$1" > "$w/docs/design/decisions.md"; }
doc() { printf '# S-22-002 処理設計書：予約取消\n\n## D-04003 取消料\n\n%s\n' "$1" > "$w/docs/design/S-22-002_予約取消.md"; }
run() { python3 "$PY" "$w" "$@" 2>&1; }
# expect <名前> <ok|ng> <出力に含む文字（空なら見ない）> [--base ref]
expect() {
  local name="$1" want="$2" needle="$3"; shift 3
  local out rc got=ok; out=$(run "$@"); rc=$?; [ "$rc" -ne 0 ] && got=ng
  if [ "$got" = "$want" ] && { [ -z "$needle" ] || grep -qF -- "$needle" <<<"$out"; }; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name（期待 $want・結果 $got）"; echo "$out" | head -6; fi
}

rec '| DR-0001 | 2026-12-28 | Masato | 取消の受付は前日まで | 会話 2026-12-28 |
| DR-0002 | 2026-12-28 | Masato | 宛先は予約者のメール | PR #12 のコメント |'
doc '- [1] 取消は前日まで受け付ける（Masato 2026-12-28 決定 DR-0001）
- [2] 宛先は予約者のメール（宛先は Masato 2026-12-28 決定 DR-0002。送らない場合は案内役の判断）
- [3] 両方（Masato 2026-12-28 承認 DR-0001・DR-0002）
- [4] （廃止）前の行（山田 2026-01-01 決定 DR-0999）'
expect "記録と合う印・範囲つき・2つの番号・廃止の行は通る" ok ""

doc '- [1] 取消は前日まで（Masato 2026-12-28 決定 DR-0009）'
expect "記録にない番号は止める" ng "DR-0009 が決定の記録"
doc '- [1] 取消は前日まで（Masato 2026-12-27 決定 DR-0001）'
expect "日付が違うと止める" ng "日付（印 2026-12-27"
doc '- [1] 取消は前日まで（山田 2026-12-28 決定 DR-0001）'
expect "名前が違うと止める" ng "名前（印 山田"
doc '- [1] 取消は前日まで（Masato 2026-12-28 決定）'
expect "base がないとき番号のない印は警告だけ" ok "WARN  [COMMON-021]"

# base と比べる
doc '- [1] 古い行（Masato 2026-12-01 決定）'
g init -q && g add -A && g commit -qm base
expect "変えていない行の番号のない印は警告だけ" ok "移行の猶予" --base HEAD
doc '- [1] 古い行（Masato 2026-12-01 決定）
- [2] 足した行（Masato 2026-12-28 決定）'
expect "足した行の番号のない印は止める" ng "DR 番号がありません" --base HEAD
doc '- [1] 古い行を変えた（Masato 2026-12-01 決定）'
expect "変えた行の番号のない印は止める" ng "S-22-002_予約取消.md:5" --base HEAD
doc '- [1] 古い行（Masato 2026-12-01 決定）
- [2] 足した行（Masato 2026-12-28 決定 DR-0002）'
expect "足した行に記録と合う番号があれば通る" ok "" --base HEAD

# 記録の形
rec '| DR-0001 | 2026-12-28 | Masato | 前日まで | 会話 |
| DR-0001 | 2026-12-28 | Masato | 別のこと | 会話 |'
doc '- [1] 行'
expect "番号の重複は止める" ng "重複"
rec '| DR-1 | 2026-12-28 | Masato | 前日まで | 会話 |'
expect "番号の形が違うと止める" ng "DR-0001 の形"
rec '| DR-0001 | 12/28 | Masato | 前日まで | 会話 |'
expect "日付の形が違うと止める" ng "YYYY-MM-DD"
rec '| DR-0001 | 2026-12-28 | Masato | 前日まで |'
expect "列が足りないと止める" ng "列が 4 個"
rec '| DR-0002 | 2026-12-28 | Masato | DR-0005 を置き換え。前々日まで | 会話 |'
expect "記録にない番号を置き換えると止める" ng "DR-0005 が記録にありません"

# base にあった記録の行を書き換えたら止める
rec '| DR-0001 | 2026-12-28 | Masato | 取消の受付は前日まで | 会話 2026-12-28 |'
g add -A && g commit -qm rec
rec '| DR-0001 | 2026-12-28 | Masato | 取消の受付は前々日まで | 会話 2026-12-28 |'
expect "記録の行の書き換えは止める" ng "書き換えられたか消えています" --base HEAD
rec '| DR-0001 | 2026-12-28 | Masato | 取消の受付は前日まで | 会話 2026-12-28 |
| DR-0002 | 2026-12-29 | Masato | DR-0001 を置き換え。前々日まで | 会話 2026-12-29 |'
doc '- [1] 取消は前日まで（Masato 2026-12-28 決定 DR-0001）'
expect "置き換えは足せば通り、古い番号の印は警告" ok "DR-0002 に置き換えられています" --base HEAD

# decisions.py が記録の行と印の番号を出す
out=$(TAZUNA_ROOT="$w" python3 "$ROOT/scripts/design/decisions.py" 前日)
grep -q '^\[決定の記録\].*DR-0001' <<<"$out" && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: decisions.py が記録の行を引く: $out"; }
grep -q 'S-22-002/D-04003/1（DR-0001）' <<<"$out" && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: decisions.py が印の番号を出す: $out"; }

# tazuna 本体では、雛形の decisions.md と decisions.py のひな形が同じ
if [ -d "$ROOT/_tazuna" ]; then
  python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts/design'); import decisions; sys.exit(0 if open('$ROOT/docs/design/decisions.md', encoding='utf-8').read() == decisions.RECORD_TEMPLATE else 1)" \
    && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: docs/design/decisions.md と decisions.RECORD_TEMPLATE が違う"; }
fi
rm -rf "$w"
echo "decision-marks: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
