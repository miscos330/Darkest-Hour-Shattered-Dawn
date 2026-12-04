# Darkest Hour: Shattered Dawn v2.0.0 / 至暗时刻：破碎黎明 v2.0.0

HOI4 `1.20.*` · standalone, single subscription · English & Simplified Chinese
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The release package (about 1.87 GB) is too large for a GitHub release asset. Subscribe on the Steam Workshop, or build it locally with `python -X utf8 tools/build_standalone_release.py`.
> 发行包约 1.87 GB，超过 GitHub 附件上限。请在 Steam 创意工坊订阅，或用 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

## 中文

### 本版要点
- **全 MOD 美术重做（黑曜石·古铜风格）**：6,082 项贴图重新制作或调色，覆盖国策与民族精神图标、决议图标与横幅、科技图、超级事件与新闻配图、载入画、领袖与将领头像、法案图标、顶栏与政治面板 UI，以及大地图海面、国界、配色和地图中文字体。历史照片只做调色，不用 AI 改脸。
- **独立包瘦身**：从 3.66 GB 降到约 1.87 GB，玩法、音乐、3D 模型和地标全部保留，音效统一为 44.1 kHz 16-bit PCM。
- **第二幕冷战剧本**：新增三极、两极两种直接开局。
- **东亚新内容**：兰州「甘肃省政府」（GSU）、第十七路军（NWB）、东北抗联（NAJ，1933 年先称“东北人民革命军”，1936 年改名）、满洲国三幕五线重写树、全局非军事区（DMZ）引擎、国共三幕内战。
- **史实进程修复**：
  - 中日全面战争不再提前（实测 1937-07 开战）；
  - 意大利 1943 年政变、希腊“说不日”、泰法战争、福建事变等一批无门禁的宣战来源已加日期门禁；
  - 意大利、捷克与奥地利的担保链已修，德奥合并应和平完成；
  - 修正底包西班牙内战精神的 `cancel` 逻辑错误，西班牙内战双方不再加入阵营，英法也不会卷入；
  - 一批会提前弹出的纪年新闻已补上年份门禁。
- **AI 与运行稳定性**：日本等锁定编制的主要国恢复征兵（rc3 实测日本 8 套 AI 编制、179/237 个师在役）；清零 18 个飞机模型挂点缺失、MiG-3 `root` 报错与一批 DH 底座启动报错；修复 1,157 组被坏行截断的本地化词条。
- **本地化**：西班牙内战民族精神、法属印度支那 / 英属马来亚 / 埃及王国等国名改为中文和当时的称呼；满洲国元首头衔恢复为溥仪「执政」。

### 测试状态（请先读）
- v2.0.0 基于内部候选版 rc4 构建。上一候选版 rc3 已实机跑过 1933-01 → 1939-01 的史实观察局和第二幕两种开局，**零崩溃**。中日开战日期、日本编制、苏联与菲律宾报错清零都已在实机中确认。
- rc4 针对 rc3 发现的问题做了修复：1938 年德奥开战导致二战提前、西班牙共和国加入同盟国、飞机挂点报错、保加利亚 1934 年政变新闻提前弹出。**这些修复尚未实机复测**，1939 年 9 月以后的二战进程也还没有跑过。
- 已知问题：
  - error.log 里仍会出现 `create_division_template_command` 报错（引擎与底包固有，不影响运行）；
  - 夏季北海海面偏灰；
  - 观察局里出现过中共 1939 年向日本投降，与史实不符；
  - v1.0.0 的存档不保证能继续，建议新开局。

## English

### Highlights
- **Full art overhaul (obsidian & bronze style)**: 6,082 textures redrawn or regraded, covering focus and spirit icons, decision icons and banners, tech pictures, super-event and news pictures, loading screens, leader and general portraits, law icons, the top bar and politics UI, plus the map sea, borders, country colours and the Chinese map font. Historical photos are colour-graded only; no AI face edits.
- **Smaller package**: from 3.66 GB down to about 1.87 GB with all gameplay, music, 3D models and landmarks kept; sound effects normalised to 44.1 kHz 16-bit PCM.
- **Act II Cold War scenario**: two new direct starts, tripolar and bipolar.
- **New East Asia content**: Lanzhou Gansu Provincial Government (GSU), the 17th Route Army (NWB), the Northeast Anti-Japanese United Army (NAJ, named Northeast People's Revolutionary Army until 1936), a rewritten three-act Manchukuo tree, a global demilitarised-zone engine, and a three-act KMT–CCP civil war.
- **Historical pacing fixes**:
  - the full Sino-Japanese War no longer starts early (live test: July 1937);
  - ungated war sources such as the 1943 Italian coup, Greek Oxi Day, the Franco-Thai war and the Fujian Incident are now date-gated;
  - the Italian/Czech guarantee chain around Austria is fixed, so the Anschluss should stay peaceful;
  - a base-game logic bug in the Spanish Civil War spirit's `cancel` block is fixed, so neither Spanish side joins a faction and Britain/France are not dragged in;
  - dated news that fired too early now has year gates.
- **AI and stability**: locked-template majors such as Japan recruit again (rc3 live test: 8 AI templates, 179 of 237 divisions active); 18 aircraft models with missing attachment nodes, the MiG-3 `root` error and a batch of base-game startup errors are cleared; 1,157 localisation keys lost to malformed lines are restored.
- **Localisation**: Spanish Civil War spirits translated; period names for French Indochina, British Malaya and the Kingdom of Egypt; Manchukuo's head of state is again Puyi as Chief Executive (执政).

### Testing status (please read)
- v2.0.0 is built from internal candidate rc4. The previous candidate rc3 was live-tested with a historical observe run from 1933-01 to 1939-01 plus both Act II starts, with **zero crashes**. The Sino-Japanese War date, Japanese templates and the Soviet/Philippine error fixes were confirmed in-game.
- rc4 fixes the rc3 findings (a 1938 German–Austrian war that started WWII early, the Spanish Republic joining the Allies, aircraft attachment errors, the Bulgarian 1934 coup news firing early). **These fixes have not been re-tested in-game**, and WWII after September 1939 has not been run yet.
- Known issues:
  - `create_division_template_command` lines still appear in error.log (engine/base-game behaviour; harmless);
  - the summer North Sea looks greyish;
  - one observe run saw the CCP capitulate to Japan in 1939, which is not historical;
  - v1.0.0 saves are not guaranteed to load; start a new game.

## Credits / 致谢
Darkest Hour (base framework and map) and Darkest Hour CN (base Chinese localisation and fonts). The New Order: Last Days of Europe inspired some mechanics such as subject autonomy levels; none of its files were copied. Full list: `CREDITS_AND_ATTRIBUTION.md` in the package.
