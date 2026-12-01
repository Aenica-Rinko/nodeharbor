# NodeHarbor Beta 5 发布验收

验收日期为 2026-11-30。源码和本地 Windows 程序版本为 `1.3.0b5`，计划发布标签为 `v1.3.0-beta.5`。基线是公开 Beta 4 标签最终指向的提交 `f7285713d9e53c4ba3504e66550ce768515cf415`。

**GO（可发布）**。Windows x64 Beta 5 的本地验收已完成，已定位的 P0/P1 问题完成修复和回归。GitHub 同步与打标签等待确认。

## 七阶段验收范围

1. **文件卫生与隐私**。按发布规则盘点公开文件，检查路径、凭据字节特征和构建身份。工作区无 Git 索引，读取 Beta 4 公共树用于差异比对。本次发布脚本的私有值读取仅在验收进程内禁用，正常发布检查仍保留。全量测试副本仅含允许的公开文件和公开测试核心。
2. **静态与代码检查**。审查按配置与状态、下载与网络工作进程、节点与检测核心、导出与回环服务、桌面控制器、构建和发布入口分组，重点核查权限错误、损坏记录、跨线程资源清理和路径重定向。Python 文件在内存编译，PowerShell 以语法树解析。环境未安装 Ruff 或 Flake8，使用人工审阅和 AST 检查。
3. **P0/P1 修复与回归**。按下表收敛改动。测试在独立临时目录中使用空配置、虚构节点和正式渠道提供的核心。
4. **安全与体验**。核对依赖公告和实际打包版本，检查文件白名单、重定向路径、子进程参数、代理选择和脱敏。取样验证主题、引导、失败恢复、底栏、表格和订阅三个客户端的交互契约。
5. **生产构建**。使用项目的专用 Windows x64 构建环境从审计后的源码副本构建，执行根目录更新和回滚机制。对照 ZIP、解包目录与根目录程序。分别运行独立的无系统 Python 冒烟。
6. **版本与文档**。`pyproject.toml`、源码版本、README 和验收记录均标明 Beta 5 候选，保留历史文档的原版本。两个 Console 冒烟与根目录 GUI 的 PE 版本为 `1.3.0b5`。README 下载链接保留到已发布的 Beta 4。
7. **交付**。本报告记录本地候选及其实际校验值。报告在产物校验后定稿，ZIP 内的说明是同次构建的 `docs/acceptance.md`。

## 已修复的 P0 和 P1

| 级别 | 问题与修复位置 | 回归证据 |
| --- | --- | --- |
| P0 | 旧构建环境的 certifi 会将受影响的 CA 带入冻结包。`pyproject.toml:2,13–23` 提高 Requests 及其已有依赖的版本下限，并更新 Pillow、setuptools 构建范围。`scripts/windows/build_exe.py:160–186` 根据项目约束拒绝不合规的构建环境。 | `test_build_refuses_runtime_dependency_below_security_floor`，构建依赖实测、OSV 复扫、冻结包证书文件逐字节核对。 |
| P0 | 连续建立和销毁 Tk 测试窗口后，工作线程触发垃圾回收时可遇到 Tcl 原生中止。`src/nodeharbor/ui/common.py:27–35` 将变量监听限定在所属控件的存活周期，设置、来源和节点页统一解绑。`desktop.py:631–643` 关闭时释放页面控制器引用。 | `test_page_changes_detach_all_variable_traces` 检查三个页面离开后零残留监听。`tests/conftest.py` 在 Tk 测试所在主线程收尾，避免下一测试的工作线程回收已关闭窗口的对象。 |
| P1 | 初次启动遇损坏设置时可能无法打开窗口，另有首选客户端重启后回到默认值的问题。`src/nodeharbor/desktop.py:53–74,248–252` 提供启动恢复入口，并从保存设置恢复首选客户端。 | `test_bad_settings_opens_recovery_without_rewriting_configuration`、`test_restart_keeps_settings_sources_library_and_export_state`。 |
| P1 | 迁移导出遇到中断时会留下不完整的同名历史，导致重试碰撞。`src/nodeharbor/export_locations.py:118–175` 先在同卷临时目录完成复制与旧格式升级，再提交该代目录，保留原来的活动代和配置。 | `test_interrupted_relocation_can_retry_with_old_export_intact`。用含中文和空格的目标路径模拟复制中断，并验证重试。 |
| P1 | 核心候选文件、发布源码目录或导出路径可被重定向到不符合预期的位置。`src/nodeharbor/config.py:112–136` 核对自动发现的核心仍位于所选安装目录。`scripts/release.py:66–97,153–170` 在扫描或构建前排除重定向目录。`src/nodeharbor/storage.py:64–100,156–160`、`exporter.py:73–79` 与 `export_locations.py:123–141` 收紧导出目录、指针和锁文件边界。 | `test_linked_core_and_public_sources_are_rejected_before_use`，既有导出及发布隔离测试。Windows 无权限建立文件链接时，回归直接模拟重定向后的解析结果。 |
| P1 | 不符合结构的历史记录可能使导出按钮、迁移或显示回调失败。`src/nodeharbor/client_exports.py:40–71`、`ui/exports.py:117–125,190–204`、`ui/sources.py:422–431` 校验读取的字段类型。`storage.py:102–123` 和 `diagnostic_report.py:31–40` 对过深数据返回受控错误或记录状态。 | `test_malformed_reports_show_actionable_errors`、`test_deep_json_maps_to_safe_application_error`、诊断报告和导出页回归。 |
| P1 | 回环请求在某些下载路径仍可能发起代理候选回退。`src/nodeharbor/fetcher.py:93–106,148–166` 确保显式及自动代理都不用于回环请求。 | `test_loopback_failure_never_discovers_fallback_proxy`，既有环境变量代理回归和冻结程序回环测试。 |
| P1 | 恢复横幅只截断原错误，可能保留敏感字样。`src/nodeharbor/ui/activity.py:336–356` 按允许的原因类别生成摘要，保留对应恢复按钮。 | `test_failure_recovery_persists_until_closed_or_task_starts` 两个分支验证摘要和恢复动作，原始测试详情不会进入横幅。 |
| P1 | 销毁日志控件后的事件、重复绑定主题回调和本地服务线程启动失败会影响资源回收。`src/nodeharbor/ui/activity.py:393–400` 校验控件仍存活。`ui/theme.py:432–437` 移除旧绑定及 Tcl 命令。`ui/exports.py:259–282` 在服务启动失败时关闭套接字。 | `test_log_delivery_keeps_polling_when_log_widget_is_destroyed`、`test_restylings_replace_tcl_callbacks`、`test_copy_subscription_cleans_up_when_thread_cannot_start`。 |
| P1 | 原 EXE 冒烟把开发根目录已有的数据目录当成打包失败，且未校验 CLI 实际选用的数据根。`scripts/windows/check_exe.py:10–57` 区分两种验证模式，检查临时配置根和 CLI 输出，并使用独立回环测试。 | 解包目录与工作区根目录各 10 项冻结程序检查。 |

