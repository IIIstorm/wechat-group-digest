# -*- coding: utf-8 -*-
"""微信群聊日报：趣味风格 PNG/PDF 渲染器。

用法：python render_fun.py <markdown文件> [--display 群名] [--date 2026-12-15]
输出：与 markdown 同名的 .png、.pdf、.html。
依赖：本机 Microsoft Edge + Python 包 playwright（无需联网）。
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
from pathlib import Path

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>群聊日报</title>
<style>
  * { box-sizing: border-box; }
  html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  body {
    margin: 0; padding: 0; color: #111827;
    background-color: #fff3c4;
    background-image:
      radial-gradient(circle at 10% 6%, rgba(255,110,170,0.38), transparent 22%),
      radial-gradient(circle at 92% 10%, rgba(96,165,250,0.34), transparent 24%),
      radial-gradient(circle at 50% 98%, rgba(167,139,250,0.28), transparent 30%),
      radial-gradient(rgba(17,24,39,0.10) 1.5px, transparent 1.5px);
    background-size: auto, auto, auto, 24px 24px;
    font-family: "Microsoft YaHei","PingFang SC","Segoe UI",Arial,sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .stage { max-width: 840px; margin: 0 auto; padding: 34px 24px 44px; }
  .card {
    position: relative; background: #fffdf7;
    border: 3px solid #111827; border-radius: 28px;
    padding: 46px 44px 28px;
    box-shadow: 10px 10px 0 #111827, 0 24px 50px rgba(15,23,42,0.16);
  }
  .ribbon {
    position: absolute; top: -20px; left: 36px;
    background: #111827; color: #fff; border-radius: 999px;
    padding: 9px 20px; font-family: Consolas,Menlo,monospace;
    font-size: 12px; font-weight: 700; letter-spacing: 0.16em;
    transform: rotate(-2deg); box-shadow: 4px 4px 0 #f472b6;
  }
  .sticker { position: absolute; right: 26px; top: 18px; font-size: 34px; transform: rotate(10deg); }
  .hero {
    display: flex; align-items: flex-end; justify-content: space-between;
    gap: 16px; flex-wrap: wrap;
    border-bottom: 3px dashed #111827; padding-bottom: 16px;
  }
  .hero-name { font-size: 30px; font-weight: 900; line-height: 1.32; letter-spacing: 0.01em; }
  .hero-name .hl { background: linear-gradient(180deg, transparent 60%, #ffe066 60%); padding: 0 3px; }
  .hero-date {
    font-family: Consolas,Menlo,monospace; font-size: 13px; font-weight: 700;
    background: #111827; color: #fff; padding: 7px 13px; border-radius: 12px;
    box-shadow: 3px 3px 0 #60a5fa; white-space: nowrap;
  }
  .content { padding-top: 6px; }
  .content h2 { font-size: 22px; font-weight: 900; margin: 22px 0 8px; }
  .content h3 {
    display: inline-block; margin: 30px 0 8px; padding: 6px 15px;
    font-size: 19px; font-weight: 800; color: #111827;
    background: linear-gradient(90deg, #ffd6e8, #ffeaa7);
    border: 2px solid #111827; border-radius: 12px;
    box-shadow: 3px 3px 0 #111827;
  }
  .content h4 { margin: 18px 0 6px; font-size: 16px; font-weight: 800; color: #374151; }
  .content p { margin: 8px 0; font-size: 15.5px; line-height: 1.9; color: #1f2937; }
  .content ul { list-style: none; padding-left: 0; margin: 8px 0; }
  .content li {
    position: relative; margin: 9px 0; padding-left: 24px;
    font-size: 15.5px; line-height: 1.85; color: #1f2937;
  }
  .content li::before {
    content: "✦"; position: absolute; left: 0; top: 0;
    color: #ff4f8b; font-weight: 900;
  }
  .content strong { font-weight: 800; background: linear-gradient(180deg, transparent 58%, #ffe066 58%); padding: 0 2px; }
  .content a { color: #2563eb; text-decoration: none; border-bottom: 1.5px dashed #2563eb; word-break: break-all; }
  .content blockquote {
    margin: 14px 0 4px; padding: 14px 18px;
    background: #fff7cf; border: 2px dashed #111827; border-radius: 16px;
    font-size: 15.5px; line-height: 1.8; font-weight: 600; color: #111827;
  }
  .content hr { border: none; border-top: 2px dotted #9ca3af; margin: 22px 0; }
  .content li, .content blockquote { break-inside: avoid; page-break-inside: avoid; }
  .content h3, .content h4 { break-after: avoid; page-break-after: avoid; }
  .foot {
    margin-top: 30px; padding-top: 14px; border-top: 2px dotted #111827;
    color: #6b7280; font-family: Consolas,Menlo,monospace; font-size: 12px; line-height: 1.9;
  }
  @media print {
    @page { size: A4; margin: 0; }
    .stage { max-width: none; padding: 14mm 13mm 16mm; }
    .card { box-shadow: 6px 6px 0 #111827; }
  }
</style>
</head>
<body>
<div class="stage">
  <div class="card">
    <div class="sticker">✨</div>
    <div class="ribbon">群聊日报 · DAILY CHAT</div>
    <div class="hero">
      <div class="hero-name"><span class="hl">__GROUP__</span></div>
      <div class="hero-date">__DATE__</div>
    </div>
    <div class="content">
__BODY__
    </div>
    <div class="foot">由 DSH 自动生成 · 内容基于本机微信记录，仅供本人参考，请以聊天原文为准<br>群聊有料，天天见</div>
  </div>
</div>
</body>
</html>
"""


