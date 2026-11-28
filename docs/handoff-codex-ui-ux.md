# 改动与交接报告（给 Codex 维护参考）

本报告记录本次围绕**新手上手体验、桌面 UI/交互/主题重设计、桌面壳解耦、来源健康治理及本地回环代理修复**所做的全部改动，供后续继续维护与迭代参考。

本文记录 Beta 3 的实现。后续构建的根目录更新、回滚和清理行为见[发布流程](releasing.md#windows-exe)。

---

## 一、改动总览

1. **修复本地回环请求被环境代理拦截的问题**
   - 文件：`src/nodeharbor/download_network.py`
   - 改动：新增 `is_loopback_url(url)`，在 `primary_proxies(url, options)` 中对 `127.0.0.1`、`localhost`、`::1` 直接返回 `{}`，不再走环境变量 `HTTP_PROXY`/`HTTPS_PROXY` 或显式下载代理。
   - 原因：当运行环境设置了全局 `HTTP_PROXY`/`HTTPS_PROXY` 且未把 `127.0.0.1` 加入 `NO_PROXY` 时，本地回环测试与 `install_check` 会被代理拦截失败。外网地址行为保持不变。

2. **重构 `Desktop`：从 6 重 Mixin 继承解耦为显式页面控制器组合**
   - 文件：`src/nodeharbor/desktop.py` 及 `src/nodeharbor/ui/{overview,sources,nodes,exports,settings,activity}.py`
   - 改动：
     - `Desktop` 不再继承 `SourcesPage`, `NodesPage`, `ExportsPage`, `SettingsPage`, `ActivityView`, `OverviewPage`。
     - 6 个页面模块均改为独立控制器类，通过 `__init__(self, app)` 接收应用壳实例，并统一暴露 `render()` 入口。
     - `Desktop.controller(name)` 按需延迟实例化控制器，确保通过 `Desktop.__new__(Desktop)` 构造的既有单元测试也能无缝调用 `retry_failed_sources()`、`test_public_sources()`、`disable_failing_sources()` 等方法。
     - `Desktop` 保留了完整的对外方法委派门面（facade），并保留了所有既有 monkeypatch 路径（例如 `nodeharbor.ui.overview.find_core`、`nodeharbor.ui.exports.{find_core,load_settings,open_path}`、`nodeharbor.ui.{activity,settings}.messagebox`、`nodeharbor.ui.sources.fetch_all`、`nodeharbor.desktop.messagebox`）。

3. **全新双主题系统与视觉/交互重设计（参考 Aceternity UI / Uiverse 风格，保持零新增第三方依赖）**
   - 新增文件：`src/nodeharbor/ui/theme.py`
   - 配置扩展：`src/nodeharbor/config.py`、`config/settings.example.yaml`
     - 新增 `ui.theme` 配置项，支持 `obsidian`（默认，暗夜黑曜深色主题）和 `daylight`（晨光晴岚浅色主题），旧配置缺省时自动兼容为 `obsidian`，不重写既有文件。
   - 视觉与组件升级：
     - **Windows 原生暗色标题栏与应用图标**：通过 `DwmSetWindowAttribute` 在深色主题下同步系统标题栏颜色，并在冻结 `NodeHarbor.exe` 运行时自动加载内嵌 `.ico` 图标替换默认 Tk 羽毛图标（失败静默降级，不影响跨平台）。
     - **Aceternity 风格顶光条卡片 (`make_card(..., beam=True)`)**：使用轻量 `tk.Canvas` 绘制多段渐变顶光条 + 1px 清晰边框，区分主任务卡与常规信息卡。
     - **Uiverse 风格悬停交互按钮 (`style_button`)**：保留原生 `tk.Button` 类型以兼容全部布局与无障碍断言，增加 `primary` / `secondary` / `ghost` / `danger` 四种变体及 `<Enter>`/`<Leave>` 边框与底色高亮反馈。
     - **语义状态胶囊 (`make_badge`)**：统一 `ok`（翠绿）、`warn`（琥珀）、`err`（玫红）、`info`（天蓝）、`neutral`（石板灰）五类语义徽章。
     - **侧栏与底栏**：侧栏新增左侧 3px 高亮指示条、图标导航、悬停态与一键深浅色切换按钮；底栏新增实时状态圆点（运行中/成功/失败/取消变色）且高度自适应 200% DPI 缩放。
     - **表格可读性与交互**：`Treeview` 增加奇偶斑马纹与按状态着色；去除 `clam` 主题在暗色下的刺眼白边；节点库表头支持点击快速排序，并新增“复制服务器”快捷按钮（仅复制 `server:port`，不暴露认证凭据）。
     - **搜索弹窗适配**：`src/nodeharbor/source_search_dialog.py` 同步接入双主题、标题栏适配、斑马纹和暗色滚动文本区，保持 100%/150%/200% 缩放下的紧凑布局边界。

4. **新手上手体验优化**
   - 文件：`src/nodeharbor/ui/presentation.py`、`src/nodeharbor/ui/overview.py`、`src/nodeharbor/ui/settings.py`、`src/nodeharbor/ui/exports.py`
   - 改动：
     - `presentation.py` 新增 `onboarding_steps(snapshot, core_ready, sources_ready)`，在工作台顶部渲染可点击的 **4 步引导进度条（01 配置核心 → 02 启用来源 → 03 获取检测 → 04 导出导入）**，直观标示每一步的完成/进行中/需更新状态。
     - 首次空状态下在工作台主卡片补充通俗上手提示，说明已有客户端可直接选主程序 `.exe` 自动定位核心。
     - 设置页核心卡片新增实时状态徽章（`✓ 核心已定位` / `● 待配置核心`）与 1-2-3-4 步操作引导条。
     - 导出页强化三客户端卡片的格式徽章（`YAML 配置` / `TXT 链接`）、状态徽章与文件信息框，仍严格遵守“订阅导出页不使用 Combobox”的约束。

5. **公开源生命周期健康治理**
   - 文件：`src/nodeharbor/ui/presentation.py`、`src/nodeharbor/ui/sources.py`
   - 改动：
     - 新增 `repeatedly_failing_sources(...)`，识别连续下载失败 `>= 3` 次的已启用内置源或自选节点池（自选池需其全部文件连续失败才判定）。
     - 当存在此类来源时，在“公开源”页顶部展示琥珀色健康提醒条，提供**一键停用连续失败来源**与**重试失败来源下载**入口；同时在“更多选项”中保留常驻入口。
     - 新增 `Desktop.disable_failing_sources()`：在 `app_lock` 内重新读取并原子更新 `settings.yaml`，仅停用失败来源，不删除任何来源条目、节点库或既有导出。

---

## 二、文件改动清单

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `src/nodeharbor/download_network.py` | 修改 | 回环地址跳过代理 (`is_loopback_url`) |
| `src/nodeharbor/config.py` | 修改 | `DEFAULTS` 与校验逻辑新增 `ui.theme` (`obsidian` / `daylight`) |
| `config/settings.example.yaml` | 修改 | 补充 `ui.theme: obsidian` 示例 |
| `src/nodeharbor/ui/theme.py` | 新增 | 双主题色板、ttk 样式、渐变顶光条、卡片、徽章、悬停按钮、表格标签与 Windows 标题栏适配 |
| `src/nodeharbor/ui/common.py` | 修改 | 保留兼容颜色常量并接入主题默认值 |
| `src/nodeharbor/ui/presentation.py` | 修改 | 新增 `onboarding_steps` 与 `repeatedly_failing_sources` |
| `src/nodeharbor/desktop.py` | 重构 | 去除 6 重 Mixin 继承，改为页面控制器组合 + 门面委派 + 主题切换与新侧栏/底栏 |
| `src/nodeharbor/ui/overview.py` | 重构 | 独立控制器 + 4 步上手进度条 + 顶光主操作卡 + KPI 卡片 |
| `src/nodeharbor/ui/sources.py` | 重构 | 独立控制器 + 失败源健康治理条 + 筛选工具栏重排 + 状态着色 |
| `src/nodeharbor/ui/nodes.py` | 重构 | 独立控制器 + 点击表头排序 + 复制服务器（无凭据）+ 质量着色 |
| `src/nodeharbor/ui/exports.py` | 重构 | 独立控制器 + 顶光状态卡 + 语义状态三客户端卡片（无 Combobox） |
| `src/nodeharbor/ui/settings.py` | 重构 | 独立控制器 + 核心引导与状态徽章 + 外观主题切换卡 |
| `src/nodeharbor/ui/activity.py` | 重构 | 独立控制器 + 顶光进度卡 + 终端风格日志面板 + 底栏状态点联动 |
| `src/nodeharbor/source_search_dialog.py` | 修改 | 接入双主题、标题栏适配、斑马纹与暗色文本区样式 |
| `tests/test_ui_redesign_and_governance.py` | 新增 | 覆盖回环免代理、组合重构、4 步引导状态、主题校验切换、失败源停用治理 |
| `docs/handoff-codex-ui-ux.md` | 新增 | 本交接报告 |

---

## 三、维护约定与注意事项（给 Codex）

1. **不要引入非标准库 GUI 依赖**：目前 `pyproject.toml` 仍保持仅依赖 `PyYAML` 和 `requests`，所有视觉效果均用纯 `tkinter` / `ttk` 实现，确保 PyInstaller 打包体积与离线安装检查稳定。
2. **保持 `tk.Button` 与公开属性契约**：`scripts/windows/check_ui.py`、`tests/test_desktop_workflow.py` 和 `install_check.py` 会直接遍历 `tk.Button` 检查 `winfo_width() >= winfo_reqwidth()` 和边界裁切，并访问 `app.next_action_button`、`app.export_action_buttons`、`app.sources_tree`、`app.tree` 等属性。后续修改控件时请保持这些契约，或同步更新测试与检查脚本。
3. **订阅导出页禁止放 `ttk.Combobox`**：`tests/test_client_exports.py` 明确断言 `subscriptions` 页面中不存在 `ttk.Combobox`，本地订阅服务的客户端选择器应继续留在设置页。
4. **注意 200% DPI 下的窄窗边界**：`Desktop.show()` 已为页头增加自动换行逻辑（`fit_header`），侧栏宽度也做了按窗口比例上限约束。新增页头按钮或卡片内按钮行时，务必放入 `app.flow(...)` 并运行 `python -B scripts/windows/check_ui.py` 验证 32 个缩放场景。
5. **发布前请继续遵守隐私白名单**：`scripts/release.py --check` 已验证全部新增文件通过规则检查；后续如需更新 `docs/images/*.png` 文档截图，请只使用隔离临时目录与虚构节点生成。

---

## 四、工作区清理、目录分类与根目录 EXE 约定

1. **已清理的历史冗余与构建垃圾（共 98 项）**
   - 删除旧版 `dist/`（原 `dist/NodeHarbor-local/` 旧打包产物）。
   - 删除 `backups/`（原 2026-10-11 至 10-15 重构前历史备份）。
   - 清理 `.release/` 下所有旧版本快照、旧构建目录、旧发布日志与一次性脚本，仅保留离线构建环境 `.release/windows-build-env/`、测试用 `.release/xray-test-v26.3.27/`、最新构建目录及 `.release/latest-windows.json`。
   - 清理源码与测试下的 `__pycache__/`。
   - **完整保留所有用户数据与核心**：`config/`、`data/`、`output/`、`runtime/mihomo.exe`、`logs/` 未作删除。

2. **根目录直出 `NodeHarbor.exe` 机制（请 Codex 后续打包保持此行为）**
   - `scripts/windows/build_exe.py` 新增 `deploy_to_root()` 与 `prune_release_cache()`：
     - 每次运行 `build_exe.py`（未传 `--no-root-deploy` 时），在 `.release/windows-<version>-<id>/` 完成构建、隐私审计并生成分发 ZIP 后，会自动将最新的 `NodeHarbor.exe`、`NodeHarbor.Console.exe` 和 `_internal/` 原子同步到项目根目录，方便用户打开目录直接双击 `NodeHarbor.exe`。
     - 构建完成后自动清理本次临时 `work/` 缓存、临时 `nodeharbor-*` 源码副本及更早的 `windows-*` 旧构建，防止 `.release/` 再次膨胀。
   - 安全与发布边界同步加固：
     - `.gitignore` 已忽略 `_internal/` 与 `*.exe`。
     - `MANIFEST.in` 已 `prune _internal` 并 `global-exclude *.exe`。
     - `src/nodeharbor/storage.py` 的 `export_root()` 已将 `_internal` 加入受保护目录列表。
     - `scripts/release.py` 白名单机制天然排除根目录 EXE 与 `_internal/`，不会污染源码发布包。

3. **整理后的项目目录分类**
   - **根目录直启**：`NodeHarbor.exe`（图形主程序，配 `NodeHarbor.Console.exe` 与 `_internal/`）、`Start.cmd` / `NodeHarbor.py` / `NodeHarbor.pyw`（源码启动入口）
   - **核心工程**：`src/nodeharbor/`（应用源码）、`tests/`（自动化回归测试）、`scripts/`（发布审计与 Windows 构建/验收脚本）、`docs/`（文档、图片、许可证与交接报告）、`.github/`（CI 与模板）
   - **本机运行数据（不进源码发布）**：`config/`（配置与示例）、`data/`（节点库与本地状态）、`output/`（客户端导出）、`runtime/`（检测核心）、`logs/`（运行与诊断日志）、`.release/`（精简后的构建环境与最新分发 ZIP）

---

## 五、验收结果

- 全量测试：`python -B -m pytest -q -rs -p no:cacheprovider` — 325 passed，0 failed（2 项同进程 Tcl/Tk 初始化跳过用例已单独复测 2/2 passed）。
- 多 DPI 独立界面检查：`python -B scripts/windows/check_ui.py` — 32/32 独立进程场景通过（8 场景 × 100% / 125% / 150% / 200%）。
- 客户端格式检查：`python -B scripts/windows/check_clients.py --format-only` — 通过（7 种协议往返一致）。
- 发布与隐私规则审计：`python scripts/release.py --check` — 通过。

---

## 六、GitHub 发布与项目介绍更新记录（2026-11-28）

1. **版本与提交信息**
   - 版本同步升级：`src/nodeharbor/__init__.py` 与 `pyproject.toml` 同步更新为 `1.3.0b3`，对应 Git 标签与预发布版本 `v1.3.0-beta.3`。
   - 提交哈希：`36c0532d3c3fef03a4f6e8849a88724a0f71a509`（推送到 `origin/main` 与 `v1.3.0-beta.3`）。
   - 提交身份：`Aenica-Rinko <141762950+Aenica-Rinko@users.noreply.github.com>`（使用公开 GitHub noreply 邮箱，未暴露私人邮箱）。

2. **GitHub 仓库主页与介绍编排**
   - 重写根目录 `README.md`：包含顶部徽章、核心能力对比表、暗夜/浅色双主题 2×2 界面预览、四步快速上手、结果诚实性说明、隐私边界与开发测试指引。
   - 重新生成 4 张离线隔离演示截图（`docs/images/{onboarding,public-sources,export-guide,task-progress}.png`），全部基于临时目录与虚构节点（`example.com`）渲染，不含任何本机路径或真实配置。
   - 更新 GitHub 仓库 About 描述与 9 个主题标签（`mihomo`, `clash-verge-rev`, `v2rayn`, `xray`, `proxy-manager`, `subscription-manager`, `windows`, `python`, `tkinter`）。

3. **发布资产与隐私复检**
   - GitHub Release 地址：`https://github.com/Aenica-Rinko/nodeharbor/releases/tag/v1.3.0-beta.3`（Prerelease）。
   - 上传的 4 项发行文件（均已通过本机 `config/*` 敏感值基线扫描与白名单检查）：
     - `NodeHarbor-1.3.0b3-windows-x64.zip`（SHA-256：`ab3052e5ea010d59dd9982ebc898ab985d154f3c0fc4ad8be9ad4ddc31e8b0f1`，1030 个内嵌模块审计 + `check_exe.py` 10/10 通过）
     - `nodeharbor-1.3.0b3-py3-none-any.whl`（SHA-256：`d2c2ed6fb1057a83b6591995ce4acef90b62b48a9878666016cb6b56aab8e01a`）
     - `nodeharbor-1.3.0b3.tar.gz`（SHA-256：`764f00e3e684fa73109a025b52c6c7f93774047ecc3a1071fe1e129da6fc29cf`）
     - `SHA256SUMS.txt`
   - 推送严格通过隔离暂存克隆完成：仅复制 `scripts/release.py` 允许的 111 个公开文件，并对 Git 暂存区字节（`git show :<path>`）逐一执行隐私扫描后才提交推送；根目录 `NodeHarbor.exe`、`_internal/`、`config/` 私人配置、`data/`、`output/`、`runtime/mihomo.exe`、`logs/` 均未进入仓库。
   - 本机工作区根目录 `NodeHarbor.exe` 已同步更新为 `1.3.0b3` 最新构建。
