#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bootstrap the wechat-group-digest skill on Windows.

Usage:
  python bootstrap.py [--state-dir PATH] [--tool-dir PATH]

What it does (progress goes to stderr, a JSON report goes to stdout):
  - installs/checks wechat-decrypt (git clone or GitHub zip) and its minimal venv deps
  - checks/installs the Python playwright package (rendering uses the installed Edge)
  - locates the WeChat 4.x data directory and creates a directory junction at
    ~/Documents/xwechat_files when the data lives elsewhere
  - creates the state dir (~/.wechat-digest) and example config/groups files

It does NOT read chats, extract keys, or send email. After it succeeds, follow SKILL.md:
key extraction (requires the user to reopen WeChat from the desktop), email config, group config, schedule.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = "https://github.com/WeinanHu/wechat-decrypt.git"
ZIP_URL = "https://github.com/WeinanHu/wechat-decrypt/archive/refs/heads/main.zip"
DEPS = ["frida", "pycryptodome", "zstandard"]
EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
PRUNE_DIRS = {
    "windows", "program files", "program files (x86)", "programdata", "$recycle.bin",
    "appdata", "node_modules", ".git", "__pycache__", "temp", "tmp",
}


def log(message):
    print(message, file=sys.stderr, flush=True)


def run(cmd, timeout=900, cwd=None):
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except FileNotFoundError as exc:
        return 127, "", str(exc)
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def has_module(name):
    return importlib.util.find_spec(name) is not None


def find_edge():
    env = os.environ.get("WECHAT_DIGEST_EDGE")
    if env and os.path.isfile(env):
        return env
    for path in EDGE_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


def ensure_repo(tool_dir):
    marker = tool_dir / "scripts" / "windows" / "extract_raw_key.py"
    if marker.is_file():
        return "present"
    if tool_dir.exists() and any(tool_dir.iterdir()):
        return "incomplete"
    tool_dir.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("git"):
        log("克隆 wechat-decrypt ...")
        rc, out, err = run(["git", "clone", "--depth", "1", REPO, str(tool_dir)])
        if rc == 0 and marker.is_file():
            return "cloned"
        log("git clone 失败，改用 zip 下载")
    tmp = Path(tempfile.mkdtemp(prefix="wechat-decrypt-"))
    try:
        zpath = tmp / "repo.zip"
        log("下载 wechat-decrypt zip ...")
        urllib.request.urlretrieve(ZIP_URL, zpath)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        dirs = [p for p in tmp.iterdir() if p.is_dir()]
        if not dirs:
            return "download-failed"
        shutil.copytree(dirs[0], tool_dir, dirs_exist_ok=True)
        return "downloaded" if marker.is_file() else "download-incomplete"
    except Exception as exc:
        return "failed: %s" % exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ensure_venv(tool_dir):
    venv = tool_dir / ".venv"
    py = venv / "Scripts" / "python.exe"
    if not py.is_file():
        log("创建 wechat-decrypt 虚拟环境 ...")
        rc, out, err = run([sys.executable, "-m", "venv", str(venv)], timeout=300)
        if rc != 0 or not py.is_file():
            return None, "venv creation failed: " + (err or out)[-500:]
    rc, out, err = run([str(py), "-c", "import frida, Crypto, zstandard"], timeout=90)
    if rc != 0:
        log("安装 wechat-decrypt 最小依赖（frida, pycryptodome, zstandard）...")
        rc, out, err = run(
            [str(py), "-m", "pip", "install", "--disable-pip-version-check"] + DEPS,
            timeout=1200,
        )
        if rc != 0:
            return None, "pip install failed: " + (err or out)[-600:]
        rc, out, err = run([str(py), "-c", "import frida, Crypto, zstandard"], timeout=90)
        if rc != 0:
            return None, "dependency verification failed: " + (err or out)[-400:]
    return str(py), ""


def ensure_playwright():
    if has_module("playwright"):
        return True, "present"
    log("安装 playwright（渲染 PNG/PDF）...")
    rc, out, err = run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "playwright"],
        timeout=1200,
    )
    if rc != 0:
        return False, "pip install failed: " + (err or out)[-600:]
    rc, out, err = run([sys.executable, "-c", "import playwright"], timeout=60)
    return (rc == 0), ("installed" if rc == 0 else "import failed: " + (err or out)[-300:])


