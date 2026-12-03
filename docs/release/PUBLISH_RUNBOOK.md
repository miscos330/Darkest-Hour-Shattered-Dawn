# GitHub 与 Steam 创意工坊正式发布操作手册（等待实机验收通过后执行）

> **当前闸门状态**：全部离线校验、独立打包与发布文案已准备完毕；**在 `v1.0.0` 实机验收回执确认零阻塞前，请勿执行本手册中的推送、打标签或工坊上传命令。**

---

## 一、发布前前置确认（实机测试完成后）

1. 审阅 `v1.0.0` 实机回执，确认无 CTD、无核心功能回归与阻塞级 `error.log` 报错。
2. 如实机测试产生补丁修改，重跑全套校验与独立打包：
   ```powershell
   python -X utf8 tools/hash_baseline.py --verify
   python -X utf8 tools/test_tools.py
   python -X utf8 tools/ci_public_lint.py
   python -X utf8 tools/check_mod.py
   python -X utf8 tools/build_standalone_release.py
   ```
3. 将 `docs/release/GITHUB_RELEASE_v1.0.0.md` 中的 `[PENDING LIVE RUN ...]` 替换为实机验收摘要，并准备好 8–10 张 1920×1080 实机宣传截图。

---

## 二、GitHub 仓库初始化、推送、Release 与 Wiki 同步

> 建议公开仓库名：`Darkest-Hour-Shattered-Dawn`（可见性按需选 `--public` 或先 `--private` 复查后再公开）。

1. **检查待提交文件清单（确保零内部文档、零本地存档、零 3.66 GB 独立包混入）**：
   ```powershell
   git status --short
   ```
   确认仅包含 `.github/`、`.gitignore`、`README.md`、`README_EN.md`、`CHANGELOG.md`、`baseline/*.json`、`docs/DH_hooks.md`、`docs/wiki/`、`docs/workshop/`、`docs/release/`、`mod/`、`tests/harness/`、`tools/`。
2. **创建本地首个正式提交与版本标签**：
   ```powershell
   git add -A
   git status --short
   git commit -m "Release v1.0.0: Darkest Hour: Shattered Dawn (HOI4 1.20.*)"
   git tag -a v1.0.0 -m "Darkest Hour: Shattered Dawn v1.0.0"
   ```
3. **创建远端仓库并推送代码与标签**（`gh` CLI 已登录账号）：
   ```powershell
   gh repo create Darkest-Hour-Shattered-Dawn --public --source=. --remote=origin --description "Darkest Hour: Shattered Dawn — 1933 Total Conversion for Hearts of Iron IV 1.20.* (EN/CN Standalone)"
   git push -u origin main
   git push origin v1.0.0
   ```
4. **发布 GitHub Release（v1.0.0）**：
   ```powershell
   gh release create v1.0.0 --title "Darkest Hour: Shattered Dawn v1.0.0" --notes-file docs/release/GITHUB_RELEASE_v1.0.0.md
   ```
   *(注：独立整包约 `3.66 GB`，超过 GitHub Release 单文件 2 GB 限制，GitHub 仓库提供源码覆盖层与构建工具，玩家主分发渠道为 Steam 创意工坊。)*
5. **同步 GitHub Wiki（将 `docs/wiki/*.md` 推入 `<repo>.wiki.git`）**：
   - 先在 GitHub 网页端仓库 **Wiki** 标签页点击一次 **Create the first page** 初始化 Wiki 仓库，再在临时目录执行：
   ```powershell
   git clone https://github.com/<OWNER>/Darkest-Hour-Shattered-Dawn.wiki.git ../dhsd-wiki
   Copy-Item -Force docs/wiki/*.md ../dhsd-wiki/
   Set-Location ../dhsd-wiki
   git add -A
   git commit -m "Sync v1.0.0 bilingual documentation wiki"
   git push origin master
   ```

---

## 三、Steam 创意工坊独立单模组上传步骤

1. **确认本地独立包状态**：
   - 目录：`release_standalone/ShatteredDawn/`（内含完整 1933 基础层 + 中文层 + `mod/` 覆盖层 + `thumbnail.png` + `CREDITS_AND_ATTRIBUTION.md` + 零依赖 `descriptor.mod`）。
   - 本地启动描述文件：`release_standalone/dhge_standalone.mod` 已同步到 `Documents/Paradox Interactive/Hearts of Iron IV/mod/`。
2. **通过 HOI4 启动器上传**：
   - 打开 HOI4 启动器 → **所有已安装模组 → 上传模组**。
   - 选择 `Darkest Hour: Shattered Dawn`（指向 `release_standalone/ShatteredDawn`），核对缩略图、版本号 `1.0.0`、支持版本 `1.20.*` 与标签无误后执行上传（建议先设为 **仅好友/隐藏** 完成自订阅冷启动抽查，再切换为 **公开**）。
3. **完善工坊页面**：
   - 将 `docs/workshop/STEAM_WORKSHOP_CN.bbcode` 与 `docs/workshop/STEAM_WORKSHOP_EN.bbcode` 填入工坊简介。
   - 上传 8–10 张 1920×1080 实机截图并粘贴 GitHub 仓库与 Wiki 链接。
   - 将首次上传获得的 Steam Workshop ID 记录至发行说明与后续更新描述文件中。
