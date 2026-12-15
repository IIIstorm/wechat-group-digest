# 微信群聊日报 · 可复制提示词

## 获取和安装技能（一次性）

- GitHub：<https://github.com/IIIstorm/wechat-group-digest>

```powershell
git clone https://github.com/IIIstorm/wechat-group-digest.git "$env:USERPROFILE\.agents\skills\wechat-group-digest"
```

或者把 `wechat-group-digest` 文件夹解压到 `%USERPROFILE%\.agents\skills\`，确认存在 `%USERPROFILE%\.agents\skills\wechat-group-digest\SKILL.md`。完成后刷新或重启 DSH。

**也可以直接发给 DSH 安装：**

```text
请把 https://github.com/IIIstorm/wechat-group-digest 安装为 DSH Skill，位置 ~/.agents/skills/wechat-group-digest（Windows 为 %USERPROFILE%\.agents\skills\wechat-group-digest），确认 SKILL.md 存在；完成后告诉我如何刷新 DSH。
```

> 技能本身不含密钥；配置保存在你自己的 `%USERPROFILE%\.wechat-digest\`。首次开通需要你配合一次微信重新登录，以及填写邮箱 SMTP 授权码。

## 首次开通（一句话）

> 用 wechat-group-digest 技能，帮我开通微信群聊日报：每天 08:40 汇总电脑微信里「群A」「群B」的聊天，每群生成一张趣味 PNG（附 PDF/MD，挑 1–2 个话题深入分析并给 AI 意见），发到我的邮箱 me@example.com；微信重新登录和邮箱授权码我会配合。

把「群A」「群B」、时间、邮箱换成你的；其他邮箱也可以，把 `config.json` 的 SMTP 信息换成对应服务商的即可。

## 手动生成一次

> 用 wechat-group-digest 技能，把「群A」「群B」从 2026-12-14 00:00 到现在的聊天生成每群一张趣味 PNG（附 PDF/MD，挑 1–2 个话题深入分析并给 AI 意见），发到我的邮箱。

> 用 wechat-group-digest 技能，把昨天的群聊日报补发一份到我的邮箱。

## DSH 定时任务的 prompt（技能会自己创建；想改时用）

> 请使用 wechat-group-digest 技能执行今天的微信群聊日报：按技能里的「每日执行流程」操作，汇总昨天 00:00 至现在的配置群聊天；每群生成一份趣味日报，挑 1–2 个有价值/有意义/有意思的话题深入分析并给出 AI 意见，渲染成 PNG（附 PDF/MD）并通过 SMTP 发送到邮箱，最后简短汇报。

## 管理类

> 用 wechat-group-digest 技能，把日报群改成「群A」「群B」「群C」，推送时间改成每天 09:00。

> 用 wechat-group-digest 技能检查配置，诊断为什么今天的群聊日报没发出来。

> 用 wechat-group-digest 技能，把日报群名单发我看一下。

> 用 wechat-group-digest 技能，生成今天的群聊日报，重点挑「AI 工具」相关的话题深入分析并给出 AI 意见，然后发到我的邮箱。

## 说明

- 默认每个群单独一份日报、一张 PNG（另附 PDF + Markdown）；所有群合并在一封邮件里。
- 每群会挑 1–2 个值得展开的话题做深度分析，并在话题末尾给出「🤖 AI 意见」；如果没有值得展开的话题就不硬凑。
- 每天 08:40 的报告覆盖「昨天 00:00 至发送时」（可改成别的窗口，例如只采当天）。
- 定时任务需要 DSH 运行、电脑微信保持登录。
- 本技能只读取你自己电脑上微信 4.x 的数据；摘要时选中的聊天文本会交给当前 DSH 模型服务用于总结。