def has_message_db(root):
    try:
        return any(Path(root).glob("*/db_storage/message/message_0.db"))
    except OSError:
        return False


def find_wechat_data():
    env = os.environ.get("WECHAT_FILES_DIR")
    if env:
        p = Path(env).expanduser()
        if p.name.lower() != "xwechat_files" and (p / "xwechat_files").is_dir():
            p = p / "xwechat_files"
        if has_message_db(p):
            return p.resolve()
    home = Path.home()
    direct = [
        home / "Documents" / "xwechat_files",
        home / "OneDrive" / "Documents" / "xwechat_files",
        home / "OneDrive" / "xwechat_files",
        home / "Desktop" / "xwechat_files",
    ]
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        direct += [
            Path("%s:\\xwechat_files" % letter),
            Path("%s:\\wechat\\xwechat_files" % letter),
            Path("%s:\\WeChat Files\\xwechat_files" % letter),
        ]
    for p in direct:
        if has_message_db(p):
            return p.resolve()

    roots = [
        (home, 4),
        (home / "Documents", 4),
        (home / "Desktop", 4),
        (home / "OneDrive", 4),
    ]
    for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
        root = Path("%s:\\" % letter)
        if root.exists():
            roots.append((root, 3))
    seen = set()
    for root, max_depth in roots:
        try:
            key = os.path.normcase(os.path.abspath(str(root)))
        except Exception:
            continue
        if key in seen or not root.exists():
            continue
        seen.add(key)
        try:
            for dirpath, dirnames, _ in os.walk(root):
                depth = len(Path(dirpath).relative_to(root).parts)
                if depth >= max_depth:
                    dirnames[:] = []
                dirnames[:] = [d for d in dirnames if d.lower() not in PRUNE_DIRS]
                if os.path.basename(dirpath).lower() == "xwechat_files":
                    p = Path(dirpath)
                    if has_message_db(p):
                        return p.resolve()
        except OSError:
            continue
    return None


def ensure_default_link(actual):
    default = Path.home() / "Documents" / "xwechat_files"
    if actual is None:
        return False, "xwechat_files not found"
    if os.path.normcase(os.path.abspath(str(actual))) == os.path.normcase(os.path.abspath(str(default))):
        return True, "already at default path"
    if has_message_db(default):
        return True, "default path already valid"
    if default.exists():
        return False, "default path exists but has no WeChat message db"
    try:
        default.parent.mkdir(parents=True, exist_ok=True)
        log("创建目录链接 %s -> %s" % (default, actual))
        rc, out, err = run(["cmd", "/c", "mklink", "/J", str(default), str(actual)], timeout=60)
        if rc == 0 and has_message_db(default):
            return True, "junction created"
        return False, "mklink failed: " + (err or out)[-400:]
    except Exception as exc:
        return False, str(exc)


def wechat_running():
    rc, out, err = run(["tasklist", "/FO", "CSV", "/NH"], timeout=30)
    if rc != 0:
        return None
    low = out.lower()
    return ("weixin.exe" in low) or ("wechat.exe" in low)


def init_state(state, skill_dir):
    state.mkdir(parents=True, exist_ok=True)
    (state / "raw").mkdir(exist_ok=True)
    (state / "archive").mkdir(exist_ok=True)
    for src_name, dst_name in (("config.example.json", "config.json"), ("groups.example.json", "groups.json")):
        src = skill_dir / src_name
        dst = state / dst_name
        if src.is_file() and not dst.exists():
            shutil.copyfile(src, dst)


