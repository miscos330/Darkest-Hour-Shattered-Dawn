# 安装、独立单订阅架构与兼容性（v1.0.0）

## 玩家安装步骤（仅需 1 个模组）

1. 在 [Steam 创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) 订阅 **`Darkest Hour: Shattered Dawn`（至暗时刻：破碎黎明）**。
2. 确认《钢铁雄心 IV》版本为 **`1.20.*`**（Operation Postern）。
3. 在启动器新建干净的播放集（Playset），**仅启用本模组一个条目**——无需再订阅或挂载任何前置大包或外部汉化包。
4. 直接在启动器语言栏选择 **简体中文** 或 **English** 即可进入游戏。

## 为什么采用独立单订阅打包？

- 发行包内已完整整合 1933 剧本、地图、完整中文与英文本地化、支持完整汉字显示的中文字体、独立主菜单/暂停菜单视觉资产，以及全部 **95 项 `replace_path`** 隔离规则，避免因多模组排序错误、底座版本不匹配或汉化冲突导致的报错与乱码。
- 请勿将本独立发行包与其他大型总转化模组、旧版底座或外部地图/界面模组同时勾选。

## 开发者从源码校验与构建独立包

```powershell
# 离线快速校验（不依赖本机 Steam 目录）
python -X utf8 tools/test_tools.py
python -X utf8 tools/ci_public_lint.py

# 全量本地门禁校验与零依赖独立单订阅构建
python -X utf8 tools/hash_baseline.py --verify
python -X utf8 tools/check_mod.py
python -X utf8 tools/build_standalone_release.py
```

构建产物输出至 `release_standalone/ShatteredDawn/` 及本地单模组启动文件 `release_standalone/dhge_standalone.mod`，并自动执行全部覆盖层文件的逐一 SHA-256 核对。
