# NodeHarbor 2.0 Alpha 1 本地交接报告

验收日期为 2026-12-01。应用、Python 包与 Windows PE 的显示版本为 `2.0.0a1`，规划 GitHub 标签为 `v2.0.0-alpha.1`。根目录程序和本地 Windows ZIP 已构建并校验。本轮验收在本地完成，GitHub 仓库、标签和发布保持原状。

## 架构与功能

| 范围 | 实现 |
| --- | --- |
| 现有业务层 | Web 界面调用现有下载、节点检测、节点库、导出事务、来源目录、回环订阅和脱敏诊断。CLI、业务协议以及存储锁实现沿用 Beta 5。 |
| 配置与兼容 | 默认跟随系统，支持石墨、纸白、深海和浅绿。加载时将旧深浅主题映射到新名称。无效窗口坐标、大小与最大化状态回退到安全默认值。Tk 兼容入口保留自己的深浅色调和设置草稿。 |
| 回环 Web 层 | WebState 适配现有服务，使用原 TaskRunner 与 TaskControl。绑定随机回环端口，校验 Host、操作请求 Origin 及会话凭据。静态资产启用 CSP、禁止缓存，并检查真实文件路径。SSE 使用 HttpOnly 严格同站 Cookie，事件与日志使用有界缓冲。 |
| 桌面宿主 | Windows 优先使用 Edge WebView2，浏览器状态使用临时 InPrivate 目录。通过 WebView2 原生消息提供文件夹和程序选择、剪贴板、GitHub 外链、系统标题栏更新和关闭确认。消息同时校验来源与会话凭据。现代宿主不可用时可回退 Tk，也支持显式 `--legacy-ui`。 |
| 工作台 | 四步引导、四张状态卡、基于现有数据的下一步操作、最近任务及三个客户端官方下载。 |
| 公开源 | 搜索和清空、状态与托管筛选、三个预设、连续失败治理、原生开关和行菜单。统一搜索支持 GitHub 及其公开仓库说明里的第三方 Cloudflare 托管订阅，支持查看候选文件、预览解析、手动添加、替换、移除与独立下载测试。新来源默认停用并自动定位。 |
| 节点库 | 搜索、协议/托管/稳定性筛选、双向排序、详情抽屉与跨轮记录。列表和详情默认不展示完整服务器，服务器或单节点 URI 通过显式复制操作取得。 |
| 订阅导出 | 三区分客户端卡片，当前客户端置顶高亮。支持生成后打开文件夹、复制路径、v2rayN 链接和按客户端指导导入。回环订阅服务可单独启停并复制对应地址。 |
| 应用设置 | 客户端核心选择、实时检查徽章与保存后的下一步引导。主题即时应用，保存主题时仅在原基线仍匹配的情况下更新草稿版本。导出目录确认后复用现有迁移事务。配置过的代理密码不会在页面初始化或任务流带回。 |
| 全局交互 | 常驻任务栏显示阶段、进度、通过数和用时。活动抽屉显示阶段及脱敏日志和下载记录，提供诊断导出。失败恢复项按安全分类生成。命令面板、原生弹窗、行菜单和抽屉支持键盘操作。 |

## 文件改动清单

