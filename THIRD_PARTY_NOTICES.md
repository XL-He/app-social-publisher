# 第三方组件与许可声明

本仓库仅包含分发台原创源码、前端静态资源、测试脚本与项目级 Skill，不打包、不随仓库分发任何第三方源码、二进制可执行文件、浏览器构建包或运行期依赖。第三方组件需在部署时由用户自行获取并构建，其授权条款独立于本仓库的 [MITNC-1.0](LICENSE) 许可证。

## 1. social-auto-upload

- **上游仓库**：[dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)
- **已验证提交**：`ea113097bd14956975129f0008ecccd221d02218`
- **许可证**：MIT License（Copyright (c) 2023 dreammis）
- **集成方式**：部署在本地 `vendor/sau/`（已由 `.gitignore` 忽略）并安装至项目 `.venv/`，`engine.py` 通过独立 CLI 子进程调用 `sau_cli`。

## 2. WeChatSync

- **上游仓库**：[wechatsync/Wechatsync](https://github.com/wechatsync/Wechatsync)
- **已验证提交**：`50f6f6b5aea2a4aa90dd4ca0a555f2b73c79bb82`
- **许可证**：上游仓库根目录为 GNU General Public License v3.0（GPL-3.0）；其子包 `@wechatsync/cli`（1.2.1）与 `@wechatsync/mcp-server`（1.2.1）在各自 `package.json` 中声明为 MIT，`@wechatsync/extension`（2.0.11）为仓库内浏览器扩展。
- **集成方式**：部署并构建在本地 `vendor/ws/`（已由 `.gitignore` 忽略）。`engine.py` 通过子进程调用 `vendor/ws/packages/cli/dist/index.js`，`pair.mjs` 通过 ESM 导入本地 `vendor/ws/packages/mcp-server/dist/exports.js` 执行本机配对。
- **合规提示**：本仓库未包含或再分发 WeChatSync 源码或构建产物；如你自行打包或再分发包含 WeChatSync 的组合产物，请遵守上游 GPL-3.0 及各子包的许可义务。第三方扩展本身的远程配置与更新逻辑受其上游实现约束。

## 3. Patchright 与 Chrome for Testing

- **组件**：Patchright（1.58.2）、Chrome for Testing（145.0.7632.6 / Playwright 构建号 1208）及配套 Headless Shell。
- **集成方式**：按需下载至本地 `.venv/` 与 `browsers/`（均已由 `.gitignore` 忽略），各自适用 Apache-2.0 / Chromium 及相关开源许可。

## 4. biliup-cli

- **组件**：`biliup-cli`（已验证版本 1.3.8，Windows `x86_64`），仅在启用 B 站视频投稿时使用。
- **集成方式**：存放于隔离的本地目录 `data/home/.social-auto-upload/tools/biliup/`（已由 `.gitignore` 忽略），不随仓库分发，适用其上游开源许可。