def find_edge():
    env_path = os.environ.get("WECHAT_DIGEST_EDGE")
    if env_path and os.path.isfile(env_path):
        return env_path
    for path in EDGE_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


def _inline(text):
    s = html.escape(text)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def md_to_html(md):
    lines = md.splitlines()
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx < len(lines) and lines[idx].lstrip().startswith("# "):
        lines = lines[idx + 1:]
    out = []
    in_list = False
    for raw in lines:
        line = raw.rstrip()
        m = re.match(r"^\s*[-*]\s+(.+)$", line)
        if m:
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>%s</li>" % _inline(m.group(1)))
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("### "):
            out.append("<h4>%s</h4>" % _inline(line[4:]))
        elif line.startswith("## "):
            out.append("<h3>%s</h3>" % _inline(line[3:]))
        elif line.startswith("# "):
            out.append("<h2>%s</h2>" % _inline(line[2:]))
        elif line.startswith(">"):
            content = line[1:].lstrip()
            out.append("<blockquote>%s</blockquote>" % _inline(content))
        elif line.strip() in ("---", "***"):
            out.append("<hr>")
        elif not line.strip():
            continue
        else:
            out.append("<p>%s</p>" % _inline(line))
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def build_html(md, display, date_str):
    body = md_to_html(md)
    return (
        HTML_TEMPLATE
        .replace("__GROUP__", html.escape(display))
        .replace("__DATE__", html.escape(date_str))
        .replace("__BODY__", body)
    )


def render_group(md_path, display, date_str):
    md_path = os.path.abspath(md_path)
    if not os.path.isfile(md_path):
        raise FileNotFoundError(md_path)
    base = os.path.splitext(md_path)[0]
    png_path = base + ".png"
    pdf_path = base + ".pdf"
    html_path = base + ".html"
    with open(md_path, "r", encoding="utf-8-sig") as f:
        md = f.read()
    html_text = build_html(md, display, date_str)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_text)

    edge = find_edge()
    if not edge:
        raise RuntimeError("找不到 Microsoft Edge（可用环境变量 WECHAT_DIGEST_EDGE 指定路径）")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=edge, headless=True)
        try:
            page = browser.new_page(viewport={"width": 840, "height": 600}, device_scale_factor=2)
            page.goto(Path(html_path).resolve().as_uri(), wait_until="load")
            page.wait_for_timeout(250)
            page.screenshot(path=png_path, full_page=True)
            page.pdf(
                path=pdf_path,
                format="A4",
                print_background=True,
                margin={"top": "0mm", "bottom": "0mm", "left": "0mm", "right": "0mm"},
            )
        finally:
            browser.close()
    return {"md": md_path, "png": png_path, "pdf": pdf_path, "html": html_path}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("md_path")
    parser.add_argument("--display", default="")
    parser.add_argument("--date", default=datetime.datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()
    display = args.display
    if not display:
        try:
            with open(args.md_path, encoding="utf-8-sig") as f:
                for line in f:
                    if line.startswith("# "):
                        display = line[2:].strip()
                        for suffix in (" · 群聊日报", "·群聊日报", "群聊日报"):
                            if display.endswith(suffix):
                                display = display[: -len(suffix)].strip()
                        break
        except OSError:
            pass
        display = display or os.path.splitext(os.path.basename(args.md_path))[0]
    try:
        result = render_group(args.md_path, display, args.date)
    except Exception as exc:
        print("ERROR: 渲染失败：%s" % exc, file=sys.stderr)
        sys.exit(3)
    print(json.dumps(result, ensure_ascii=False, indent=2))
