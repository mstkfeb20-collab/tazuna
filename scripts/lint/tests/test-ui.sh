#!/usr/bin/env bash
# scripts/lint/common/ui.py（COMMON-020 画面の見た目の直書きとアクセシビリティ）の自己テスト
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
pass=0; fail=0
w=$(mktemp -d); T="$w/src/main/resources/templates"; mkdir -p "$T" "$w/docs/design/mock" "$w/docs/design-system" "$w/harness"
run() { python3 "$ROOT/scripts/lint/common/ui.py" "$w" 2>&1; }
expect_ng() { local name="$1" pat="$2"; out=$(run); if grep -q "$pat" <<<"$out"; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name"; echo "$out" | head -5; fi; rm -f "$T"/*.html "$w"/docs/design/mock/*; }
expect_ok() { local name="$1"; out=$(run); if [ -z "$out" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name"; echo "$out" | head -5; fi; rm -f "$T"/*.html "$w"/docs/design/mock/*; }

ok_page='<!DOCTYPE html><html lang="ja"><body><label for="a">名前</label><input id="a" name="a"><button type="submit">送る</button><img src="x.png" alt="ロゴ"></body></html>'
echo "$ok_page" > "$T/ok.html"; expect_ok "名前の付いたページは通る"
echo '<html><body></body></html>' > "$T/a.html"; expect_ng "lang がない" "lang がない"
echo '<html lang="ja"><body><img src="x.png"></body></html>' > "$T/a.html"; expect_ng "alt がない" "alt がない"
echo '<html lang="ja"><body><input id="q" name="q"></body></html>' > "$T/a.html"; expect_ng "入力欄に名前がない" "<input> に名前がない"
echo '<html lang="ja"><body><label>検索 <select name="s"><option>1</option></select></label></body></html>' > "$T/a.html"; expect_ok "label で囲めば通る"
echo '<html lang="ja"><body><input th:id="${f}" name="q"><input type="hidden" name="t"></body></html>' > "$T/a.html"; expect_ok "式の id と hidden は確かめない"
echo '<html lang="ja"><body><button type="button"></button></body></html>' > "$T/a.html"; expect_ng "ボタンに名前がない" "<button> に名前"
echo '<html lang="ja"><body><p style="color: red">x</p></body></html>' > "$T/a.html"; expect_ng "style 属性" "style 属性"
printf '<html lang="ja"><head><style>\n.a { color: #ff0000; }\n</style></head><body></body></html>\n' > "$T/a.html"; expect_ng "style の中の色" "色を直接書いている"
printf '.b { padding: 12px; }\n' > "$w/docs/design/mock/m.css"; expect_ng "CSS の寸法" "寸法を直接書いている"
printf '.b { padding: var(--space-3); color: var(--color-text); margin: 0; }\n@media (max-width: 40rem) { .b { flex: 1; } }\n' > "$w/docs/design/mock/m.css"; expect_ok "トークンと @media は通る"
printf ':root { --c: #fff; }\n' > "$w/docs/design-system/tokens.css"; echo "$ok_page" > "$T/ok.html"; expect_ok "デザインシステムは検査しない"
echo '<html lang="ja"><body><p style="x">x</p></body></html>' > "$T/a.html"; echo "src/main/resources/templates/a.html #12" > "$w/harness/ui-allow.txt"; expect_ok "許可の一覧（issue 番号つき）は通る"
echo '<html lang="ja"><body><p style="x">x</p></body></html>' > "$T/a.html"; echo "src/main/resources/templates/a.html" > "$w/harness/ui-allow.txt"; expect_ng "理由のない許可は効かない" "style 属性"
rm -rf "$w"
echo "ui: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