def config_ready(state):
    p = state / "config.json"
    if not p.is_file():
        return False
    try:
        with open(p, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except Exception:
        return False
    e = cfg.get("email") or {}
    username = str(e.get("username") or "").strip()
    password = str(e.get("password") or "")
    if not username or not password:
        return False
    if "you@" in username.lower():
        return False
    if "在此填写" in password or "授权码" in password:
        return False
    return True


def groups_ready(state):
    p = state / "groups.json"
    if not p.is_file():
        return False
    try:
        with open(p, encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception:
        return False
    groups = data.get("groups", []) if isinstance(data, dict) else data
    for g in groups:
        display = (g.get("display") or "").strip()
        if display and not display.startswith("示例群名"):
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Bootstrap wechat-group-digest on Windows")
    parser.add_argument("--state-dir", default="", help="状态目录（默认 ~/.wechat-digest）")
    parser.add_argument("--tool-dir", default="", help="wechat-decrypt 目录（默认 ~/.agents/skills/wechat-decrypt）")
    args = parser.parse_args()
    skill_dir = Path(__file__).resolve().parent.parent
    state = Path(args.state_dir or os.environ.get("WECHAT_DIGEST_HOME") or (Path.home() / ".wechat-digest")).expanduser()
    tool_dir = Path(args.tool_dir or os.environ.get("WECHAT_DECRYPT_DIR") or (Path.home() / ".agents" / "skills" / "wechat-decrypt")).expanduser()

    issues = []
    ok = True
    if sys.platform != "win32":
        issues.append("本技能依赖 Windows 微信 4.x 本机数据，目前只在 Windows 上受支持。")
        ok = False

    repo_status = ensure_repo(tool_dir)
    if repo_status not in ("present", "cloned", "downloaded"):
        issues.append("wechat-decrypt 安装失败：" + repo_status)
        ok = False
    venv_py, venv_err = (ensure_venv(tool_dir) if repo_status in ("present", "cloned", "downloaded") else (None, "wechat-decrypt 不可用"))
    if not venv_py:
        issues.append("wechat-decrypt 环境失败：" + venv_err)
        ok = False

    playwright_ok, playwright_status = ensure_playwright()
    if not playwright_ok:
        issues.append("playwright 不可用：" + playwright_status)
        ok = False
    edge = find_edge()
    if not edge:
        issues.append("未找到 Microsoft Edge；可安装 Edge/Chromium 或在 render_fun.py 中指定浏览器路径。")
        ok = False

    actual_data = find_wechat_data()
    link_ok, link_status = ensure_default_link(actual_data)
    if actual_data is None:
        issues.append("未找到 xwechat_files（微信 4.x 数据目录）。请让用户在电脑微信确认文件保存位置，并设置 WECHAT_FILES_DIR 后重试。")

    init_state(state, skill_dir)
    key_present = (tool_dir / "key_windows.txt").is_file()
    mirror_dir = tool_dir / "decrypted"
    mirror_present = any(mirror_dir.glob("*/db_storage/message/message_0.db")) if mirror_dir.is_dir() else False

    next_steps = []
    if actual_data is None:
        next_steps.append("定位微信 4.x 数据目录（含 xwechat_files/*/db_storage/message/message_0.db），设置 WECHAT_FILES_DIR 后重跑 bootstrap.py。")
    elif not link_ok:
        next_steps.append("把 ~/Documents/xwechat_files 链接到真实数据目录后重试（当前：%s）。" % link_status)
    if not key_present:
        next_steps.append("按 SKILL.md 第 2 步运行 extract_raw_key.py 获取数据库密钥（会关闭微信，需要用户从桌面重新打开并登录）。")
    elif not mirror_present:
        next_steps.append("运行 wechat-decrypt 的 decrypt_all.py 生成明文镜像，并用 doctor.py 诊断。")
    if not config_ready(state):
        next_steps.append("填写 %s 的 email 配置（163 填客户端授权码，不是登录密码）。" % (state / "config.json"))
    if not groups_ready(state):
        next_steps.append("用 wechat-decrypt 的 query.py list --json 查看群列表，并填写 %s 的群配置。" % (state / "groups.json"))
    next_steps.append("试跑：collect.py --since-yesterday → 写每群 Markdown → send_groups.py --dry-run → 正式发送。")
    next_steps.append("用 DSH schedule_create 创建每日定时任务（默认 08:40），prompt 让新会话使用 wechat-group-digest 技能。")

    report = {
        "ok": ok,
        "skill_dir": str(skill_dir),
        "state_dir": str(state),
        "tool_dir": str(tool_dir),
        "repo_status": repo_status,
        "venv_python": venv_py,
        "playwright": playwright_status,
        "edge": edge,
        "wechat_running": wechat_running(),
        "wechat_data_dir": str(actual_data) if actual_data else None,
        "default_data_link_ok": link_ok,
        "default_data_link": link_status,
        "key_present": key_present,
        "mirror_present": mirror_present,
        "config_path": str(state / "config.json"),
        "config_ready": config_ready(state),
        "groups_path": str(state / "groups.json"),
        "groups_ready": groups_ready(state),
        "issues": issues,
        "next_steps": next_steps,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