`ui/`、`storage.py`、`exporter.py` 及表内其他简写模块位于 `src/nodeharbor/`。

## 实测证据

| 检查 | 结果 |
| --- | --- |
| `python -B -m pytest -q -rs -p no:cacheprovider` | **352 通过，2 跳过，0 失败，86.37 秒**。两个跳过项分别在独立进程通过，见下表。最终运行无原生崩溃或回收告警。 |
| `python -B scripts/windows/check_ui.py` | **32/32**。100%、125%、150%、200% 各 8 个独立进程。 |
| `python -B scripts/windows/check_clients.py --format-only` | **7/7** 虚构协议的 v2rayN URI 与 Base64 往返通过。该步骤检查导出格式。 |
| `python -B scripts/windows/check_traffic.py --mihomo <测试核心> --upstream-mihomo <测试核心>` | 回环 Shadowsocks 实际流量通过。停止上游后请求失败，确认未直连兜底。 |
| 官方测试核心 | Mihomo v1.19.24 与 Xray v26.3.27 公开附件 SHA-256 均与上游一致。Mihomo、Clash-Verge-Rev、v2rayN 三种设置入口均通过实际核心身份校验、徽章更新和保存。两个桌面客户端的主程序使用临时占位文件。 |
| `python -B scripts/release.py --check` | 构建前隔离副本 **115** 个公开源码文件通过。报告加入后，最终公开清单 **116** 个文件通过。 |
| 语法和静态检查 | **81** 个 Python 文件在内存编译通过，覆盖 **45** 个应用模块和 **8** 个 Python 发布及检查脚本。两份 PowerShell 脚本均能解析，未运行系统计划任务脚本。 |
| 构建依赖复扫 `POST https://api.osv.dev/v1/querybatch` | 九个版本未返回命中。包括 Requests 2.34.2、urllib3 2.8.0、PyYAML 6.0.3、certifi 2026.11.20、PyInstaller 6.22.3、Pillow 13.0.0、setuptools 84.2.1、idna 3.20 和 charset-normalizer 3.5.2。构建环境 `pip check` 通过。 |
| `scripts/windows/build_exe.py`，Windows 专用解释器 `-B` 执行 | **通过**。同一构建入口经验收包装调用，以便遵守本轮禁读私有基线要求。扫描了 **1,030** 个解码模块与 **115** 个构建源码文件，ZIP **1,033** 个成员均通过完整性校验，根目录 **1,002** 个程序文件与构建产物一致。 |
| `python -B scripts/windows/check_exe.py <构建程序目录>` 与 `python -B scripts/windows/check_exe.py . --workspace-root` | 各 **10/10**。两次 `init`、`status`、`--version`、GUI 安装诊断、后台进程复用和取消均通过。使用临时应用数据目录。 |

