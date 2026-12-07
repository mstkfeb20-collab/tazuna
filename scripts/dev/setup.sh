#!/usr/bin/env bash
# 作業環境を揃える（JDK・Maven・Python の openpyxl・Maven の依存）。何度実行してもよい（揃っていれば何もしない）。
#
#   bash scripts/dev/setup.sh          # 揃える
#   bash scripts/dev/setup.sh --check  # 足りないものを表示するだけ（何も入れない。足りなければ終了コード 1）
#   bash scripts/dev/setup.sh --quick  # Maven の依存の先取り（時間がかかる）をしない
#
# エージェントは作業の最初にこれを1回実行する（AGENTS.md）。pip install や JDK・Maven の入れ直しを個別にしない。
# GitHub のクラウドのエージェントは、セッションごとに新しい環境で始まり、copilot-setup-steps.yml が走らないことがある。
# このスクリプトなら、準備の段階でも、エージェントの作業の最初でも、VS Code・Codespaces（devcontainer）でも同じに揃う。
#
# JDK の版は pom.xml の maven.compiler.release に合わせる。環境の既定の JDK が違う版でも、
# ~/.mavenrc に JAVA_HOME を書くので、mvn は常にこの版で動く（環境変数 JAVA_HOME が別の版を指していても）。
# 入れ方は Ubuntu・Debian の apt（OS のパッケージの取得先は、エージェントのファイアウォールの既定で許可されている）。
# apt がない環境（macOS など）では入れず、足りないものを表示する。
set -u
cd "$(dirname "$0")/../.." || exit 2
MODE="${1:-}"

jdk_want() {
  local v
  v=$(sed -n 's:.*<maven.compiler.release>\([0-9][0-9]*\)</maven.compiler.release>.*:\1:p' pom.xml 2>/dev/null | head -1)
  echo "${v:-17}"
}

java_major() {  # 指定した java の主版（なければ空）
  "$1" -version 2>&1 | sed -n 's/.*version "\([0-9][0-9]*\).*/\1/p' | head -1
}

find_jdk() {  # 入っている JDK のうち、指定の版のホーム（なければ空）
  local v="$1" d j
  j=$(command -v java 2>/dev/null) && j=$(dirname "$(dirname "$(readlink -f "$j")")")
  for d in ${JAVA_HOME:+"$JAVA_HOME"} ${j:+"$j"} /usr/lib/jvm/* /opt/hostedtoolcache/Java_*/*/x64 "$HOME"/.sdkman/candidates/java/*; do
    [ -x "$d/bin/javac" ] || continue
    [ "$(java_major "$d/bin/java")" = "$v" ] && { echo "$d"; return; }
  done
  if [ -x /usr/libexec/java_home ]; then /usr/libexec/java_home -v "$v" 2>/dev/null; fi
}

SUDO=""
if [ "$(id -u)" != 0 ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo -n"; fi
apt_ok() { command -v apt-get >/dev/null 2>&1 && { [ -z "$SUDO" ] && [ "$(id -u)" != 0 ] && return 1; return 0; }; }
APT_UPDATED=""
apt_install() {
  apt_ok || return 1
  [ -n "$APT_UPDATED" ] || { $SUDO apt-get update -q >/dev/null 2>&1; APT_UPDATED=1; }
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -q "$@" >/dev/null 2>&1
}

want=$(jdk_want)
missing=()

# --- JDK ---
home=$(find_jdk "$want")
if [ -z "$home" ]; then
  if [ "$MODE" = "--check" ]; then missing+=("JDK $want")
  else
    echo "JDK $want を入れます"
    apt_install "openjdk-${want}-jdk-headless" || apt_install "openjdk-${want}-jdk" || true
    home=$(find_jdk "$want")
    [ -n "$home" ] || missing+=("JDK $want（apt で入れられませんでした。手で入れてください）")
  fi
fi
if [ -n "$home" ] && [ "$MODE" != "--check" ]; then
  # mvn がいつもこの JDK を使うように（環境変数 JAVA_HOME が別の版でも ~/.mavenrc が勝つ）
  printf 'JAVA_HOME=%s\nexport JAVA_HOME\n' "$home" > "$HOME/.mavenrc"
  # java コマンドの既定もこの版に（入れ替えられる環境だけ）
  if command -v update-alternatives >/dev/null 2>&1 && [ -n "$SUDO$( [ "$(id -u)" = 0 ] && echo root)" ]; then
    $SUDO update-alternatives --set java "$home/bin/java" >/dev/null 2>&1 || true
    $SUDO update-alternatives --set javac "$home/bin/javac" >/dev/null 2>&1 || true
  fi
fi

# --- Maven ---
if ! command -v mvn >/dev/null 2>&1; then
  if [ "$MODE" = "--check" ]; then missing+=("Maven")
  else
    echo "Maven を入れます"
    apt_install maven || true
    command -v mvn >/dev/null 2>&1 || missing+=("Maven（apt で入れられませんでした。手で入れてください）")
  fi
fi

# --- Python の openpyxl（ID 設計のツールが Excel を読む。OS の python3 にも入れる） ---
for py in python3 /usr/bin/python3; do
  command -v "$py" >/dev/null 2>&1 || continue
  "$py" -c 'import openpyxl' 2>/dev/null && continue
  if [ "$MODE" = "--check" ]; then missing+=("openpyxl（$py）"); continue; fi
  echo "openpyxl を入れます（$py）"
  apt_install python3-openpyxl || "$py" -m pip install -q --user openpyxl 2>/dev/null \
    || "$py" -m pip install -q --user --break-system-packages openpyxl 2>/dev/null || true
  "$py" -c 'import openpyxl' 2>/dev/null || missing+=("openpyxl（$py）")
done

# --- Maven の依存の先取り（作業中に外へ取りに行かないように） ---
if [ "$MODE" = "" ] && command -v mvn >/dev/null 2>&1 && [ -f pom.xml ]; then
  echo "Maven の依存を先に取ります（数分かかることがあります）"
  for i in 1 2 3; do
    mvn -B -q org.apache.maven.plugins:maven-dependency-plugin:3.8.1:go-offline && break
    echo "Maven の取得に失敗しました（${i} 回目）。20秒後に取り直します"; sleep 20
  done
fi

if [ ${#missing[@]} -gt 0 ]; then
  echo "足りないもの: ${missing[*]}"
  exit 1
fi
mv_java=""; [ -f "$HOME/.mavenrc" ] && mv_java=" / mvn の JDK: $(sed -n 's/^JAVA_HOME=//p' "$HOME/.mavenrc")"
echo "作業環境は揃っています（JDK $want${mv_java}）"
