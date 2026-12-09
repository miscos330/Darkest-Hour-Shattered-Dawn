# 安装、零补丁独立架构与兼容性（v5.0.0 Gold）

## 玩家安装步骤（单订阅开箱即玩）

1. 在 [Steam 创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) 订阅 **`Darkest Hour: Shattered Dawn`（至暗时刻：破碎黎明）**。
2. 确认《钢铁雄心 IV》版本为 **`1.20.*`**（Operation Postern）。
3. 在启动器新建干净播放集（Playset），**仅启用本模组**（可选额外叠加下方官方轻量化伴侣子包），无需挂载旧版底座或外部汉化包。
4. 在启动器语言栏选择 **简体中文** 或 **English**，直接开启 1933 剧本（或通过自定义规则启动直通跳板 2.0）。

## v5.0.0 零补丁独立架构说明

- 自 `v5.0.0 Gold` 起，全部文本、脚本、事件、国策、UI、本地化与核心定义已完整自主归口于本仓库 `mod/`，**`base_patches = 0`**，内置全部 **`111` 项 `replace_path`** 隔离规则与 257 份原版空占位声明，杜绝任何版本漂移或排序冲突。
- 主发行包体积严控于 **`< 1.92 GB`**，**零 `.dll/.exe/.ps1` 可执行脚本**，100% 符合联机校验与 Steam 工坊规范。
- **DLC 兼容性**：完整适配 *No Step Back*（NSB 坦克设计器）、*By Blood Alone*（BBA 飞机设计器）、*Man the Guns*（MtG 舰船设计器）与 *Götterdämmerung*（设施与特别计划）；未持有 NSB/BBA 的玩家自动无缝运行经典固定装备产线与 102 套经典模式 HTD 编制。

## 官方可选伴侣子包（铁人/联机兼容）

1. **Companion #1 — Official Radio & Voice Pack**：独立音轨与历史电台扩展（纯音频，不改校验码）。
2. **Companion #2 — Colored Railways & FPS Map**：彩色铁路与轻量化地图性能优化（纯视觉/着色器，铁人与联机安全）。

> 请勿将本模组与其他大型总转化模组、旧版 1933 底座或第三方科技/地图大改同时勾选。

## 开发者本地构建与全门禁命令

```powershell
# 离线单测与公开文档/本地化静态检查
python -X utf8 -m unittest tools.test_tools
python -X utf8 tools/ci_public_lint.py

# 全量静态守卫、1.20 漂移校验与零补丁独立包构建
python -X utf8 tools/check_mod.py
python -X utf8 tools/check_121_drift.py
python -X utf8 tools/build_standalone_release.py --version 5.0.0 --preserve-base
python -X utf8 tools/build_standalone_release.py --verify-only --version 5.0.0

# 可选：外置构建官方伴侣子包（不增加主包字节）
python -X utf8 tools/build_companion_submods.py
```