| 类型 | 文件 | 职责 |
| --- | --- | --- |
| 修改 | `src/nodeharbor/config.py`、`src/nodeharbor/ui/theme.py` | 配置迁移与窗口边界、Tk 深浅兼容 |
| 修改 | `src/nodeharbor/desktop.py`、`src/nodeharbor/ui/settings.py` | 默认宿主分派、兼容界面主题持久化 |
| 新增 | `src/nodeharbor/webui/__init__.py`、`state.py`、`server.py`、`host.py` | 服务适配、回环 HTTP 与 SSE、WebView2 原生宿主 |
| 新增 | `src/nodeharbor/web/index.html`、`styles/tokens.css`、`styles/base.css`、`styles/components.css` | 应用壳、主题、响应式 Fluent 样式 |
| 新增 | `src/nodeharbor/web/js/api.js`、`dom.js`、`store.js`、`app.js` | 鉴权传输、安全 DOM 构造、活动订阅、导航及快捷键 |
| 新增 | `src/nodeharbor/web/js/views/overview.js`、`sources.js`、`nodes.js`、`exports.js`、`settings.js` | 五大视图 |
| 新增 | `src/nodeharbor/web/js/components/activity_drawer.js`、`command_palette.js`、`source_search_modal.js`、`inspector.js` | 任务抽屉、命令面板、选择弹窗、详情与行菜单 |
| 修改 | `NodeHarbor.pyw`、`scripts/windows/frozen_gui.py`、`src/nodeharbor/install_check.py` | 启动、兼容入口、冻结版回环自检 |
| 修改 | `pyproject.toml`、`MANIFEST.in`、`src/nodeharbor/__init__.py` | 版本、Windows 可选依赖与静态资产打包 |
| 修改 | `scripts/release.py`、`scripts/windows/build_exe.py` | 源码和归档资产白名单、收集 Windows 运行依赖、安装自检门禁及已有事务部署 |
| 修改 | `README.md`、`docs/acceptance.md`、`THIRD_PARTY_NOTICES.md` | 本地预览、发布历史与第三方声明 |
| 新增 | `tests/test_config_themes.py`、`tests/test_webui_api.py` | 主题迁移、窗口范围、鉴权和路径边界、服务契约、SSE、恢复和取消 |
| 修改 | `tests/test_ui_redesign_and_governance.py` | 主题断言迁移到规范名称，依旧覆盖旧名称输入、草稿和外部冲突 |
| 新增 | `docs/handoff-v2-fluent-webui.md` | 实测记录、产物摘要及边界 |

## 核心取舍

- `state.py` 与 `server.py` 可在系统 Python 下导入测试。仅 Windows 宿主延迟载入 pywebview 和 .NET 适配。前端原生 ES Modules 通过回环服务加载，运行时无需 Node.js 或 CDN。
- pywebview 的通用 RPC 回复依赖 JavaScript 求值。宿主改用 WebView2 消息收发，保留严格的脚本 CSP，并拒绝非应用页面的导航和弹出窗口。外部动态文字使用文本节点，节点列表只投影展示字段。
- Win32 标题栏跟随主题，已记录的窗口位置信息在超出可用屏幕范围时重新居中。宽屏时三张导出卡并排，较窄时自动换列，主内容独立滚动。
- 发布审计在依照现有白名单复制的独立源码目录执行，同时使用虚构配置和验收核心。生产构建先在该目录完成字节、PYZ、ZIP 与安装自检，再调用原 `deploy_to_root()` 将已验证程序部署到真实项目根目录。审计未读取真实用户配置以构造私人值指纹。冻结产物又单独检查了构建身份及工作区路径。
- `proxy_tools 0.1.0` 的实际 wheel 元数据 `License` 与分类均显示 MIT，且没有独立许可证文件。第三方声明按已验包的元数据记录。其余七个新增 Python 依赖的 LICENSE 均随 Windows 包复制。

## 实测验收

| 检查 | 结果 |
| --- | --- |
| `python -B -m pytest -q -rs -p no:cacheprovider` | 最终运行 381 通过，1 个同进程 Tk 初始化跳过，耗时 115.85 秒。 |
| 独立进程 Tk 复测 | 最终跳过的 `test_desktop_pages_search_and_settings` 单独通过。早一轮跳过的 `test_first_run_journey_acquires_then_explicitly_exports` 也单独通过。 |
| `python -B scripts/release.py --check` | 构建快照 139 个公开文件通过。追加本交接报告后的白名单快照共 140 个文件。 |
| `python -B scripts/windows/check_clients.py --format-only` | 通过七种协议的 YAML、URI 和 Base64 格式检查。 |
| `python -B scripts/windows/check_ui.py` | 32/32 独立进程通过。8 个 Tk 场景分别覆盖 100%、125%、150%、200%。 |
| `.release/windows-build-env/Scripts/python.exe -B scripts/windows/build_exe.py --no-root-deploy` | 在隔离源码目录构建成功。发布快照包含 139 个公开文件，两份 EXE 共检查了 1456 个解码 PYZ 模块。构建前的依赖检查、ZIP CRC、ZIP 与目录逐文件 SHA-256 一致性检查均通过。 |
| `python -B scripts/windows/check_exe.py . --workspace-root` | 根目录冻结版在移除系统 Python 的子进程环境通过 11 项安装自检，控制台与两个 PE 版本字段均为 `2.0.0a1`。 |
| 冻结 GUI 原生启动 | 通过。独立临时配置、隔离 PATH，实际窗口默认识别为 WebView2，`--legacy-ui` 识别为 Tk，两者均正常关闭。 |
| WebView2 交互与截图复核 | 通过。五视图、200% 浏览器缩放、节点动态文本、原生弹窗和菜单、Cloudflare 搜索夹具新增停用来源并定位、切主题保留设置草稿，任务 SSE、关窗确认和取消均实测。长列表底栏经截图发现裁切后已修复，并重新检查可视范围。 |
| Python 包归档 | 独立源码目录构建 wheel 和 sdist，`python -B scripts/release.py --check-artifacts .wheel-audit` 通过两份归档的白名单和隐私字节审计。 |

