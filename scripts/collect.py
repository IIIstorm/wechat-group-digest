# -*- coding: utf-8 -*-
"""Collect messages for the WeChat group daily digest.

Usage:
  python collect.py [--date YYYY-MM-DD] [--start YYYY-MM-DD | --since-yesterday]
                    [--no-refresh] [--limit N]

Outputs:
  $WECHAT_DIGEST_HOME/raw/<date>/<slug>.txt
  $WECHAT_DIGEST_HOME/raw/<date>/manifest.json
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def state_dir():
    return Path(os.environ.get("WECHAT_DIGEST_HOME") or (Path.home() / ".wechat-digest")).expanduser()


def tool_dir():
    return Path(os.environ.get("WECHAT_DECRYPT_DIR") or (Path.home() / ".agents" / "skills" / "wechat-decrypt")).expanduser()


def wechat_python():
    env = os.environ.get("WECHAT_DECRYPT_PYTHON")
    if env and os.path.isfile(env):
        return env
    p = tool_dir() / ".venv" / "Scripts" / "python.exe"
    if p.is_file():
        return str(p)
    return sys.executable


def query_script():
    return tool_dir() / "scripts" / "common" / "query.py"


def decrypt_script():
    return tool_dir() / "scripts" / "windows" / "decrypt_all.py"


def require_tool():
    missing = []
    if not query_script().is_file():
        missing.append(str(query_script()))
    if not decrypt_script().is_file():
        missing.append(str(decrypt_script()))
    if missing:
        raise SystemExit(
            "找不到 wechat-decrypt 工具（%s）。请先运行：python \"%s\"，"
            "或设置 WECHAT_DECRYPT_DIR 指向已安装的 wechat-decrypt 目录。"
            % ("; ".join(missing), Path(__file__).with_name("bootstrap.py"))
        )
    if not os.environ.get("WECHAT_DECRYPT_PYTHON") and not (tool_dir() / ".venv" / "Scripts" / "python.exe").is_file():
        raise SystemExit("wechat-decrypt 的 .venv 不存在。请先运行 scripts/bootstrap.py，或设置 WECHAT_DECRYPT_PYTHON。")
    if not Path(wechat_python()).is_file():
        raise SystemExit("找不到 wechat-decrypt 的 Python 环境。请先运行 scripts/bootstrap.py 安装依赖。")


def _env():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def refresh_mirror():
    proc = subprocess.run(
        [wechat_python(), str(decrypt_script())],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=_env(), timeout=240,
    )
    if proc.returncode != 0:
        raise RuntimeError("decrypt_all.py 失败：" + (proc.stderr or proc.stdout)[-1500:])


def run_query(args):
    proc = subprocess.run(
        [wechat_python(), str(query_script())] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=_env(), timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError("query.py 失败：" + (proc.stderr or proc.stdout)[-1500:])
    out = proc.stdout.strip()
    for i, ch in enumerate(out):
        if ch in "[{":
            out = out[i:]
            break
    return json.loads(out)


def clean_text(value):
    s = (value or "").replace("\r", " ").replace("\n", " / ").strip()
    return re.sub(r"\s+", " ", s)


def main():
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    parser = argparse.ArgumentParser(description="采集微信群聊消息（供 wechat-group-digest 技能生成日报）")
    parser.add_argument("--date", default=today_str, help="报告日期/输出目录（默认今天）")
    parser.add_argument("--start", default="", help="起始日期 YYYY-MM-DD（默认等于 --date）")
    parser.add_argument("--since-yesterday", action="store_true", help="从 --date 的前一天 00:00 开始")
    parser.add_argument("--no-refresh", action="store_true", help="不刷新解密镜像（仅复用现有明文镜像）")
    parser.add_argument("--limit", type=int, default=3000, help="每群最多读取多少条消息")
    args = parser.parse_args()

    end_date = args.date
    if args.start:
        start_date = args.start
    elif args.since_yesterday:
        start_date = (datetime.date.fromisoformat(end_date) - datetime.timedelta(days=1)).isoformat()
    else:
        start_date = end_date
    try:
        datetime.date.fromisoformat(start_date)
        datetime.date.fromisoformat(end_date)
    except ValueError as exc:
        raise SystemExit("日期格式错误：%s" % exc)
    if start_date > end_date:
        raise SystemExit("ERROR: --start 不能晚于 --date")

    days_back = (datetime.date.today() - datetime.date.fromisoformat(start_date)).days + 1
    if days_back < 1:
        days_back = 1
    collected_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    require_tool()
    groups_file = state_dir() / "groups.json"
    if not groups_file.is_file():
        raise SystemExit("缺少 %s。请先按 SKILL.md 配置要汇总的群。" % groups_file)
    with open(groups_file, encoding="utf-8-sig") as f:
        data = json.load(f)
    groups = data.get("groups", []) if isinstance(data, dict) else data
    if not groups:
        raise SystemExit("groups.json 里还没有配置任何群。")

    if not args.no_refresh:
        refresh_mirror()

    chats = run_query(["list", "--json"])
    chat_map = {}
    by_display = {}
    for c in chats:
        wxid = c.get("wxid", "")
        display = c.get("display", "")
        chat_map[wxid] = display
        if wxid.endswith("@chatroom"):
            by_display.setdefault(display, wxid)
    name_set = set(chat_map.values())

    day_dir = state_dir() / "raw" / args.date
    day_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "date": args.date, "start_date": start_date, "end_date": end_date,
        "collected_at": collected_at, "groups": [],
    }

    for g in groups:
        display = (g.get("display") or "").strip()
        slug = (g.get("slug") or display).strip()
        wxid = (g.get("wxid") or "").strip() or by_display.get(display, "")
        entry = {
            "display": display, "slug": slug, "wxid": wxid,
            "missing": False, "message_count": 0, "raw_file": "",
            "truncated": False, "error": "",
        }
        if not wxid:
            entry["missing"] = True
            manifest["groups"].append(entry)
            continue
        try:
            q = run_query(["read", wxid, "-d", str(days_back), "-n", str(args.limit), "--json"])
            chats_out = q.get("chats", [])
            messages = chats_out[0].get("messages", []) if chats_out else []
        except Exception as exc:
            entry["error"] = str(exc)[:800]
            manifest["groups"].append(entry)
            continue

        lines = []
        count = 0
        total_chars = 0
        truncated = False
        for m in messages:
            ts = str(m.get("time", ""))
            ts_date = ts[:10]
            if ts_date < start_date or ts_date > end_date:
                continue
            if m.get("is_system"):
                continue
            mtype = str(m.get("type", "") or "")
            content = clean_text(m.get("content", ""))
            if not content:
                if mtype == "文本" or not mtype:
                    continue
                content = "[%s]" % mtype
            elif mtype and mtype != "文本":
                content = "[%s] %s" % (mtype, content)

            if m.get("direction") == "[我]":
                sender = "我"
                text = content
            else:
                sender = "群友"
                text = content
                idx = text.find(": ")
                if idx > 0:
                    prefix = text[:idx]
                    rest = text[idx + 2:]
                    if prefix in chat_map:
                        sender = chat_map[prefix] or prefix
                        text = rest
                    elif prefix in name_set:
                        sender = prefix
                        text = rest
                    elif prefix.startswith("wxid_") or prefix.endswith("@chatroom"):
                        sender = chat_map.get(prefix) or "群友"
                        text = rest
                    elif re.match(r"^[^\s:：]{1,40}$", prefix):
                        sender = prefix
                        text = rest
            if total_chars + len(text) > 120000:
                truncated = True
                break
            hhmm = ts[11:16] if len(ts) >= 16 else ts
            lines.append("[%s] %s: %s" % (hhmm, sender, text))
            count += 1
            total_chars += len(text)

        raw_path = day_dir / (slug + ".txt")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write("群：%s\n报告日期：%s\n统计区间：%s 00:00 至 %s（采集）\n区间消息数：%d%s\n\n" % (
                display, args.date, start_date, collected_at, count, "（已截断）" if truncated else ""))
            if count == 0:
                f.write("（这期间暂无新消息）\n")
            else:
                f.write("\n".join(lines) + "\n")
        entry["message_count"] = count
        entry["raw_file"] = str(raw_path)
        entry["truncated"] = truncated
        manifest["groups"].append(entry)

    manifest_path = day_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
