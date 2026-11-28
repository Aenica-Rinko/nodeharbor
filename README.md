<div align="center">

# ◈ NodeHarbor · 节点港

**公开免费节点本地发现、隔离实测与多客户端导出工作台**

支持 **Mihomo** · **Clash-Verge-Rev** · **v2rayN** — 本地离线运行、原子导出事务、不伪造测速结论

[![Release](https://img.shields.io/badge/release-v1.3.0--beta.3-6366F1?style=flat-square)](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.3)
[![Platform](https://img.shields.io/badge/Windows-x64-0EA5E9?style=flat-square)](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.3)
[![Python](https://img.shields.io/badge/Python-3.10%2B-10B981?style=flat-square)](pyproject.toml)
[![License](https://img.shields.io/badge/License-GPL--3.0--only-64748B?style=flat-square)](LICENSE)

[⬇ 下载最新 Beta 3](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.3) · [快速上手](#四步快速上手) · [界面预览](#界面预览) · [详细使用指南](docs/user-guide.md) · [验收记录](docs/acceptance.md)

</div>

---

## 为什么选择 NodeHarbor

大多数免费节点抓取脚本只关心“能不能抓下来”，却混用订阅状态与连通性结果、直接覆盖正在使用的配置文件，甚至在日志和诊断中泄露凭据。**NodeHarbor** 选择用工程边界把每一步做扎实：

| 核心能力 | 设计说明 |
| --- | --- |
| **4 步可视上手引导** | 工作台内置 `01 配置核心 → 02 启用来源 → 03 获取检测 → 04 导出导入` 进度条，点击直达对应页面，新用户开箱即可按步完成。 |
| **暗夜 / 浅色双主题** | 默认提供 **暗夜黑曜（Obsidian）** 与 **晨光晴岚（Daylight）** 两套界面，零重型框架依赖（纯 Python / Tkinter），一键切换并记住偏好。 |
| **隔离实测与证据诚实** | 在临时目录启动独立 Mihomo / Xray 核心执行多轮 **HTTP + HTTPS 双出口检测**；严格区分“下载成功 / 沿用历史 / 本轮实测 / 已导出”，不拿延迟冒充速度。 |
| **来源发现与健康治理** | 内置精选 GitHub 公开池并支持匿名搜索 GitHub 仓库与 README 中的第三方 Cloudflare 托管链接；连续失败 `≥ 3` 次的来源提供一键停用提醒。 |
| **原子导出与三端适配** | 一次生成 **Mihomo**、**Clash-Verge-Rev** 与 **v2rayN**（含 URI 与 Base64）专用文件；仅在校验通过后原子切换当前版本，失败或取消绝不破坏旧订阅。 |
| **本地隐私优先** | 不随包捆绑核心或私人节点，打开不自动联网、不修改系统代理；数据仅存本机，脱敏诊断报告严格按白名单字段离线构造。 |

---

## 界面预览

> 以下截图均由离线隔离环境与虚构示例节点（`example.com`）生成，展示 **v1.3.0-beta.3** 实际界面，不代表真实节点可用性。

<table>
  <tr>
    <td width="50%">
      <strong>工作台 · 暗夜黑曜（4 步引导与状态总览）</strong><br/><br/>
      <img src="docs/images/onboarding.png" alt="工作台与四步上手引导" />
    </td>
    <td width="50%">
      <strong>订阅导出 · 晨光晴岚（三客户端独立卡片）</strong><br/><br/>
      <img src="docs/images/export-guide.png" alt="三客户端订阅导出" />
    </td>
  </tr>
  <tr>
    <td width="50%">
      <strong>公开订阅来源 · 健康治理与筛选</strong><br/><br/>
      <img src="docs/images/public-sources.png" alt="公开订阅来源管理与健康提醒" />
    </td>
    <td width="50%">
      <strong>任务与诊断 · 真实阶段进度与脱敏报告</strong><br/><br/>
      <img src="docs/images/task-progress.png" alt="任务阶段进度与日志" />
    </td>
  </tr>
</table>

---

## 四步快速上手

### 1. 准备程序
从 [Releases 页面](https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.3) 下载 `NodeHarbor-1.3.0b3-windows-x64.zip`，完整解压后直接运行 `NodeHarbor.exe`（保持同目录的 `_internal` 和 `NodeHarbor.Console.exe` 完整）。

### 2. 配置检测核心
进入 **设置**，选择你常用的客户端（Mihomo / Clash-Verge-Rev / v2rayN）：
- 已有客户端：直接选择它的主程序 `.exe`，NodeHarbor 会在安装目录内自动定位内置核心。
- 尚未安装客户端：可直接使用设置页或工作台提供的官方 GitHub 下载入口。
- 点击 **检查核心是否可用**，通过后点击右上角 **保存设置**。

### 3. 启用来源并获取节点
进入 **公开源**，勾选需要的内置来源或点击 **搜索节点池** 添加公开仓库，然后点击 **获取节点**。  
> 获取与检测只会原子更新内部节点库，不会直接覆盖你正在使用的客户端配置。

### 4. 生成导出并导入客户端
进入 **订阅导出**，点击 **生成 / 更新导出文件**，在对应客户端卡片中：
- **Mihomo / Clash-Verge-Rev**：点击 **打开文件夹** 或 **复制路径**，按卡片内 **如何导入** 操作。
- **v2rayN**：直接点击 **复制节点链接**，切换到 v2rayN 节点列表按 `Ctrl+V` 导入。

---

## 如何诚实理解结果

- **下载成功 ≠ 节点可用**：拿到订阅文件后仍需经过 TCP 预检与多轮 HTTP / HTTPS 实测。
- **可追溯的时间与证据**：节点详情区分本轮实测、10 分钟内沿用历史、单次轮数和跨次稳定性记录；报告的 `verified_at` 取导出节点中**最早的通过时间**，不会因历史复用刷新旧证据。
- **明确的检测边界**：通过检测仅反映当时的 HTTP / HTTPS 请求响应，不代表下载带宽、UDP/QUIC 支持或长期稳定；地区标签由节点名称推断，非 GeoIP 实测。
- **关于 Cloudflare 分类**：该标签仅指第三方公开订阅文件的托管位置（`workers.dev` / `pages.dev`），并非 Cloudflare 官方目录或全网搜索。

---

## 更新机制与隐私边界

- **显式导出**：获取节点与生成客户端文件分离。本地文件导入的客户端在重新导出后需重新导入；v2rayN 粘贴会追加节点，不会自动删除旧节点。经常更新可在设置页启用**仅监听本机回环地址**的本地订阅服务（更新时需保持 NodeHarbor 运行）。
- **零遥测与本地存储**：配置、来源缓存、节点库与导出全部保存在本机（Windows 冻结版默认位于 `%LOCALAPPDATA%\NodeHarbor`）。程序不提供云端同步或 Gist 上传；脱敏诊断报告仅在用户手动触发时离线生成。

---

## 文档与开发

| 文档 | 内容 |
| --- | --- |
| [详细使用指南](docs/user-guide.md) | 来源搜索、检测参数、客户端导入细节与命令行（CLI）用法 |
| [架构与数据约定](docs/architecture.md) | 进程隔离、原子存储、导出事务、隐私与诊断白名单设计 |
| [界面布局说明](docs/ui-layout.md) | 桌面布局原则与多 DPI 缩放适配 |
| [验收记录](docs/acceptance.md) · [试用任务表](docs/usability-check.md) | 客户端格式/流量验收边界与新用户试用检查表 |
| [发布流程](docs/releasing.md) · [安全说明](SECURITY.md) · [贡献指南](CONTRIBUTING.md) | 源码隐私审计、Windows 打包流程与安全报告方式 |

### 从源码运行与测试

```powershell
# 1. 初始化虚拟环境并安装极简依赖（PyYAML + requests）
scripts\windows\setup.cmd

# 2. 启动桌面端（或命令行：python NodeHarbor.py --help）
Start.cmd

# 3. 运行全量单元测试与 32 进程多 DPI 界面检查
python -B -m pytest -q -p no:cacheprovider
python -B scripts/windows/check_ui.py

# 4. 发布前隐私审计与格式校验
python scripts/release.py --check
python -B scripts/windows/check_clients.py --format-only
```

当前版本为 **v1.3.0-beta.3**（Python 包版本 `1.3.0b3`），采用 **GPL-3.0-only** 许可开源。发布打包请严格遵循 [发布流程](docs/releasing.md)，切勿直接压缩个人工作目录分发。