## 产物与 SHA-256

以下路径均相对于项目根目录。

| 产物 | SHA-256 |
| --- | --- |
| `NodeHarbor.exe` | `cb8828690a88b060ba36af864b2332b05677c672a9624629edd374885ff6063a` |
| `NodeHarbor.Console.exe` | `20db3e94eb00a281a68b71cc35ab35154a2680d52addecc3e1f1e17efc145690` |
| `.release/windows-2.0.0a1-a6a18a64/NodeHarbor-2.0.0a1-windows-x64.zip` | `e11bbb7a87b6ba742b3f242fa6a150b51b5a05d3915b348e0201f2cd240599c5` |

本报告在产物哈希确认后写入，因此交接报告位于本地源码树。运行冻结版时需保留相邻的运行依赖。

## 已知边界

- WebView2 界面在本机已装的运行时上实测，另有 Tk 兼容入口。其他 Windows 机器的运行时版本、主题转换和多显示器 DPI 组合仍需实机覆盖。窗口跨不同缩放比例的显示器时，恢复位置可能与上次有偏差。
- WebView2 的 200% 是页面放大检查，四档 Windows Tk 布局检查来自既有 DPI 验收脚本。
- 搜索、日志、任务取消与安全边界验收采用隔离夹具。格式检查未新增真实公网流量或三个独立客户端的 GUI 导入验收。Cloudflare 搜索范围限于公开资料中的第三方订阅链接。
- SSE 和活动抽屉只提供有界、脱敏的阶段摘要。较早记录会随任务刷新或缓冲滚动消失。诊断报告继续由既有诊断白名单构造。
- 当前安装包为本地 Alpha 预览。Windows 系统缺少 WebView2 时，仍可使用 Tk 界面。

## 2026-12-01 三项界面收口

- 设置页将「保存设置」移至标题右侧。1240×800 首屏可完成检查核心与保存，窄屏时按钮自然换行。草稿状态随编辑和保存更新，保留 `Ctrl+S` 和「✓ 已保存」反馈。
- 命令面板将命令左对齐，键盘焦点使用强调底色和左侧指示条。右侧快捷键胶囊显示 `Ctrl+1` 至 `Ctrl+4`、`Ctrl+,`，有搜索框的页面还显示 `Ctrl+F`。
- 工作台根据现有推荐操作最多强调一张步骤卡。已完成的步骤用柔和成功徽标呈现，卡片保留中性边框。

定向回归 38 项通过，公开源码隐私审计 140 项通过。WebView2 在隔离配置下实测了首屏保存、窄屏换行、键盘操作及推荐步骤状态。Windows 构建在公开源码隔离目录完成字节和 PYZ 审计，再以既有事务更新项目根目录。根目录 EXE 的 11 项安装自检全部通过，版本保持 `2.0.0a1`。ZIP 已校验 CRC 及逐文件 SHA-256。本轮只做本地构建与验收。

| 本次产物 | SHA-256 |
| --- | --- |
| `NodeHarbor.exe` | `da71205933266d7796af1172f3c2ad60e0a354b69c469b72d3d5bb7e2d0697fb` |
| `NodeHarbor.Console.exe` | `b9e8ac254174fefad7bee2b57bee3a1ec2203e4f39632c3287b36c5c6cf385f4` |
| `.release/windows-2.0.0a1-19e1530c/NodeHarbor-2.0.0a1-windows-x64.zip` | `6ab6dccb7cecb1b27ec0fc22efd2f82ef4f2516b48afe3ddac0e0f823162e59a` |
