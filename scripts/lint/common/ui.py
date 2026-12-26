#!/usr/bin/env python3
"""画面の見た目の直書きと、静的なアクセシビリティを検査する（COMMON-020）。

決まりは .github/skills/base-screen-mock/SKILL.md（4つの層・故障と変更の線引き）と、
画面共通設計書の D-02010（アクセシビリティ）・D-02017（デザインシステムの参照）。

対象: 画面の雛形（src/main/resources/templates/**/*.html）、静的なファイル（src/main/resources/static/**/*.html・*.css）、
      画面モック（docs/design/mock/**/*.html・*.css）
検査:
- デザインの値の直書き → ERROR
  - HTML の style 属性・bgcolor・color 属性
  - CSS（<style> の中を含む）の色（#rgb・rgb()・hsl()）と、0 以外の寸法（px・rem・em・pt・%は除く）。
    値は docs/design-system/ のトークン（var(--…)）で書く。@media の条件の行は除く
  - デザインシステムそのもの（docs/design-system/）と、名前が tokens.css のファイルは検査しない
- 静的なアクセシビリティ → ERROR
  - <html> に lang がない
  - <img> に alt がない
  - 入力欄（input・select・textarea。hidden・submit・button・reset・image を除く）に、名前がない
    （label の for・label の中・aria-label・aria-labelledby・title のどれもない）。th:id のように式で決まる id は確かめない
  - <button> に、中の文字も aria-label もない
許可: harness/ui-allow.txt に「パス」と「#issue 番号」か「受け入れる: 理由」を書いた行（人だけが足す。エージェントは行を消すだけ）
"""
import os
import re
import sys
from html.parser import HTMLParser

RULE = "COMMON-020"
REF = ".github/skills/base-screen-mock/SKILL.md・画面共通設計書 D-02010/D-02017"
SKIP_INPUT = {"hidden", "submit", "button", "reset", "image"}
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
LENGTH = re.compile(r"(?<![\w-])(?:\d*\.)?\d+(px|rem|em|pt)\b")


def targets(root):
    dirs = [("src/main/resources/templates", (".html",)), ("src/main/resources/static", (".html", ".css")),
            ("docs/design/mock", (".html", ".css"))]
    for d, exts in dirs:
        base = os.path.join(root, d)
        for dp, _, files in os.walk(base):
            for f in sorted(files):
                if f.endswith(exts) and f != "tokens.css":
                    yield os.path.relpath(os.path.join(dp, f), root)


def allowed(root):
    p = os.path.join(root, "harness", "ui-allow.txt")
    out = set()
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            s = line.split("#", 1)[0].strip() if not line.lstrip().startswith("#") else ""
            if not s:
                continue
            path = s.split()[0]
            if re.search(r"#\d+", line) or "受け入れる:" in line:
                out.add(path)
    return out


def css_errors(text, where, start_line=1):
    errs = []
    for i, line in enumerate(text.split("\n"), start_line):
        code = re.sub(r"/\*.*?\*/", "", line)
        if code.strip().startswith("@media") or "var(" in code and not COLOR.search(code.replace("var(", "")) and not LENGTH.search(re.sub(r"var\([^)]*\)", "", code)):
            continue
        body = re.sub(r"var\([^)]*\)", "", code)
        if COLOR.search(body):
            errs.append((f"{where}:{i}", f"色を直接書いている: {line.strip()[:80]}"))
        elif LENGTH.search(body):
            errs.append((f"{where}:{i}", f"寸法を直接書いている: {line.strip()[:80]}"))
    return errs


class Page(HTMLParser):
    def __init__(self, where):
        super().__init__(convert_charrefs=True)
        self.where, self.errs = where, []
        self.label_for, self.inputs, self.label_depth = set(), [], 0
        self.button = None
        self.style_start = None
        self.style_text = []

    def pos(self):
        return f"{self.where}:{self.getpos()[0]}"

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "style" in a and a["style"] is not None:
            self.errs.append((self.pos(), f"style 属性で見た目を直接書いている: <{tag} style=\"{a['style'][:40]}\">"))
        for k in ("bgcolor", "color"):
            if k in a and tag != "input":
                self.errs.append((self.pos(), f"{k} 属性で色を直接書いている: <{tag}>"))
        if tag == "html" and not (a.get("lang") or a.get("th:lang")):
            self.errs.append((self.pos(), "<html> に lang がない"))
        if tag == "img" and "alt" not in a and "th:alt" not in a:
            self.errs.append((self.pos(), "<img> に alt がない（飾りなら alt=\"\"）"))
        if tag == "label":
            self.label_depth += 1
            f = a.get("for") or a.get("th:for")
            if f:
                self.label_for.add(f)
        if tag in ("input", "select", "textarea"):
            t = (a.get("type") or "text").lower()
            if tag != "input" or t not in SKIP_INPUT:
                named = self.label_depth > 0 or any(k in a for k in ("aria-label", "aria-labelledby", "title", "th:aria-label", "th:title"))
                if "th:id" in a:
                    named = True
                self.inputs.append((self.pos(), tag, a.get("id"), named))
        if tag == "button":
            self.button = [self.pos(), bool(a.get("aria-label") or a.get("th:aria-label") or a.get("th:text")), ""]
        if tag == "style":
            self.style_start = self.getpos()[0]

    def handle_endtag(self, tag):
        if tag == "label" and self.label_depth:
            self.label_depth -= 1
        if tag == "button" and self.button:
            if not self.button[1] and not self.button[2].strip():
                self.errs.append((self.button[0], "<button> に名前（中の文字か aria-label）がない"))
            self.button = None
        if tag == "style" and self.style_start:
            self.errs += css_errors("".join(self.style_text), self.where, self.style_start)
            self.style_start, self.style_text = None, []

    def handle_data(self, data):
        if self.button:
            self.button[2] += data
        if self.style_start:
            self.style_text.append(data)

    def finish(self):
        for where, tag, iid, named in self.inputs:
            if not named and not (iid and iid in self.label_for):
                self.errs.append((where, f"<{tag}> に名前がない（label の for・label で囲む・aria-label のどれか）"))
        return self.errs


def check(root):
    allow = allowed(root)
    errs = []
    for rel in targets(root):
        if rel in allow:
            continue
        text = open(os.path.join(root, rel), encoding="utf-8").read()
        if rel.endswith(".css"):
            errs += css_errors(text, rel)
        else:
            p = Page(rel)
            p.feed(text)
            errs += p.finish()
    return errs


def main(argv):
    root = argv[0] if argv else os.getcwd()
    errs = check(root)
    for where, what in errs:
        print(f"ERROR [{RULE}] {where}\n  内容: {what}\n"
              f"  理由: 色・寸法はデザインシステムのトークンで書き、画面は誰でも使えるようにする（直書きとアクセシビリティの抜けは故障）\n"
              f"  修正: docs/design-system/ の部品のクラスとトークン（var(--…)）を使う。名前のない入力欄・ボタン・画像に名前を付ける。"
              f"直せない理由があれば、人が harness/ui-allow.txt に「パス #issue」を足す\n  参照: {REF}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
