# 分发台 · Social Publisher

Windows 本地单人多平台发布中心。提供仅监听本机回环地址（`127.0.0.1:19276`）的网页工作台、命令行入口与项目级 [Codex Skill](.agents/skills/social-publish/SKILL.md)，用于统一管理视频、图文笔记和文章的平台适配、本地预检、人工确认与提交回执。

[快速部署](#快速部署) · [日常操作](#日常操作) · [Codex 协作](#codex-协作) · [测试与检查](#测试与检查) · [第三方声明](THIRD_PARTY_NOTICES.md) · [许可证 MITNC-1.0](LICENSE)

> **运行边界**：仅监听 `127.0.0.1:19276`，无开机自启、无定时自动发布。所有投稿或存草稿均需先通过预检生成 15 分钟有效的内存确认单，经用户显式确认后再顺序执行。本仓库不包含任何个人账号会话、浏览器配置或第三方运行目录。

## 支持平台与行为

| 作品类型 | 支持平台 | 底层通道 | 默认提交行为 |
| --- | --- | --- | --- |
| 视频（`video`） | 抖音、小红书、B 站、快手、微信视频号 | `social-auto-upload`（独立 CLI） | 直接提交至平台（可能立即公开）；B 站需指定数字分区 `tid`、简介与标签 |
| 图文笔记（`note`） | 抖音、小红书、快手 | `social-auto-upload`（独立 CLI） | 直接提交至平台（可能立即公开），支持 1–50 张本地图片 |
| 文章（`article`） | 微信公众号、知乎、掘金、CSDN、B 站专栏 | `WeChatSync`（CLI + 专用浏览器扩展） | **一律仅同步至平台草稿箱**，正式发布需在各平台后台操作 |

未将上游私有适配器列入可用平台列表。

## 快速部署

以下命令面向 **Windows PowerShell**，已验证环境为 **Python 3.12**、**Node.js 24**、**pnpm 10** 与 **Git**。本仓库不打包第三方依赖，首次部署需在仓库根目录完成以下准备：

### 1. 克隆仓库

```powershell
git clone https://github.com/XL-He/app-social-publisher.git
Set-Location app-social-publisher
```

### 2. 部署视频与图文通道（`vendor/sau` + `.venv` + `browsers`）

```powershell
git clone https://github.com/dreammis/social-auto-upload.git vendor/sau
git -C vendor/sau checkout ea113097bd14956975129f0008ecccd221d02218
Copy-Item vendor\sau\conf.example.py vendor\sau\conf.py
```

按需将 `vendor\sau\conf.py` 中的 `LOCAL_CHROME_HEADLESS` 与 `DEBUG_MODE` 设为 `False`。随后创建隔离虚拟环境并安装项目内浏览器：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\vendor\sau
$env:PLAYWRIGHT_BROWSERS_PATH = (Resolve-Path .).Path + '\browsers'
.\.venv\Scripts\python.exe -m patchright install chromium
```

- 已验证组合为 `Patchright 1.58.2` 与 `Chrome for Testing 145`（构建号 `1208`）。如升级浏览器构建号，请同步核对 `engine.py` 中的 `CHROME` 路径。
- 如需 B 站视频投稿，请按 `social-auto-upload` 上游说明将 `biliup-cli`（已验证 `1.3.8`，核对官方发布页 SHA-256）放入 `data\home\.social-auto-upload\tools\biliup\windows-x86_64\`。

### 3. 部署文章通道（`vendor/ws`）

```powershell
git clone https://github.com/wechatsync/Wechatsync.git vendor/ws
git -C vendor/ws checkout 50f6f6b5aea2a4aa90dd4ca0a555f2b73c79bb82
Push-Location vendor\ws
pnpm install --frozen-lockfile
pnpm --filter @wechatsync/mcp-server build
pnpm --filter @wechatsync/cli build
pnpm --filter @wechatsync/extension build
Pop-Location
```

构建时默认未配置 GA 环境变量。文章通道使用项目内独立浏览器配置目录（`data/article-browser`）与 `WECHATSYNC_CONFIG_DIR`（`data/ws`），本地桥接按需运行在 `127.0.0.1` 的 `9527`、`9528` 端口。

### 4. 启动与停止

- **启动界面**：双击 [launch.cmd](launch.cmd) 或运行 `.\.venv\Scripts\python.exe -B manager.py open`，浏览器会打开 `http://127.0.0.1:19276/`。
- **停止服务**：运行 `.\.venv\Scripts\python.exe manager.py stop`（不会关闭已打开的文章专用浏览器）。

## 日常操作

1. **账号管理**：视频、图文使用按平台保存的本地别名。B 站需在单独弹出的终端窗口完成验证，其余平台在官方登录页操作；会话过期时可分配新别名。文章需在专用浏览器登录各平台后台并保持窗口开启，再在分发台点击「检查」，单次检查一小时内有效；连接失败时先打开专用浏览器等待扩展重连，必要时点击「重新配对扩展」。
2. **选择素材**：支持视频、图文笔记（多图每行一个绝对路径）或 Markdown / HTML 文章。文章仅使用可信原稿，预检会校验并跟踪文内引用的本地图片。「保存到本机」仅记录本地编辑草稿与素材路径，不复制原文件。
3. **预检与确认**：勾选目标平台并填写共用文案，可展开各目标单独覆盖标题、正文或标签。点击「预检并确认」核对路径、账号、文案、引用图片和提交动作。上传按顺序逐平台执行；关闭网页不会取消已提交任务，「跳过剩余平台」仅影响尚未开始的目标。
4. **人工复核**：若平台需要特殊声明、授权、定时或审核设置，请改用平台创作后台处理。已提交不代表已公开；回执不明确时务必先查看平台后台，避免重复投稿。

## Codex 协作

在仓库根目录启动的新会话中可使用 `$social-publish`（例如：“根据这个标题推荐平台，准备两版文案，打开确认页，不上传”）。日常通过网页操作无需模型参与。CLI 会按需拉起本机服务：

```powershell
.\.venv\Scripts\python.exe -X utf8 manager.py status
.\.venv\Scripts\python.exe -X utf8 manager.py plan work\plan.json --open
.\.venv\Scripts\python.exe -X utf8 manager.py history
```

- `plan` 仅执行本地预检并生成确认单；确认单仅存放在服务内存中，15 分钟后自动过期，重启服务后亦失效。
- 同名检测基于本机最近 150 条任务记录；如服务异常中断，重启后会将未完成任务标记为待核实，不会自动重发。
- 完整的操作授权边界与提交参数见 [.agents/skills/social-publish/SKILL.md](.agents/skills/social-publish/SKILL.md)。

## 项目结构

| 路径 | 职责 |
| --- | --- |
| `engine.py` | 平台映射、素材与文内图片校验、账号状态验证、上游 CLI 拼装与提交回执 |
| `manager.py` | 本机回环 HTTP 服务、CLI、会话校验、确认单生命周期、串行队列与历史记录 |
| `picker.py` | Windows 本机系统文件选择弹窗封装（Tkinter） |
| `pair.mjs` | 调用本地 `WeChatSync` 配对导出完成专用浏览器扩展配对 |
| `launch.cmd` | Windows 一键启动器（基于脚本所在目录 `%~dp0`） |
| `web/` | 零外部前端依赖的本机静态资源（`index.html`、`main.js`、`style.css`、`mark.svg`） |
| `.agents/skills/social-publish/` | Codex 项目级 Skill 定义与界面元数据 |
| `tests/` | 离线单元测试（`test_unit.py`）与本机部署验收测试（`test_flow.py`、`ui.py`、`handoff.py`、`reconnect.py`） |

## 测试与检查

### 1. 无外部依赖离线单测与语法检查（CI 自动运行）

不依赖 `vendor/`、`.venv/` 或浏览器即可运行，验证输入校验、路径隔离、文章图片变更检测、确认单过期/重放保护、CSRF / Host / Origin 防护及中断恢复：

```powershell
python -B -X utf8 -m unittest tests\test_unit.py -v
python -m py_compile engine.py manager.py picker.py tests\test_unit.py tests\test_flow.py tests\ui.py tests\handoff.py tests\reconnect.py
node --check web\main.js
node --check pair.mjs
```

### 2. 本机完整部署验收测试

在已完成 `vendor/`、`.venv/`、`browsers/` 部署且**尚未登录个人账号**的本机验收环境中运行（不访问真实投稿入口；`reconnect.py` 仅用于初装空白配置且需先关闭专用浏览器）：

```powershell
.\.venv\Scripts\python.exe manager.py status
.\.venv\Scripts\python.exe tests\test_flow.py
.\.venv\Scripts\python.exe tests\ui.py
.\.venv\Scripts\python.exe tests\handoff.py
.\.venv\Scripts\python.exe tests\reconnect.py
```

- **已覆盖**：媒体 CLI 真实参数解析、5 个文章平台 CLI dry-run、文内图片篡改拦截、错误账号绑定拦截、跨站请求拒绝、模拟批量执行与防重放、多视口 UI 布局（368 / 760 / 1024 / 1440 px）及 CLI 到浏览器确认单交接。
- **未覆盖（需人工实测）**：真实扫码登录、各平台线上页面改版、真实素材上传、平台审核与公开发表结果。

## 安全、隐私与许可

- **仅限本机回环**：服务绑定 `127.0.0.1:19276`，校验 `Host`、`Origin`、`X-Publisher` 会话令牌与 `Content-Type`，响应携带严格 CSP 与 `no-store`，并禁止选择浏览器配置与 Cookie 目录内的文件。**切勿将本机服务端口映射到局域网或公网。**
- **本地敏感目录**：`data/`、`vendor/sau/cookies/`、`vendor/sau/logs/` 与 `work/` 包含登录会话、配对令牌、浏览器配置、草稿与日志，均已列入 `.gitignore`。请勿上传、打包或分享这些目录，亦勿公开日志、二维码与会话文件。
- **开源许可**：本仓库原创代码、文档与配置采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）。第三方依赖的来源与各自许可详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
