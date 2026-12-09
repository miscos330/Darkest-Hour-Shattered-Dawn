# GitHub 与 Steam 创意工坊正式发布操作手册（`v4.8.1`）

> **当前闸门状态**：`v4.8.1`（`v480_live` P1–P3 闭环、100% 纯模块化坦克/飞机 DIY + 120 项启动日志清零、中国/欧战/西战平衡与 `Art-Batch E/F` 实装）离线门禁就绪；**在 `v481_live` 实机复测通过或明确下达发布指令前，请勿执行推送、打标签或工坊上传命令。**  
> **公开基线**：`origin/main` = `9317a32`（`v3.0.3`）｜**Steam Workshop 条目 ID**：`3849924516`

---

## 一、发布前最终核对（终测通过后）

1. 审阅 `tests/runs/v430_live/` 实机回执，确认零 CTD、零阻塞级脚本报错，且日本分期国策树、日苏八月风暴、保匈入轴、东线 1942 莫斯科防线、维希北非/火炬登陆与 Batch D-1 头像/SGUI 全部验收通过。
2. 如有最后补丁改动，重跑全套 7 项离线门禁：
   ```powershell
   Set-Location 'D:\Dev\DH-Germany-Expanded'
   python -X utf8 tools/build_standalone_release.py --preserve-base
   python -X utf8 tools/check_mod.py
   python -X utf8 -m unittest tools/test_tools.py
   python -X utf8 tools/ci_public_lint.py
   python -X utf8 tools/hash_baseline.py --verify
   python -X utf8 tools/check_121_drift.py
   ```
3. 将 `docs/release/GITHUB_RELEASE_v4.4.0.md`、`docs/workshop/STEAM_WORKSHOP_CN.bbcode`、`docs/workshop/STEAM_WORKSHOP_EN.bbcode` 与 `CHANGELOG.md` 中的“待终测”字样更新为 `v440_live` 实测摘要并提交。
4. 确认工作区干净（`git status --short` 为空），且无任何 gitignored 交接单、存档或 1.89 GB 独立包被追踪。

---

## 二、GitHub 推送、Release 与 Wiki 同步

1. **推送 `main` 并打 `v4.4.0` 附注标签**：
   ```powershell
   Set-Location 'D:\Dev\DH-Germany-Expanded'
   git status --short
   git tag -a v4.4.0 -m "Darkest Hour: Shattered Dawn v4.4.0 (HOI4 1.20.*)"
   git push origin main
   git push origin v4.4.0
   ```
2. **创建 GitHub Release**：
   ```powershell
   gh release create v4.4.0 `
     --title "Darkest Hour: Shattered Dawn v4.4.0" `
     --notes-file docs/release/GITHUB_RELEASE_v4.4.0.md
   ```
   *(独立整包约 `1.9 GB`，超过 GitHub 附件推荐上限，玩家主分发渠道为 Steam 创意工坊 `3849924516`。)*
3. **同步 GitHub Wiki**（在临时目录 `D:\Work\` 操作，勿在源码目录留副本）：
   ```powershell
   git clone https://github.com/miscos330/Darkest-Hour-Shattered-Dawn.wiki.git D:\Work\dhge-wiki
   Copy-Item -Force D:\Dev\DH-Germany-Expanded\docs\wiki\*.md D:\Work\dhge-wiki\
   Set-Location D:\Work\dhge-wiki
   git add -A
   git commit -m "Sync v4.4.0 bilingual wiki"
   git push origin master
   ```

---

## 三、Steam 创意工坊增量更新（条目 `3849924516`）

1. **先备份线上旧版简介**（参考 `tests/runs/release_v303/backup_live_v200_*.bbcode`），确保可随时回滚。
2. **校验本地独立包**：
   ```powershell
   python -X utf8 tools/build_standalone_release.py --verify-only --version 4.8.1
   ```
   确认 `release_standalone/ShatteredDawn/descriptor.mod` 中 `version="4.8.1"`、`supported_version="1.20.*"`、0 依赖、`replace_path`、`thumbnail.png` `< 1 MB`。
3. **上传内容**：
   - **方式 A（SteamCMD）**：参考 `tests/runs/release_v303/update_v303.vdf` 生成 `v4.3.0` VDF（`publishedfileid "3849924516"`、`contentfolder "D:\Dev\DH-Germany-Expanded\release_standalone\ShatteredDawn"`、`previewfile "D:\Dev\DH-Germany-Expanded\release_standalone\ShatteredDawn\thumbnail.png"`），写明简要 `changenote` 后执行 SteamCMD 上传。
   - **方式 B（HOI4 启动器）**：在启动器 → 所有已安装模组 → 上传模组 中选择指向 `release_standalone/ShatteredDawn` 的独立条目更新。
4. **更新中/英文工坊页面简介**：粘贴 [STEAM_WORKSHOP_CN.bbcode](../workshop/STEAM_WORKSHOP_CN.bbcode) 与 [STEAM_WORKSHOP_EN.bbcode](../workshop/STEAM_WORKSHOP_EN.bbcode)，并保存发版回执到 `tests/runs/release_v403/`。

---

## 四、应急回滚
- GitHub：保留 `v3.0.3` 标签（`9317a32`）与历史 Release，绝不强推覆盖历史。
- Steam 创意工坊：可在工坊“改动说明/版本历史”回退简介，并以 `v3.0.3` 归档包重新上传覆盖 `3849924516`。
