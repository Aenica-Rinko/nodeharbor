<div align="center">

# ◈ NodeHarbor · 节点港

**公开免费节点本地发现、隔离实测与多客户端导出工作台**

支持 **Mihomo** · **Clash-Verge-Rev** · **v2rayN**。应用在本机运行，搜索来源、获取和检测节点时需要联网。

[![Release](https://img.shields.io/badge/release-v2.0.0--alpha.1-0067C0?style=flat-square)](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v2.0.0-alpha.1)
[![Platform](https://img.shields.io/badge/Windows-x64%20WebView2-0EA5E9?style=flat-square)](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v2.0.0-alpha.1)
[![Python](https://img.shields.io/badge/Python-3.10%2B-10B981?style=flat-square)](pyproject.toml)
[![License](https://img.shields.io/badge/License-GPL--3.0--only-64748B?style=flat-square)](LICENSE)

[⬇ 下载最新 v2.0.0-alpha.1](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v2.0.0-alpha.1) · [快速上手](#四步快速上手) · [2.0 新版操作指南](#20-新版操作与快捷键) · [界面预览](#界面预览) · [详细使用指南](docs/user-guide.md) · [验收记录](docs/acceptance.md)

</div>

---

## 为什么选择 NodeHarbor

NodeHarbor 严格分离订阅下载、隔离实测与客户端导出。生成的配置文件通过校验后才会原子替换上一版本，脱敏诊断报告严格按白名单字段离线生成。

| 核心能力 | 设计说明 |
| --- | --- |
| **全新 Windows 11 Fluent 桌面端** | 2.0 默认基于系统原生 **Edge WebView2** 打造，提供柔和圆角、Mica 柔光层次、右侧详情抽屉、底部实时任务抽屉与 `Ctrl+K` 命令面板，同步窗口标题栏深浅色；同时完整保留 `--legacy-ui` 旧版 Tk 兼容入口。 |
| **4+1 精选外观主题** | 内置 **暗夜石墨**、**晨光纸白**、**深海幽蓝**、**护眼浅绿** 四套主题 + **跟随系统**，支持零白屏闪烁即时切换与持久化，自动兼容旧版 `obsidian` / `daylight` 配置。 |
| **4 步可视上手引导** | 工作台内置 `01 配置核心 → 02 启用来源 → 03 获取检测 → 04 导出导入` 引导条，唯一高亮当前推荐的下一步，点击直达对应视图。 |
| **隔离实测与证据诚实** | 在临时目录启动独立 Mihomo / Xray 核心执行多轮 **HTTP + HTTPS 双出口检测**；严格区分“下载成功 / 沿用历史 / 本轮实测 / 已导出”，不拿延迟冒充速度。 |
| **来源发现与健康治理** | 内置精选 GitHub 公开池，支持匿名搜索 GitHub 仓库与 README 中的第三方 Cloudflare 托管链接；连续失败 `≥ 3` 次的来源提供一键停用提醒。 |
| **原子导出与三端适配** | 一次生成 **Mihomo**、**Clash-Verge-Rev** 与 **v2rayN**（含 URI 与 Base64）专用文件；当前客户端卡片自动置顶高亮，失败或取消绝不破坏旧订阅。 |
| **本地隐私优先** | 不随包捆绑核心或私人节点，打开不自动联网、不修改系统代理；回环 Web 层全程受 256-bit 会话令牌、严格 CSP 与独立 `InPrivate` 临时目录保护。 |

---

## 界面预览

> 以下截图均来自真实 Windows Edge WebView2 窗口，使用离线隔离环境与虚构示例节点（`example.com`），不含任何私人配置。

<table>
  <tr>
    <td width="50%">
      <strong>工作台 · 暗夜石墨（4 步唯一焦点引导与状态总览）</strong><br/><br/>
      <img src="docs/images/onboarding.png" alt="工作台与四步上手引导" />
    </td>
    <td width="50%">
      <strong>公开源 + 详情抽屉 · 晨光纸白</strong><br/><br/>
      <img src="docs/images/public-sources.png" alt="公开订阅来源管理与右侧详情抽屉" />
    </td>
  </tr>
  <tr>
    <td width="50%">
      <strong>节点库 + 详情抽屉 · 深海幽蓝</strong><br/><br/>
      <img src="docs/images/nodes-inspector.png" alt="节点库列表与右侧详情抽屉" />
    </td>
    <td width="50%">
      <strong>订阅导出 · 护眼浅绿（当前客户端置顶高亮）</strong><br/><br/>
      <img src="docs/images/export-guide.png" alt="三客户端订阅导出" />
    </td>
  </tr>
</table>

<details>
<summary>查看更多界面：4+1 主题画廊设置页 &amp; Ctrl+K 快速命令面板</summary>
<br/>
<table>
  <tr>
    <td width="50%">
      <strong>应用设置 · 首屏保存 + 4+1 主题色卡画廊</strong><br/><br/>
      <img src="docs/images/settings-themes.png" alt="应用设置与主题画廊" />
    </td>
    <td width="50%">
      <strong>快速命令面板（Ctrl+K）</strong><br/><br/>
      <img src="docs/images/command-palette.png" alt="Ctrl+K 快速命令面板" />
    </td>
  </tr>
</table>
</details>

---

## 四步快速上手

### 1. 下载与启动
1. 前往 [Releases 页面](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v2.0.0-alpha.1) 下载 **`NodeHarbor-2.0.0a1-windows-x64.zip`**（如需旧版纯 Tk 稳定构建，也可下载 [v1.3.0-beta.4](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.4)）。
2. 将压缩包**完整解压**到任意本地文件夹（保持同目录下的 `NodeHarbor.exe`、`NodeHarbor.Console.exe` 与 `_internal` 文件夹完整）。
3. 直接双击 **`NodeHarbor.exe`** 启动，**无需安装 Python 或 Node.js**。
   - Windows 11 及已更新的 Windows 10 均内置 **Microsoft Edge WebView2 Runtime**，开箱即享全新 Fluent 界面。
   - 若极少数精简版旧系统缺少 WebView2 Runtime，程序会自动友好提示并回退到兼容界面；你也可以随时在命令行运行 `NodeHarbor.exe --legacy-ui` 手动打开旧版 Tk 界面。
   - 老版本升级用户：直接解压覆盖运行即可，原有本机配置（`%LOCALAPPDATA%\NodeHarbor`）与主题偏好会自动平滑迁移，不会丢失数据。

### 2. 配置检测核心
点击左下角 **应用设置**（或按 `Ctrl+,`），在顶部 **检测核心** 卡片中：
1. 选择你常用的客户端（**Mihomo** / **Clash-Verge-Rev** / **v2rayN**）；
2. 点击 **选择程序…**，直接选中客户端主程序（如 `Clash Verge.exe` / `v2rayN.exe` / `mihomo.exe` / `xray.exe`），NodeHarbor 会在安装目录内自动定位内置核心；
   - 尚未安装客户端时，可直接在工作台下方使用官方 GitHub 下载链接。
3. 点击 **检查核心是否可用**，待右上角状态胶囊变为 **`✓ 检查通过 · 请保存`** 后，直接点击页面右上角 **`保存设置`**（或按 `Ctrl+S`）。

### 3. 启用公开源并获取节点
切换到 **公开源**（`Ctrl+2`）：
- 可直接勾选/切换内置公开源开关，或一键选用 **推荐 / 快速 / 全面** 预设档位；
- 点击 **搜索节点池** 可匿名检索 GitHub 公开仓库及候选文件（新增来源默认停用，自动定位高亮，确认后再手动启用）；
- 点击 **获取节点** 开始下载与多轮实测；点击任意一行可在右侧滑出 **详情抽屉**，查看各文件状态、失败原因或单独测试该来源。
> 获取与检测只会原子更新内部节点库，不会直接覆盖你正在使用的客户端配置。

### 4. 生成导出并导入客户端
节点更新完成后，左侧 **订阅导出** 会出现琥珀色待更新圆点；切换到 **订阅导出**（`Ctrl+4`），点击 **`生成 / 更新导出文件`**：
- 当前设置的客户端卡片会自动排在第一位并高亮标注 **`★ 当前客户端`**；
- **Mihomo / Clash-Verge-Rev**：点击 **打开文件夹** 或 **复制路径**，展开卡片下方 **导入帮助** 按指引导入 `free.yaml`；
- **v2rayN**：直接点击 **复制节点链接**，切换到 v2rayN 节点列表按 `Ctrl+V` 粘贴导入；
- 如需客户端自动拉取更新，可在页面下方按需开启 **本地回环订阅服务**（仅监听 `127.0.0.1`，更新时保持 NodeHarbor 运行即可）。

---

## 2.0 新版操作与快捷键

| 功能 / 快捷键 | 用途说明 |
| --- | --- |
| **`Ctrl+K`** | 打开全局 **快速命令面板**，键盘上下回车直达任意页面、触发获取/导出/检查核心或一键切换主题 |
| **`Ctrl+1` ～ `Ctrl+4`** | 快速切换 **工作台 / 公开源 / 节点库 / 订阅导出** 四大主视图 |
| **`Ctrl+,`** | 快速打开 **应用设置** |
| **`Ctrl+F`** | 在公开源 / 节点库页面立即聚焦搜索框 |
| **`Ctrl+S`** | 在应用设置页面快速保存配置 |
| **`Esc`** | 逐层关闭弹窗、命令面板、右键菜单或右侧详情抽屉 |
| **右键菜单 & `⋯` 按钮** | 在公开源或节点库列表行上右键（或点击行末 `⋯`），快速启停、单独测试、复制脱敏服务器或单节点 URI |
| **底部实时任务抽屉** | 底部常驻栏实时显示阶段、进度、通过数与耗时；点击 **任务详情** 展开实时日志、下载明细与一键 **导出脱敏诊断报告** |
| **窗口记忆与防误关** | 自动记忆上次关闭时的窗口大小、位置与最大化状态；后台任务运行中或设置页有未保存改动时关闭窗口会弹出确认保护 |

---

## 如何诚实理解结果

- **下载成功 ≠ 节点可用**：拿到订阅文件后仍需经过 TCP 预检与多轮 HTTP / HTTPS 实测。
- **可追溯的时间与证据**：节点详情区分本轮实测、10 分钟内沿用历史、单次轮数和跨次稳定性记录；报告的 `verified_at` 取导出节点中**最早的通过时间**，不会因历史复用刷新旧证据。
- **明确的检测边界**：通过检测仅反映当时的 HTTP / HTTPS 请求响应，不代表下载带宽、UDP/QUIC 支持或长期稳定；地区标签由节点名称推断，非 GeoIP 实测。
- **关于 Cloudflare 分类**：该标签仅指第三方公开订阅文件的托管位置（`workers.dev` / `pages.dev`），并非 Cloudflare 官方目录或全网搜索。

---

## 更新机制与隐私边界

- **显式导出**：获取节点与生成客户端文件分离。本地文件导入的客户端在重新导出后需重新导入；v2rayN 粘贴会追加节点。经常更新可在订阅导出页启用**仅监听本机回环地址**的本地订阅服务（更新时需保持 NodeHarbor 运行）。
- **零遥测与本地存储**：配置、来源缓存、节点库与导出全部保存在本机（Windows 冻结版默认位于 `%LOCALAPPDATA%\NodeHarbor`）。程序不提供云端同步或 Gist 上传；脱敏诊断报告仅在用户手动触发时离线生成。

---

## 文档与开发

| 文档 | 内容 |
| --- | --- |
| [详细使用指南](docs/user-guide.md) | 来源搜索、检测参数、客户端导入细节与命令行（CLI）用法 |
| [架构与数据约定](docs/architecture.md) | 进程隔离、原子存储、导出事务、隐私与诊断白名单设计 |
| [界面布局说明](docs/ui-layout.md) | 桌面布局原则与多 DPI 缩放适配 |
| [验收记录](docs/acceptance.md) · [2.0 交接实录](docs/handoff-v2-fluent-webui.md) | 客户端格式/流量验收边界、Fluent WebView2 重构验收与校验记录 |
| [发布流程](docs/releasing.md) · [安全说明](SECURITY.md) · [贡献指南](CONTRIBUTING.md) | 源码隐私审计、Windows 打包流程与安全报告方式 |

### 从源码运行与测试

```powershell
# 1. 初始化虚拟环境并安装核心依赖（PyYAML + requests）
scripts\windows\setup.cmd

# 2. 安装 Windows WebView2 宿主依赖并启动 Fluent 桌面端（需 64 位 Python 3.11+）
python -m pip install -e ".[windows]"
python NodeHarbor.pyw

# 启动旧版 Tk 兼容界面
python NodeHarbor.pyw --legacy-ui

# 3. 运行全量单元测试与 32 进程多 DPI 兼容界面检查
python -B -m pytest -q -p no:cacheprovider
python -B scripts/windows/check_ui.py

# 4. 发布前隐私审计与格式校验
python -B scripts/release.py --check
python -B scripts/windows/check_clients.py --format-only
```

当前版本为 **`v2.0.0-alpha.1`**（Python 包版本 `2.0.0a1`），采用 **GPL-3.0-only** 开源许可。发布打包请严格遵循 [发布流程](docs/releasing.md)，切勿直接压缩个人工作目录分发。
