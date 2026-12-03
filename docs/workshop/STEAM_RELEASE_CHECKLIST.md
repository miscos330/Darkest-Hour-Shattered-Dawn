# Steam Workshop 独立单模组发布清单（v1.0.0）

## 1. 离线构建与单订阅打包闸门（已全部通过）
- [x] `python -X utf8 tools/hash_baseline.py --verify` 退出码 `0`（30 DH + 2 DH CN 无漂移）
- [x] `python -X utf8 tools/test_tools.py` 全部 26 项单元测试通过（含历史锁定、工期门控、手绘图标、精神图标去扁平化、AI 模板白名单保真、UI dirty 刷新、零遗留外链与自动贸易全部回归守卫）
- [x] `python -X utf8 tools/ci_public_lint.py` 退出码 `0`（括号平衡、UTF-8 BOM、22,593 EN/CN 对齐、公开文本 0 禁忌词）
- [x] `python -X utf8 tools/check_mod.py` 退出码 `0`（`mod_files=1112, new_focuses=4583, loc_en=22196, loc_cn=22196, hooks=72, errors=0, warnings=0`）
- [x] `python -X utf8 tools/build_standalone_release.py` 构建并校验 `release_standalone/ShatteredDawn/`（`23,152` 文件、`3,660.9 MB`、`dependencies=0`、`replace_paths=95`、`1,111` 覆写文件逐一 SHA-256 核对通过）
- [x] `mod/thumbnail.png` 核验通过（`600×600 RGB`，`515,000 级（< 1 MB）` 字节 `< 1 MB`，已同步至 `release_standalone/ShatteredDawn/thumbnail.png`）

## 2. 实机验收闸门（HOI4 `1.20.1.0` — 待实测回执通过后勾选）
- [ ] 使用 `release_standalone/dhge_standalone.mod` **单独挂载（0 其他模组）**完成冷启动、选国、进图与 `1933 → 1942-01` 观察局，确认零 CTD
- [ ] 核实 AI 指挥链与战区大改生效：`create_division_template_command = 0`、`memfile:31 = 0`、24 师集团军整编（不再出现 1 师散兵条）、日军优先登录上海/青岛再推进广东、德军 1941 正常发起并推进巴巴罗萨、德/苏/日/中陆空军力均衡
- [ ] 核实全球国策历史保真与重做生效：历史模式 `1933 → 1942` 零魔幻架空乱入（含西班牙 `SPA → SPN` 内战正常衔接）、政治转折筹备决议与特殊分支门控正常、全 39 棵树 100% 经典手绘国策图标零缺失、中国 6 大结构性减益生效且实力回到史实压制区间、德国附庸/专员辖区/丹麦/奥地利释放或傀儡后自动挂载 16 国策柏林协同分支
- [ ] 核实德国玩家 `1933 → 1934-01` 五位一体自动化全部生效：贸易法 50 PP 切换至出口优先 + 钢盈余 + 民工占用 `<=30%`、后台托管科研双槽激活且有科技竣工、自动建设落地 `>=2` 座建筑（`DHGE_AC_DONE`）、自动生产常驻统筹增益与新线生效
- [ ] 核实图 1/2/3 视觉与前端全面重制生效：160 枚手绘透明剪影精神图标（零扁平盾牌）、16 页路线指南自由切换、单一 `至暗时刻：破碎黎明 (1933.1.1)` 剧本界面与 16 国精选选国界面（零 DH 外链与旧文案）、40 个超级事件专属音效与零早期误弹
- [ ] 核实首日零旧版欢迎弹窗、按 `Esc` 顺畅进暂停菜单、暂停菜单已隐藏「游玩概览」按钮且无乱码

## 3. 工坊素材与上传步骤（等待第 2 节全部勾选后再执行）
1. **截图素材清单（建议从实机验收中准备 8–10 张 1920×1080 无遮挡实机截图）**：
   - 主菜单独立品牌封面（含清晰左下中文版本 `至暗时刻：破碎黎明 v1.0.0`）与纯净暂停菜单新徽标
   - 1933 选国界面（8 大核心国肖像卡 + 8 个特色精选强国）与 1933 首日路线分流历史事件弹窗
   - 德国 / 中华民国 / 波兰 / 满洲国四幕高密度国策树全景
   - 6 标签页 `Auto Hub` 五位一体自动化总控台（总览 + 自动贸易页）
   - 民主国家国会法案表决台 / 嵌入式议事台 + 权力平衡面板
   - 档案馆风超级事件海报弹窗与 16 页 `破碎黎明` (`Shattered Dawn`) 路线指南画廊
   - 30 可创立国家决议面板与 1941 大战实景战线截图
2. **启动器上传**：
   - 在 HOI4 启动器 → **所有已安装模组 → 上传模组** 中选择指向 `release_standalone/ShatteredDawn` 的独立模组条目。
   - 核对封面 `thumbnail.png` 正常显示、名称为 `Darkest Hour: Shattered Dawn`、支持版本 `1.20.*`、依赖项为空。
3. **工坊页面文案与标签**：
   - 主简介粘贴 `docs/workshop/STEAM_WORKSHOP_CN.bbcode` 与 `docs/workshop/STEAM_WORKSHOP_EN.bbcode`（推荐中英双语分区排版）。
   - 标签勾选与 `descriptor.mod` 保持一致（Alternative History / Events / Gameplay / Graphics / Historical / Ideologies / Map / Military / National Focuses / Sound / Technologies / Translation）。
   - 首次上传后，将生成的 `remote_file_id` 回填记录用于后续增量更新。
4. **分发合规提醒**：面向公开 Steam 创意工坊公开发布整包前，请自行确认底层地图与基础资源资产的公开分发授权合规性。
