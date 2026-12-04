"""業務の判断の網（機械）。設計書の行が業務の判断を含んでいそうかを、2つの手がかりで拾う。

  1. 上流（docs/upstream）にない「数＋単位」を持ち込んでいる（例: 90日先・64文字・30分後）
  2. 人（お客様・会員・運用・担当・経理・添乗員）や、人に見えるもの（画面・表示・文言・帳票・通知）に触れている

網は候補を出すだけで、業務かどうかを決めない（文言・範囲・前提は数を含まないので、2 か AI の判定で拾う）。
使い道:
  - 技術と言い切れる見出し（業務承認=不要）の行が網に掛かる → 業務の判断が混じっていないか確かめる（Lint の警告）
  - AI が「（実装）」と言い切った行が網に掛かる → 言い切れないかもしれない（Lint の警告）
"""
import glob
import os
import re
import unicodedata

UNIT = r"(?:日前|日後|日先|日|か月|ヶ月|年|時間|分|秒|回|件|文字|桁|人|円|%|世代|本|台|バイト|KB|MB|GB|MiB|GiB|パーセンタイル)"
NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(" + UNIT + r")|(\d{1,2}:\d{2})")
# 参照（行ID・画面ID など）の中の数字は拾わない
REF = re.compile(r"S-\d{2}-\d{3}(?:/D-\d{5}(?:/\d+)?)?|D-\d{5}(?:/\d+)?|\[\d+\]|[A-Z]-\d{5}|IF-\d+|R-\d+|SC-\d+|J\d{3}|上流0\d")
PEOPLE = re.compile(r"お客様|会員|利用者|運用担当|運用|担当者|予約担当|経理|添乗員|画面|表示|文言|メッセージ|帳票|通知|知らせ|メール|手順")


def norm(s):
    return unicodedata.normalize("NFKC", s).replace(",", "")


def upstream_text(root):
    return norm("".join(open(p, encoding="utf-8").read() for p in sorted(glob.glob(os.path.join(root, "docs", "upstream", "*.md")))))


def new_values(text, upstream):
    """上流にない「数＋単位」（重複なし・出てきた順）"""
    body = norm(REF.sub(" ", text))
    out = []
    for m in NUM.finditer(body):
        tok = m.group(0).replace(" ", "")
        if tok not in upstream and tok not in out:
            out.append(tok)
    return out


def people(text):
    """人や人に見えるものに触れる言葉（重複なし）"""
    out = []
    for m in PEOPLE.finditer(text):
        if m.group(0) not in out:
            out.append(m.group(0))
    return out


def hits(text, upstream):
    """網に掛かった理由の文。掛からなければ空"""
    why = []
    v = new_values(text, upstream)
    if v:
        why.append("上流にない値（" + "・".join(v) + "）")
    p = people(text)
    if p:
        why.append("人・見えるものに触れる（" + "・".join(p[:4]) + "）")
    return "、".join(why)
