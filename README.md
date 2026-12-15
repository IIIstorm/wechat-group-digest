# wechat-group-digest

**微信群聊日报 · 每群一张趣味 PNG，附深度话题与 AI 意见，定时发到你的邮箱。**  
一个 DeepSeek Harness（DSH）Skill。

把电脑上 Windows 微信 4.x 的选定群聊，按群整理成「趣味播报风」日报：每个群单独一张 PNG（另附 PDF、Markdown），通过 SMTP 发送到你的邮箱，并可通过 DSH 每天自动执行。每群还会从聊天里挑 1–2 个值得展开的话题，做简短深度分析并给出 AI 意见。

> 非腾讯、非 DeepSeek 官方项目。仅限在你自己的设备、自己的微信账号、你有权访问的数据上使用。使用前请阅读[隐私与风险](#隐私与风险)。

![示例日报](docs/preview.png)

> 上图为示例数据（虚构群聊），不是真实聊天内容。

## 一键安装（复制即可）

### 复制给 DSH

```text
请把 https://github.com/IIIstorm/wechat-group-digest 安装为 DSH Skill，位置 ~/.agents/skills/wechat-group-digest（Windows 为 %USERPROFILE%\.agents\skills\wechat-group-digest），确认 SKILL.md 存在；完成后告诉我如何刷新 DSH。
```

### 自己在 PowerShell 里复制运行

```powershell
$skills = "$env:USERPROFILE\.agents\skills"
$dest = "$skills\wechat-group-digest"
New-Item -ItemType Directory -Force $skills | Out-Null
if (Test-Path "$dest\.git") { git -C $dest pull --ff-only }
elseif (Test-Path $dest) { Write-Host "目录已存在但不是 Git 仓库：$dest，请先移走或删除" }
else { git clone https://github.com/IIIstorm/wechat-group-digest.git $dest }
```

安装（或更新）后**重启/刷新 DSH**，再按下面的[安装后开通](#安装后开通)发送开通提示词。重复运行上面的命令即可更新技能。

**没有 Git？** 在 GitHub 页面点 **Code → Download ZIP**，下载 [main.zip](https://github.com/IIIstorm/wechat-group-digest/archive/refs/heads/main.zip)，解压后把 `wechat-group-digest-main` 重命名为 `wechat-group-digest`，放到 `%USERPROFILE%\.agents\skills\`，确保存在 `%USERPROFILE%\.agents\skills\wechat-group-digest\SKILL.md`，然后重启/刷新 DSH。

## 功能

- **每群一份**：不把多个群混在一起；每个群单独出日报、单独一张 PNG。
- **深度话题 + AI 意见**：每群挑 1–2 个有价值、有意义或有意思的话题，做简短深度分析，并用一个单独的「🤖 AI 意见」给出明确、可执行的判断或建议。
- **趣味贴纸风**：奶油黄背景 + 粗黑描边卡片 + 荧光笔高亮 + 群名大标题；正文也采用轻松有趣的播报语气。
- **三种格式**：每群一张 PNG（1680px 宽，适合手机看/转发）+ A4 PDF + Markdown 原稿。
- **一封邮件**：所有群的 PNG/PDF/MD 作为附件，合并在一封邮件中发送。
- **默认时间窗**：每天 08:40 汇总「昨天 00:00 至发送时」；也支持手动补发任意区间。
- **自动定时**：技能首次开通时会创建 DSH 计划任务，每天自动执行。
- **本机处理**：微信数据库读取、解密镜像、原始摘录都在本机；密钥不会显示在聊天或日志里。

## 它怎么工作

```text
本机微信 4.x 加密数据库
   │  wechat-decrypt（Frida 抓取数据库密钥 → 生成只读明文镜像 → query.py 查询）
   ▼
collect.py（刷新镜像；读取指定群「昨天 00:00 → 现在」）
   │  输出 raw/<日期>/<slug>.txt + manifest.json
   ▼
DSH 模型（每个群写一份趣味日报 Markdown；挑 1–2 个话题深挖，并给出 AI 意见）
   ▼
render_fun.py（Playwright + Microsoft Edge → 每群一张 PNG + PDF）
   ▼
send_groups.py（Python smtplib → SMTP）
   ▼
你的邮箱
```

本仓库只包含 Skill 的脚本与说明；`wechat-decrypt` 由首次运行时的 `bootstrap.py` 从 [WeinanHu/wechat-decrypt](https://github.com/WeinanHu/wechat-decrypt) 克隆/下载并安装到 `~/.agents/skills/wechat-decrypt`。

## 环境要求

- Windows 10 / 11（64 位）
- 电脑微信 **4.x**，且本人已登录
- Python 3.10+（用 Python 3.12 测试）
- Git（用于复制安装和更新；没有 Git 可以手动下载 ZIP）
- Microsoft Edge（用于无头渲染）
- DeepSeek Harness（用于模型总结、定时任务、触发技能）
- 网络（安装依赖、发邮件）

## 安装后开通

安装完成后重启/刷新 DSH，然后复制下面整段发给 DSH：

```text
用 wechat-group-digest 技能，帮我开通微信群聊日报：每天 08:40 汇总电脑微信里「群A」「群B」的聊天，每群生成一张趣味 PNG（附 PDF/MD，挑 1–2 个话题深入分析并给 AI 意见），发到我的邮箱 me@example.com；微信重新登录和邮箱授权码我会配合。
```

按需替换群名、时间、邮箱。

### 首次开通时你会被要求配合两件事

1. **重新登录一次微信**：技能会关闭微信，然后请你从桌面重新打开并登录，用一次性的方式获取本机数据库密钥（通过 wechat-decrypt + Frida）。之后日常运行不需要再做。
2. **填写邮箱 SMTP 信息**：把 `%USERPROFILE%\.wechat-digest\config.json` 里的 `username` / `password` / `from` / `to` 填成你的邮箱信息。163 邮箱的 `password` 必须填「客户端授权码」，不是登录密码。**不要把授权码发到聊天或写进仓库。**

技能会自动：

- 安装 wechat-decrypt 及其 Python 依赖（frida、pycryptodome、zstandard）
- 检查/安装 `playwright`
- 定位微信数据目录并在需要时建 `~\Documents\xwechat_files` 目录链接
- 创建 `~\.wechat-digest` 配置与存放目录
- 解密数据库、读取群列表、试跑生成一期日报
- 创建 DSH 每天 08:40 的计划任务

> 如果某个群在电脑微信里还没同步到本地，它会显示 `missing`，跳过并在邮件里提示；在电脑微信里打开那个群翻几条消息后，下次运行就会自动出现。

## 配置

状态目录：`~\.wechat-digest\`（可用环境变量 `WECHAT_DIGEST_HOME` 覆盖）

### `config.json`：邮箱

```json
{
  "provider": "email",
  "email": {
    "smtpUrl": "smtps://smtp.163.com:994",
    "username": "you@163.com",
    "password": "你的SMTP客户端授权码",
    "from": "you@163.com",
    "to": "you@163.com"
  }
}
```

- 163 邮箱：`smtpUrl` 用 `smtps://smtp.163.com:994`（465 会自动回退）；`password` 填「客户端授权码」。
- 其他邮箱：填对应服务商的 SMTP 配置。
- 不要把真实的 `config.json` 提交到 Git；仓库里的 `.gitignore` 已忽略它。

### `groups.json`：要汇总的群

```json
[
  { "display": "群名A", "slug": "群A", "wxid": "" },
  { "display": "群名B", "slug": "群B", "wxid": "" }
]
```

- `display`：群里显示的完整群名。
- `slug`：用于文件名/附件名（例如 `群A`）。
- `wxid`：可留空，`collect.py` 会按 `display` 在本机群列表里自动匹配。

### 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `WECHAT_DIGEST_HOME` | `~\.wechat-digest` | 状态目录（配置、原始记录、报告） |
| `WECHAT_DECRYPT_DIR` | `~\.agents\skills\wechat-decrypt` | wechat-decrypt 工具目录 |
| `WECHAT_DIGEST_EDGE` | 自动查找 Edge | Edge 可执行文件路径 |
| `WECHAT_FILES_DIR` | 自动查找 | 微信 `xwechat_files` 目录（只用于 bootstrap 定位） |

## 常用命令

在 DSH 里运行（PowerShell）：

```powershell
$skill = "$env:USERPROFILE\.agents\skills\wechat-group-digest"

# 环境检查 / 安装读取工具
python "$skill\scripts\bootstrap.py"

# 采集昨天 00:00 至现在的消息
python "$skill\scripts\collect.py" --since-yesterday

# 补发任意区间（报告日期 / 起始日期）
python "$skill\scripts\collect.py" --date 2026-12-15 --start 2026-12-14

# 渲染并发送某天的日报（--dry-run 只渲染）
python "$skill\scripts\send_groups.py" --date 2026-12-15

# 只渲染某一个群
python "$skill\scripts\render_fun.py" "$env:USERPROFILE\.wechat-digest\archive\2026-12-15\群A.md" --display "群名A" --date 2026-12-15
```

发送日报前，需要由 Agent 按 `SKILL.md` 的「日报 Markdown 规范」为每个群写 `~\.wechat-digest\archive\<日期>\<slug>.md`。

## 更多提示词

见 [PROMPTS.md](PROMPTS.md)：首次开通、手动生成、改群/时间、诊断等一句话提示词都在里面。

```
用 wechat-group-digest 技能，把「群A」「群B」从昨天到现在的聊天做成每群一张趣味 PNG（附 PDF/MD，挑 1–2 个话题深入分析并给 AI 意见），发到我的邮箱。
```

## 目录结构

```text
wechat-group-digest/
├── SKILL.md               # Agent 技能主文档
├── PROMPTS.md             # 一句话提示词
├── README.md              # 本文件
├── LICENSE
├── config.example.json
├── groups.example.json
├── scripts/
│   ├── bootstrap.py       # 安装依赖、定位数据、初始化状态目录
│   ├── collect.py         # 刷新镜像、采集指定群消息
│   ├── render_fun.py      # 趣味风格 PNG/PDF 渲染
│   └── send_groups.py     # 渲染并打包发送邮件
├── examples/
│   └── sample-digest.md   # 虚构示例（不含真实聊天）
└── docs/
    └── preview.png        # 示例版式
```

## 隐私与风险

**必须先读：**

- **仅限本人数据**：本技能只应在你自己的设备、你自己登录的微信账号、你有权访问的数据上使用。不要用它读取他人设备/账号或无权访问的聊天记录。
- **第三方读取工具**：本技能依赖 [wechat-decrypt](https://github.com/WeinanHu/wechat-decrypt)（第三方开源工具，使用 Frida 从本机微信进程提取数据库密钥并解密）。使用它**可能违反微信的用户协议，存在账号被限制/封禁的风险**；是否使用及后果由使用者自行承担。本项目与腾讯、微信、DeepSeek 均无关联。
- **模型处理**：摘要阶段会把选中的群聊文本发送给当前 DSH 使用的模型服务（可能是云端服务）；如果聊天内容敏感，请在 DSH 中使用本地模型，或不要汇总相关群。
- **本地敏感数据**：`~\.wechat-digest\raw\`、`~\.wechat-digest\archive\` 以及 wechat-decrypt 的解密镜像中包含聊天原文；请仅保存在自己的电脑上，不要上传、外传或提交到 Git。
- **密钥**：`key_windows.txt` 是设备级数据库密钥，保存在 wechat-decrypt 目录；**绝不要提交、打印或分享**。
- **群成员信息**：群聊含他人个人信息；采集、留存、转发或交给模型前，请确保你有合法依据并遵守你所在地区的法律（如《个人信息保护法》等）。

本仓库不包含任何密钥或真实聊天记录；示例数据为虚构内容。

## License

[MIT](LICENSE) © 2026 IIIstorm

`wechat-decrypt` 是独立的 MIT 项目，版权归其作者所有；本仓库不包含其源码，仅在安装时从上游获取。
