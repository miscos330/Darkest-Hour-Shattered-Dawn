# Darkest Hour: Shattered Dawn — 官方文档维基（v5.0.0 Gold）

欢迎来到 **至暗时刻：破碎黎明 (`Darkest Hour: Shattered Dawn`)** 官方中文/英文综合百科！本模组面向 **Hearts of Iron IV `1.20.*` (Operation Postern)** 打造，采用 **100% 零底座补丁独立单订阅架构**（`0` 外部依赖、`0` `base_patches`、`111` 项 `replace_path`、内置完整简中/英文双语本地化与中文字体），覆盖全部 **436 / 436 个静态 TAG**、**792 项科技（1917–1968+）**、**102 套双轨历史编制**、**9 张零轮询自定义地图模式**与 **120 张有声超级事件**。

## 十页核心维基导航

1. [安装、零补丁独立架构与兼容性](./Installation-and-Compatibility.md)
2. [欧洲与欧亚路线指南（7 大欧洲核心国 + 两德冷战 + 5 大次强 + 区域树 + 总督区）](./Path-Guides-Europe.md)
3. [亚太、美洲与中东非洲路线指南（中、红中、满、18 军阀、日、美 + 6 大次强 + 全球区域树）](./Path-Guides-Asia-Pacific.md)
4. [冷战 2.0、1933 直通跳板 2.0 与安理会五常议事厅](./Cold-War-2-and-Jumpstart-Guide.md)
5. [双轨坦克/飞机 DIY 设计器（1917–1968）与 102 套历史编制](./Equipment-Designer-and-HTD-Guide.md)
6. [六位一体闭环自动化、四槽调度与全维度 AI 2.0 革新](./Automation-and-AI-Overhaul.md)
7. [中日战局动态平衡与 1946 国共内战保底机制](./Sino-Japanese-War-Rebalance.md)
8. [核心系统、主权财政经济 3.0、9 张地图模式与 22 页路线指南 2.0](./Systems-and-Mechanics.md)
9. [自定义开局规则、官方伴侣子包生态与常见问题 FAQ](./Custom-Game-Rules-and-FAQ.md)

## v5.0.0 Gold 核心版本里程碑

> **测试状态说明**：**`v5.0.0 Gold` 当前已完成全量离线门禁、自动化单测与零补丁独立包构建，尚未在 `hoi4.exe` 内完成实机四路联测**；上一实机长跑基线为 `v4.9.1` 实测回执（全部 P1–P3 问题已在 `v5.0.0 Gold` 清零）。

- **全量零补丁独立架构（`base_patches = 0`）**：晋升 1,880 份底座文本/脚本/UI/本地化文件入 `mod/`，重映射 723 处历史引用并彻底退役 9 棵老旧底座大国树（`-992.6 KB`），分离 257 份 0 字节原版占位与 `assets_base_lock.json`（13,367 项媒体资产锁），移除全部硬编码盘符路径。
- **引擎四槽月度调度 + AI 2.0 性能优化**：将重度月/年度系统错峰派发至每月第 1 / 8 / 15 / 22 日；拆分 353 KB `DHGE_ai_templates_on_actions.txt` 为 19 组原生 `on_monthly_<TAG>` 钩子；彻底清除 `DH_on_monthly.txt`、`_DH_Production_Ground.txt` 与 `_War_Room_Event_scripted_gui.txt` 中的全部 `meta_trigger` 与 O(N²) 扫描。
- **冷战 2.0 与 1933 直通跳板 2.0 闭环**：永久移除旧 1936 剧本残留，统一冷战虚拟年份时钟（`global.DHGE_cw_virtual_year`）驱动全部 13 组危机、太空竞赛年代门控与 OPEC 石油张力；修复安理会五常提案者作用域、国共内战 1946.7 保底、朝鲜三八线静态 `DPR` 释放、德国战后四区兜底与五波非殖民化。
- **1967 装备 DIY 闭环 & 102 套双轨 HTD 历史编制**：补齐 4 款 1967/1958 DIY 底盘/机体（复合主战坦克、重型自行火炮、1961/1967 变后掠超音速战机）与 6 枚 1967 顶格模块；升级 `LPH` 默认防空导弹与相控阵雷达；全部 102 套历史编制（含 6 套 1967–1968 终极编制）双轨兼容模块化 DIY 与经典产线。
- **UI/UX 2.5、Path Guide 2.0、第 9 张 GDP 地图模式与美术闭环**：修复 `DHGE_ar_toast_window` 碰撞、收紧 `DHGE_auto_hub` 至 `648px`、收束经典顶栏至 `x >= -860`；全量本地化 `countrytechtreeview.gui` 全部 72 处硬编码中文并补全右栏支援连年份与双 `1956` 修正；升级 22 页滚动路线指南（105+ TAG 自动定位 + 实时状态）；新增第 9 张地图模式 `DHGE_gdp_wealth_map_mode`；合入 `F4` 突袭、`D-2b`、`C-4b`、`G-1` 横幅与 18/18 枚 1967–1968 专属科技图标。