最终全量中，同进程 Tk 初始化跳过的用例均使用 `python -B -m pytest -q -rs -p no:cacheprovider <用例>` 在单独的进程复测。

| 用例 | 独立结果 |
| --- | --- |
| `tests/test_core_and_desktop.py::test_switching_core_validates_settings_before_replacing_them` | 1 通过，1.40 秒。 |
| `tests/test_download_sources.py::test_public_catalog_page_remembers_selection_and_adds_disabled_urls` | 1 通过，1.20 秒。 |

早期完整运行中还出现过三项 Tk 跳过。最终版本的 `test_desktop_pages_search_and_settings`、`test_settings_does_not_overwrite_changes_from_another_window` 和 `test_node_filters_compose_and_export_copy_uses_client_file` 分别独立复测，均为 1 通过。

依赖公告来源为 [certifi GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)、[Pillow GHSA-22hg-r758-rrw9](https://github.com/advisories/GHSA-22hg-r758-rrw9)、[setuptools GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) 及 [OSV 查询接口](https://google.github.io/osv.dev/api/)。

### 本地最终产物

| 文件（仓库相对路径） | SHA-256 |
| --- | --- |
| `NodeHarbor.exe` | `cd02126e042a0c03e70c90578f34e5ae998b46af3d2b896193d858e87f265c8f` |
| `NodeHarbor.Console.exe` | `a70cebb9a2ff2e69ef126de53cba6ad5aea33a8055792225eaefd2523d2f6184` |
| `.release/windows-1.3.0b5-2620620a/NodeHarbor-1.3.0b5-windows-x64.zip` | `4cd107f61a124ef77adadfc8c728183504604b158cc8844b6cdb0407b6ff6c78` |

ZIP 共 20,540,659 字节。对应构建程序目录为 `.release/windows-1.3.0b5-2620620a/app/NodeHarbor`，审计源码快照为 `.release/nodeharbor-20261130T112313Z-ebbca312`。

## P2 与待清理清单

- **P2**。可进一步定期复核跨网络来源质量、Windows 多显示器缩放、IPv6 与完整协议流量。本次七协议检查覆盖格式，并实测回环 SS。当前证据未覆盖所有公网节点、UDP/QUIC 流量矩阵及全部客户端版本的实际导入。
- **P2**。本次使用 Windows Python 3.13 构建和测试。Python 3.10 仍属于运行范围，Windows 冻结构建因修复版本的 Pillow 需要 Python 3.11 或更新版本。OSV 结果对应检查时的已知记录。
- **疑似可清理**。在 `src/`、`scripts/`、`tests/` 范围发现 39 个已忽略的历史 `.pyc` 文件。它们未进入公开清单。
- **历史文档候选**。`docs/review-2026-10-27.md`、`docs/handoff-codex-ui-ux.md` 内容有历史价值，但与较新验收记录部分重复，可经确认后归档。截图仍被 README 引用。

本轮未删除任何公开文件。隐私审计只使用公开内容和通用特征，用户本机凭据未用于比对。公开源码中的来源地址是项目公开配置，验收节点与测试路径均为独立构造。

## 自 Beta 4 起的全部公开文件改动

本工作区没有 `.git`。以下依据 Beta 4 公开文件树与本地发布清单对比，忽略 Git 行尾转换。

- **修改 25 项**。`README.md`、`SECURITY.md`、`docs/acceptance.md`、`docs/releasing.md`、`pyproject.toml`、`scripts/release.py`、`scripts/windows/build_exe.py`、`scripts/windows/check_exe.py`、`src/nodeharbor/__init__.py`、`src/nodeharbor/client_exports.py`、`src/nodeharbor/config.py`、`src/nodeharbor/desktop.py`、`src/nodeharbor/diagnostic_report.py`、`src/nodeharbor/export_locations.py`、`src/nodeharbor/exporter.py`、`src/nodeharbor/fetcher.py`、`src/nodeharbor/storage.py`、`src/nodeharbor/ui/activity.py`、`src/nodeharbor/ui/common.py`、`src/nodeharbor/ui/exports.py`、`src/nodeharbor/ui/nodes.py`、`src/nodeharbor/ui/settings.py`、`src/nodeharbor/ui/sources.py`、`src/nodeharbor/ui/theme.py`、`tests/test_release.py`。
- **新增 5 项**。`docs/handoff-ux-polish.md`、`docs/handoff-release-audit.md`、`tests/conftest.py`、`tests/test_release_readiness.py`、`tests/test_ux_polish.py`。
- **删除 0 项**。
