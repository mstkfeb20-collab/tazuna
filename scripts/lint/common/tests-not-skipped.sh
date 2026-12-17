#!/usr/bin/env bash
# テストを止めて通すのを見つける（AGENTS.md の原則3「テストを消したり止めたりして通さない」）。
# 削除は hooks（guard.sh）が止める。ここでは、注釈やビルドの設定で止めているものを見つける。
source "$(dirname "$0")/../lib.sh"

tdir="$TAZUNA_ROOT/src/test"
if [ -d "$tdir" ]; then
  while IFS=: read -r f n _; do
    rel="${f#"$TAZUNA_ROOT"/}"
    lint_error "COMMON-017" "$rel:$n" \
      "テストを止める注釈（@Disabled・@Ignore など）があります" \
      "止めたテストは CI で何も確かめず、通ったように見えます。期待値が合わないなら、設計（要件・テスト仕様）とコードのどちらが正しいかを確かめて直します" \
      "注釈を外して、テストが確かめている決まりに合わせてコードかテストを直してください。設計が変わったなら設計の流れ（設計の PR → 転記）で直します" \
      "AGENTS.md の原則3"
  done < <(grep -rnE '^\s*@(Disabled|DisabledIf[A-Za-z]*|Ignore)\b' "$tdir" --include='*.java' 2>/dev/null)
fi

pom="$TAZUNA_ROOT/pom.xml"
if [ -f "$pom" ]; then
  while IFS=: read -r n line; do
    lint_error "COMMON-017" "pom.xml:$n" \
      "テストを飛ばす・失敗を無視する設定があります（$(echo "$line" | sed 's/^ *//')）" \
      "テストが落ちてもビルドが通り、CI が何も確かめなくなります" \
      "この設定を外してください。遅いテストを分けたいときは、標準化チームに相談して型の設定（プロファイル）で行います" \
      "AGENTS.md の原則3"
  done < <(grep -nE '<(skipTests|testFailureIgnore|maven\.test\.skip|skipITs)>\s*true\s*<' "$pom" 2>/dev/null)
fi
lint_finish
