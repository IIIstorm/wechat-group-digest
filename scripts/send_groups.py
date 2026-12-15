# -*- coding: utf-8 -*-
"""Render and email the WeChat group daily digest.

Usage:
  python send_groups.py --date YYYY-MM-DD [--subject "邮件主题"] [--dry-run]

Data (state dir defaults to ~/.wechat-digest, override with WECHAT_DIGEST_HOME):
  groups.json
  archive/<date>/<slug>.md      (written by the agent)
  raw/<date>/manifest.json      (written by collect.py, optional)
  config.json                   (email.* SMTP config)

One email contains a PNG + PDF + Markdown attachment for every group.
"""
import argparse
import datetime
import html
import json
import os
import smtplib
import ssl
import sys
import urllib.parse
from email.message import EmailMessage
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import render_fun  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def state_dir():
    return Path(os.environ.get("WECHAT_DIGEST_HOME") or (Path.home() / ".wechat-digest")).expanduser()


def load_email_config():
    path = state_dir() / "config.json"
    if not path.is_file():
        raise RuntimeError("缺少邮箱配置：%s。请按 SKILL.md 首次开通步骤配置（可从 config.example.json 复制）。" % path)
    with open(path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    e = cfg.get("email") or {}
    username = (e.get("username") or "").strip()
    password = e.get("password") or ""
    from_addr = (e.get("from") or "").strip() or username
    to_addr = (e.get("to") or "").strip() or username
    smtp_url = (e.get("smtpUrl") or "smtps://smtp.163.com:994").strip()
    if not username or not password or "you@" in username.lower() or "在此填写" in password or "授权码" in password:
        raise RuntimeError("请先填写 %s 的 email 信息（163 的 password 是客户端授权码，不是登录密码）。" % path)
    return smtp_url, username, password, from_addr, to_addr


def first_quote(md):
    for line in md.splitlines():
        s = line.strip()
        if s.startswith(">"):
            return s.lstrip("> ").strip()
    return ""


def build_overview(date_str, items, missing, window_text):
    parts = []
    parts.append('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"></head>')
    parts.append('<body style="margin:0;padding:16px;background:#fff3c4;font-family:Microsoft YaHei,PingFang SC,Segoe UI,Arial,sans-serif;color:#111827;">')
    parts.append('<div style="max-width:720px;margin:0 auto;background:#fffdf7;border:3px solid #111827;border-radius:20px;padding:26px 28px;">')
    parts.append('<div style="font-family:Consolas,Menlo,monospace;font-size:12px;letter-spacing:0.14em;">&#9679; DAILY CHAT REPORT</div>')
    parts.append('<h2 style="margin:10px 0 4px;font-size:24px;">群聊日报 · %s</h2>' % html.escape(date_str))
    if window_text:
        parts.append('<p style="margin:4px 0;color:#6b7280;font-size:13px;">%s</p>' % html.escape(window_text))
    parts.append('<p style="color:#4b5563;font-size:14px;line-height:1.7;">今日已整理 %d 个群，每个群一张趣味 PNG（另附 PDF / Markdown），详情见附件。</p>' % len(items))
    for it in items:
        parts.append('<div style="margin-top:16px;padding:14px 16px;background:#fff7cf;border:2px dashed #111827;border-radius:14px;">')
        parts.append('<div style="font-size:17px;font-weight:800;">%s</div>' % html.escape(it["display"]))
        if it.get("quote"):
            parts.append('<div style="margin-top:6px;font-size:14px;line-height:1.75;color:#374151;">%s</div>' % html.escape(it["quote"]))
        parts.append('<div style="margin-top:8px;font-family:Consolas,monospace;font-size:11px;color:#6b7280;">附件：%s</div>' % html.escape(" · ".join(it["attachment_names"])))
        parts.append('</div>')
    if missing:
        parts.append('<p style="margin-top:18px;color:#b45309;font-size:13px;line-height:1.7;">未同步到本机、本次未汇总：%s。请先在电脑微信里打开该群，让聊天记录同步后再运行。</p>' % html.escape("、".join(missing)))
    parts.append('<p style="margin-top:20px;color:#6b7280;font-size:12px;line-height:1.8;">由 DSH 自动生成 · 群聊内容仅发送到你自己的邮箱，请勿外传。</p>')
    parts.append('</div></body></html>')
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description="渲染并发送微信群聊日报邮件")
    parser.add_argument("--date", default=datetime.datetime.now().strftime("%Y-%m-%d"))
    parser.add_argument("--subject", default="", help="自定义邮件主题（默认按日期生成）")
    parser.add_argument("--dry-run", action="store_true", help="只渲染不发送")
    args = parser.parse_args()
    date_str = args.date
    state = state_dir()

    groups_path = state / "groups.json"
    if not groups_path.is_file():
        print("ERROR: 缺少 %s" % groups_path, file=sys.stderr)
        return 2
    with open(groups_path, encoding="utf-8-sig") as f:
        data = json.load(f)
    groups = data.get("groups", []) if isinstance(data, dict) else data

    manifest = {}
    mpath = state / "raw" / date_str / "manifest.json"
    if mpath.is_file():
        with open(mpath, encoding="utf-8-sig") as f:
            manifest = json.load(f)
    missing = [g.get("display", "") for g in manifest.get("groups", []) if g.get("missing")]
    missing = [m for m in missing if m]
    window_text = ""
    if manifest.get("start_date"):
        window_text = "统计区间：%s 00:00 至 %s" % (manifest["start_date"], manifest.get("collected_at", date_str))

    archive_dir = state / "archive" / date_str
    items = []
    for g in groups:
        display = (g.get("display") or "").strip()
        slug = (g.get("slug") or display).strip()
        md_path = archive_dir / (slug + ".md")
        if not md_path.is_file():
            continue
        with open(md_path, encoding="utf-8-sig") as f:
            md_text = f.read()
        rendered = render_fun.render_group(str(md_path), display, date_str)
        base_att = "群聊日报-%s-%s" % (slug, date_str)
        names = [base_att + ".png", base_att + ".pdf", base_att + ".md"]
        send_files = [
            (rendered["png"], "image", "png", names[0]),
            (rendered["pdf"], "application", "pdf", names[1]),
            (str(md_path), "text", "markdown", names[2]),
        ]
        items.append({
            "display": display,
            "slug": slug,
            "quote": first_quote(md_text),
            "md": str(md_path),
            "png": rendered["png"],
            "pdf": rendered["pdf"],
            "attachment_names": names,
            "send_files": send_files,
        })

    if not items:
        print("ERROR: 没有找到任何群日报 Markdown（%s）。请先运行 collect.py 并为每个群生成 <slug>.md。" % archive_dir, file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "dryRun": True,
            "date": date_str,
            "window": window_text,
            "items": [
                {"display": it["display"], "slug": it["slug"], "md": it["md"], "png": it["png"], "pdf": it["pdf"]}
                for it in items
            ],
            "missing": missing,
        }, ensure_ascii=False, indent=2))
        return 0

    smtp_url, username, password, from_addr, to_addr = load_email_config()
    subject = args.subject.strip() or ("群聊日报 · %s（%d 个群）" % (date_str, len(items)))
    plain_lines = ["群聊日报 · %s" % date_str]
    if window_text:
        plain_lines.append(window_text)
    plain_lines.append("")
    for it in items:
        plain_lines.append("【%s】%s" % (it["display"], it["quote"] or ""))
    plain_lines.append("")
    plain_lines.append("详情见附件（每群一张 PNG，另附 PDF / Markdown）。")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = "群聊日报 <%s>" % from_addr
    msg["To"] = to_addr
    msg.set_content("\n".join(plain_lines))
    msg.add_alternative(build_overview(date_str, items, missing, window_text), subtype="html")
    attachment_names = []
    for it in items:
        for fpath, maintype, subtype, fname in it["send_files"]:
            with open(fpath, "rb") as fh:
                msg.add_attachment(fh.read(), maintype=maintype, subtype=subtype, filename=fname)
            attachment_names.append(fname)

    parsed = urllib.parse.urlparse(smtp_url)
    scheme = (parsed.scheme or "").lower()
    host = parsed.hostname
    port = parsed.port or (465 if scheme == "smtps" else 587)
    if scheme not in ("smtp", "smtps") or not host:
        print("ERROR: email.smtpUrl 无效：%s" % smtp_url, file=sys.stderr)
        return 2
    endpoints = []
    if host.lower() == "smtp.163.com":
        for alt_port in (994, 465):
            endpoints.append(("smtps", host, alt_port))
        configured = (scheme, host, port)
        if configured not in endpoints:
            endpoints.append(configured)
    else:
        endpoints.append((scheme, host, port))

    context = ssl.create_default_context()
    errors = []
    sent_via = None
    for ep_scheme, ep_host, ep_port in endpoints:
        try:
            if ep_scheme == "smtps":
                with smtplib.SMTP_SSL(ep_host, ep_port, timeout=25, context=context) as server:
                    server.login(username, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(ep_host, ep_port, timeout=25) as server:
                    server.ehlo()
                    server.starttls(context=context)
                    server.login(username, password)
                    server.send_message(msg)
            sent_via = "%s://%s:%s" % (ep_scheme, ep_host, ep_port)
            break
        except smtplib.SMTPAuthenticationError as exc:
            errors.append("认证失败：%s" % exc)
            break
        except Exception as exc:
            errors.append("%s://%s:%s -> %s" % (ep_scheme, ep_host, ep_port, exc))
    if not sent_via:
        print("ERROR: 邮件发送失败：%s" % " | ".join(errors), file=sys.stderr)
        return 3

    print(json.dumps({
        "ok": True,
        "subject": subject,
        "to": to_addr,
        "smtp": sent_via,
        "window": window_text,
        "attachments": attachment_names,
        "missing": missing,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(3)
