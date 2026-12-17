"""COMMON-018: リポジトリに入れた秘密値（鍵・トークン・パスワード）を見つける。

AI は動作確認のために、鍵やパスワードを設定ファイルへ直接書くことがある。一度コミットすると、消しても履歴に残り、
鍵の作り直しが要る。外の道具や脆弱性のデータを使わず、どこでも動く1層目の検査として、よくある形だけを探す。

- 形のはっきりした秘密（秘密鍵の先頭行・主要なクラウドやサービスのキーの形）は、どのファイルでも探す
- 「password=…」のような設定は、設定ファイル（.properties・.yml・.yaml・.env・.json・.xml・.conf）だけで探す。
  値が ${…} の参照・空・明らかな見本（dummy・example・changeme・.invalid など）なら見ない
- 本当に秘密ではない値（テストの固定値など）は harness/secret-allow.txt に「パス<TAB>値」で書いて外す（人が書く）
"""
import os
import re
import subprocess
import sys

RULE = "COMMON-018"
STRONG = [
    ("秘密鍵", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----")),
    ("AWS のアクセスキー", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub のトークン", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("GitLab のトークン", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("Slack のトークン", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google の API キー", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Azure のストレージキー", re.compile(r"AccountKey=[A-Za-z0-9+/]{40,}={0,2}")),
    ("Stripe 形式のキー", re.compile(r"\b[sr]k_live_[0-9A-Za-z]{20,}\b")),
    ("URL の中のパスワード", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s:/@${}]{6,})@")),
]
CONFIG_EXT = (".properties", ".yml", ".yaml", ".env", ".json", ".xml", ".conf", ".ini", ".toml")
KEY_VALUE = re.compile(
    r"""(?i)(?:^|[\s"'{,])([a-z0-9_.-]*(?:password|passwd|pwd|secret|api[_-]?key|apikey|access[_-]?key|private[_-]?key|token|credential)[a-z0-9_.-]*)"""
    r"""\s*["']?\s*[:=]\s*["']?([^\s"'#,}]+)""")
PLACEHOLDER = re.compile(r"(?i)^(\$\{.*|<.*>|\*+|x+|dummy.*|example.*|sample.*|changeme|change-me|password|secret|test.*|none|null|true|false|.*\.invalid.*|.*example\.(com|jp|org).*|todo.*|placeholder.*|your[_-].*)$")
SKIP_DIRS = ("target/", "node_modules/", ".git/", ".pit/", ".tazuna-download/")


def files(root):
    try:
        out = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
        if out:
            return out
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    found = []
    for d, _, fs in os.walk(root):
        for f in fs:
            found.append(os.path.relpath(os.path.join(d, f), root))
    return found


def allowed(root):
    path = os.path.join(root, "harness", "secret-allow.txt")
    if not os.path.isfile(path):
        return set()
    pairs = set()
    for line in open(path, encoding="utf-8"):
        if line.strip() and not line.startswith("#") and "\t" in line:
            p, v = line.rstrip("\n").split("\t", 1)
            pairs.add((p.strip(), v.strip()))
    return pairs


def scan(root):
    allow = allowed(root)
    hits = []
    for rel in files(root):
        rel = rel.replace(os.sep, "/")
        if rel.startswith(SKIP_DIRS) or "/target/" in rel or rel == "harness/secret-allow.txt":
            continue
        path = os.path.join(root, rel)
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError, PermissionError):
            continue  # バイナリなどは見ない
        config = rel.lower().endswith(CONFIG_EXT) or os.path.basename(rel).startswith(".env")
        for n, line in enumerate(lines, 1):
            for name, rx in STRONG:
                m = rx.search(line)
                if m and (rel, m.group(0)) not in allow and not (m.groups() and PLACEHOLDER.match(m.group(1) or "")):
                    hits.append((rel, n, name, m.group(0)))
            if config:
                for m in KEY_VALUE.finditer(line):
                    value = m.group(2)
                    if len(value) < 6 or PLACEHOLDER.match(value) or (rel, value) in allow:
                        continue
                    hits.append((rel, n, f"設定の秘密値（{m.group(1)}）", value))
    return hits


def mask(v):
    """CI のログに秘密値の一部も出さない。長さだけを示す"""
    return f"{len(v)} 文字。値は伏せる"


def main(root):
    hits = scan(root)
    for rel, n, name, value in hits:
        print(f"ERROR [{RULE}] {rel}:{n}\n"
              f"  内容: {name}らしい値（{mask(value)}）がリポジトリに入っています\n"
              "  理由: 一度コミットした秘密値は、消しても履歴に残ります。漏れたものとして鍵やパスワードを作り直す必要があります\n"
              "  修正: 値を消し、環境変数か秘密管理から読む形（${…}）にする。すでにコミットしたなら、案件リーダーに伝えて鍵を作り直す。"
              "本当に秘密でない値（テストの固定値など）なら、人が harness/secret-allow.txt に「パス<TAB>値」で書く\n"
              "  参照: docs/design の S-14（秘密情報の扱い）・デジタル庁 AI駆動開発実践ガイドブック 2.3.6", file=sys.stderr)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TAZUNA_ROOT", os.getcwd())))
