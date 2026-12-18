# Darkest Hour: Shattered Dawn v6.2.0

面向 Hearts of Iron IV `1.20.*` 的独立单订阅总转化模组。本版新增第三个开局剧本——1950 年「破碎秩序：三极黑太阳」，为 34 个国家补齐 1946 年战后历史，为 6 个冷战支点国家打造专属国策树，并把冷战军工组织扩充到 32 家；根据创意工坊评论，顶栏入口合并为一个「破碎黎明」按钮打开的战略中枢，决议栏精简一半以上，10 条路线改为四段式转换。v6.1.0 及更早的改动见 [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md)。

## 更新内容

- **新剧本：1950「破碎秩序：三极黑太阳」**：
  - 剧本选择界面新增 1950 年 1 月 1 日开局，与 1933 年、1946 年开局并列，开局剧本从 2 个增至 3 个；
  - 这是一条架空线：轴心国赢得二战五年后，大日耳曼帝国、大日本帝国与美国领导的「跨洋自由同盟」形成三极核冷战。德国的继承人暗中备战，勃艮第教团国不受柏林节制，阿尔汉格尔斯克—阿斯特拉罕线以东的俄罗斯碎裂为多个军阀政权，日本共荣圈悬在东京投机泡沫之上；
  - 可选 16 国：8 个核心势力（德国、日本、美国、勃艮第教团国、意大利、朱可夫的全俄红军西北方面军、南京国民政府、广东财阀特区）与 8 个前线势力（鄂木斯克全俄决死复仇同盟、渥太华流亡英国政府、重庆国民政府、不列颠帝国专员辖区、莫斯科专员辖区、中非帝国总督辖区、南非联邦、托木斯克—库兹巴斯民主共和国），各有开局说明、开局国策与国家精神；
  - 5 棵 1950 专属国策树，共 60 项国策：渥太华流亡英国、重庆国民政府，以及北美分治规则下的落基山中立缓冲带、北美帝国专员辖区与太平洋美利坚合众国；
  - 新开局规则「1950 北美地缘格局」：默认保持完整的美国作为三极之一；也可以改为北美三分（东部帝国专员辖区 / 落基山中立缓冲带 / 西海岸太平洋合众国），并解锁三棵北美国策树。
- **1946 全球历史与冷战支点国策**：
  - 34 国补齐 1946 年 1 月 1 日的政体、政党支持率、科研槽、战后科技基线与国家元首：西班牙、土耳其、菲律宾、荷属东印度、加拿大、澳大利亚、新西兰、南非、荷兰、比利时、挪威、丹麦、瑞典、葡萄牙、墨西哥、巴西、阿根廷、智利、哥伦比亚、秘鲁、委内瑞拉、玻利维亚、伊朗、伊拉克、沙特、阿曼、阿富汗、埃塞俄比亚、摩洛哥、比属刚果、暹罗、马来亚、蒙古、西藏；
  - 6 棵冷战支点国策树，每棵 12 项、共 72 项，中英双语：西班牙（马德里协定与经济稳定计划 / 伊比利亚堡垒）、土耳其（海峡危机、杜鲁门主义与北约南翼 / 凯末尔不结盟）、菲律宾（1946 年独立、中吕宋清剿与马尼拉条约 / 亚洲自主）、荷属东印度（林牙椰蒂协定 / 荷印军治安整编）、奥地利（四国管制、马歇尔计划复兴与 1955 年《国家条约》）、保加利亚（季米特洛夫五年计划、经互会电子工业 / 巴尔干联邦构想）。这些树只在雅尔塔冷战格局下启用，不影响 1933 年开局；
  - 存读档清理：轴心胜利线才用到的德国内战与勃艮第动态角色改为需要时才生成，南非轴心代理战争国策树不再出现在雅尔塔和多极冷战开局，减少原生 1946 存档读档时的角色模板报错。
- **战略中枢与决议栏精简（根据创意工坊评论改进）**：
  - **战略中枢**：顶栏原来的一排入口合并成一个「破碎黎明」按钮，点开就是战略中枢，有国政、财政、附庸、冷战、自动化、资料六个标签页。法律、利益集团、内阁、财政与企业合同（79 项）、冷战行动（38 项）和附庸扶植（551 项）改在中枢里操作；附庸页按地区筛选、分页列出当前可以扶植的附庸（共收录 1,044 个附庸选项）。花费和冷却与原决议相同，AI 照旧使用原决议。
  - **决议栏精简**：开局时决议栏的行数减少一半以上；1946、1950 开局不再出现 1930 年代的决议；盟友与从属国指令默认收起，可在附庸页打开；删去 7 条只用来打开窗口的决议，两套自动财政合并为一套。
  - **路线转换改为四段式**：德国的保卫共和、工人起义、国防军密谋、元首继承、第二次革命，苏联的反布尔什维克密谋，以及军阀的国是会议、帝国专员辖区的地下抵抗、东北的敌后根据地和美国的南北危机，共 10 条路线改为先筹备、积累支持度再转换：支持度 70 以上和平过渡，40–69 只能强行夺权并引发内战，中途放弃要损失稳定度。开局规则「路线转换」可以切回旧版的一键入口。非史实模式下，每局约有四分之一的几率允许德国 AI 尝试另一条路线。
  - **放弃类选项不再返还政治点数**：「放弃」「维持现状」这类选项不再返还政治点数，改为扣稳定度；波兰、埃塞俄比亚和军阀线上越点越赚的决议也一并修正，共 9 处。
  - **触发条件修正**：魏玛与红色路线只在 1933 年开局出现；北约、华约与占区合并对玩家和 AI 使用同一个时间门槛；雅尔塔与波茨坦会议只保留一套；修复反共产国际协定标记拼写、塔吾兰与贝尔湖事件发错国家等问题。
  - **文本重写**：重写开局向导、书签、国家卡片、路线指南和决议类别说明；清理了大部分括号里的州编号、套话和开发用语；改写傀儡说明，补写占位的国策描述，缩短过长的国策名。
  - **图标与界面**：修好德国 1933 国策树的重叠，互斥连线不再穿过其他国策；补齐或更换缺失、错用的决议图标、事件图、军官头像和精神图标；顶栏的模组入口只保留一个按钮，并重新调整了位置；「大萧条」类别从 1946 年起显示为「复员与失业」（1940–1945 年为「战时失业」）。
  - **报错大幅减少**：修复双肖像效果查询尚未生成人物的问题，1950 开局当天的 error.log 从约 10 万行降到 89 行，并消除 384 个动态 token 的同步警告。
- **冷战军工组织**：
  - 新增 16 家，共 32 家：日本川崎航空、意大利菲亚特航空/意大利航空工业与芬坎蒂尼船厂、印度斯坦航空（HAL）与马扎冈船厂、以色列航空工业（IAI）与以色列军事工业（IMI）、埃及赫勒万航空与阿拉伯工业组织、瑞典萨博与博福斯、加拿大阿弗罗、澳大利亚联邦飞机公司（CAC）、巴西航空工业/恩格萨、西班牙 CASA、土耳其 MKEK/格尔居克船厂、波兰梅莱茨飞机厂（PZL-Mielec）；
  - 同时补全冷战装备类型的 AI 选用权重。
- **性能**：
  - AI 突袭规划间隔由模组原先的 21 天调为 60 天（原版 1.20.2 默认 45 天），并放慢海军目标、外交请求、增援请求与前线指挥刷新等 AI 例行评估；
  - 1946–1964 年和平时期给 AI 控制的中小国与附属国的常备军设软上限，开战或 DEFCON ≤ 2 时立即解除，选择「不限兵力」规则时不生效；
  - 自定义地图模式的周检在和平时期加 14 天冷却。
- **修复**：
  - 第三幕反游击作战 2.0 的三项决议只作用于确有抵抗活动的非核心州；
  - 生产线界面的「过时装备」角标改为不含文字的通用升级箭头，中文界面不再显示英文「Outdated」字样；
  - 新闻事件窗口标题的位置与宽度修正。
- **规模**：开局剧本 2 → 3（1933、1946、1950）；国策树 166 → 177；自定义国策 14,359 → 14,491；冷战军工组织 16 → 32；补齐 1946 年历史的国家 +34。

## 注意事项

- 新开一局时，贸易面板上的按钮已经显示「隐藏顶栏资源条」，但顶栏还没有资源条，要连点两次才会出现。之后可以正常切换。
- 在 1933 年的局里用「次日快开：1946年雅尔塔格局（历史冷战）」跳入冷战时，受引擎限制，顶栏日期仍按 1933 年显示。想要真实的 1946 年日历，请直接选 1946「雅尔塔冷战」剧本。
- 战略中枢（顶栏「破碎黎明」按钮）开着时，按钮能否点击不会自动更新，点「刷新」、切换标签或重新打开中枢即可；按 Esc 不会关闭中枢，请点右上角的 ×。
- **旧存档不兼容：v6.2.0 改动了剧本、国策、历史设定和开局事件，v6.1.0 及更早版本的存档无法继续，请开新局。**

## 安装

1. 在 Steam 创意工坊订阅 [Darkest Hour: Shattered Dawn](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)（无需其他前置或汉化）。
2. 启动器确认游戏版本 1.20.*，在干净播放集中只勾选本模组。
3. 选择语言，新开一局。

完整整合包超出 GitHub 附件上限，请通过创意工坊获取。

---

## What's new in v6.2.0

A third start — the 1950 "Shattered Order" scenario — plus 1946 postwar histories for 34 countries, dedicated focus trees for 6 Cold War pivot countries, and 32 Cold War MIOs. Based on Workshop feedback, the top-bar entries become one "Dashboard" button that opens a strategy hub, the decision panel is less than half as long, and 10 paths now change in four stages. Earlier changes are in [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md).

- **New start: 1950 "Shattered Order"**:
  - the scenario screen gains a 1 January 1950 start next to 1933 and 1946, taking the number of starts from 2 to 3;
  - it is an alternate history: five years after an Axis victory in the Second World War, the Greater Germanic Reich, Imperial Japan and the US-led Trans-Oceanic Free Alliance face off in a three-way nuclear Cold War. Germany's heirs quietly prepare for a succession struggle, the Order-State of Burgundy answers to no one in Berlin, Russia east of the Arkhangelsk–Astrakhan line is split among warlord states, and Japan's Co-Prosperity Sphere sits on top of a Tokyo speculative bubble;
  - 16 selectable countries: 8 core powers (Germany, Japan, the United States, the Order-State of Burgundy, Italy, Zhukov's Northern Red Army Front, the Nanjing government and the Guangdong corporate state) and 8 frontline powers (the All-Russian League of Vengeance in Omsk, the British government-in-exile in Ottawa, Chongqing China, Reichskommissariat Britannien, Reichskommissariat Moskowien, Reichskommissariat Zentralafrika, South Africa and the Central Siberian Republic in Tomsk), each with its own briefing, opening focuses and national spirits;
  - 5 dedicated 1950 focus trees with 60 focuses: the exiled British Crown in Ottawa, Chongqing China, and — under the partitioned North America rule — the Rocky Mountain Neutral Zone, Reichskommissariat Nordamerika and the Pacific States of America;
  - new game rule "1950 North America Geopolitics": by default the United States stays whole as the third pole; alternatively North America is partitioned (eastern Reichskommissariat / Rocky Mountain Neutral Zone / West Coast Pacific States), which unlocks the three North American trees.
- **1946 global histories and Cold War pivot trees**:
  - 34 countries get 1 January 1946 governments, party popularity, research slots, postwar technology baselines and heads of state: Spain, Turkey, the Philippines, the Dutch East Indies, Canada, Australia, New Zealand, South Africa, the Netherlands, Belgium, Norway, Denmark, Sweden, Portugal, Mexico, Brazil, Argentina, Chile, Colombia, Peru, Venezuela, Bolivia, Iran, Iraq, Saudi Arabia, Oman, Afghanistan, Ethiopia, Morocco, the Belgian Congo, Siam, Malaya, Mongolia and Tibet;
  - 6 Cold War pivot focus trees of 12 focuses each (72 in total, English and Chinese): Spain (Pact of Madrid and the Stabilization Plan / Iberian fortress), Turkey (Straits crisis, Truman Doctrine and NATO's southern flank / Kemalist non-alignment), the Philippines (1946 independence, the Central Luzon campaign and the Manila Pact / Asian self-reliance), the Dutch East Indies (Linggadjati Agreement / KNIL security reorganisation), Austria (Allied occupation, Marshall Plan recovery and the 1955 State Treaty) and Bulgaria (Dimitrov's five-year plan, Comecon electronics / a Balkan federation). They only activate in the Yalta Cold War setting and do not touch 1933 starts;
  - save/reload clean-up: the German civil war and Burgundy characters used only by the Axis-victory line are now created when needed, and the Axis South African proxy war tree no longer appears in Yalta or multipolar Cold War starts, cutting down character template errors when reloading native 1946 saves.
- **Strategy hub and a shorter decision panel (from Workshop feedback)**:
  - **Strategy hub**: the row of top-bar entries is merged into one "Dashboard" button that opens the strategy hub, with six tabs: Politics, Finance, Subjects, Cold War, Automation and Library. Laws, interest groups, cabinet, finance and company contracts (79 actions), Cold War actions (38) and subject creation (551) are now done from the hub; the Subjects tab lists the subjects you can release right now, with region filters and paging (1,044 subject options in all). Costs and cooldowns match the old decisions, and the AI still uses the decisions.
  - **Shorter decision panel**: the decision panel at the start of a game is less than half as long; 1930s decisions no longer appear in the 1946 and 1950 starts; ally and subject orders are hidden until you turn them on in the Subjects tab; 7 decisions that only opened a window are gone, and the two automatic finance systems are merged into one.
  - **Four-stage path changes**: ten paths — Germany's Defend the Republic, Workers' Uprising, The Army Conspiracy, The Succession and The Second Revolution, the Soviet Anti-Bolshevik Plot, the warlords' National Affairs Conference, the Reichskommissariat Underground, Bases Behind the Lines in Manchuria and the US Sectional Crisis — now need preparation and support: 70 or more gives a peaceful transition, 40–69 only allows a seizure of power that starts a civil war, and giving up costs stability. The "Path Changes" game rule brings back the old one-click entries. With non-historical AI, about one game in four lets the German AI attempt a different path.
  - **Give-up options no longer refund political power**: "give up" and "keep the status quo" options no longer refund political power and cost stability instead; decisions on the Polish, Ethiopian and warlord paths that paid back more than they cost are fixed too (9 in all).
  - **Trigger fixes**: the Weimar and red paths only appear in 1933 starts; NATO, the Warsaw Pact and the zone mergers use the same timing for players and the AI; only one version of the Yalta and Potsdam conferences remains; the Anti-Comintern flag typo and the Tauran and Buir Lake events firing for the wrong country are fixed.
  - **Rewritten text**: the start wizard, bookmarks, country cards, path guides and decision category descriptions are rewritten; most bracketed state numbers, filler phrases and development jargon are removed; subject descriptions are rewritten, placeholder focus descriptions are filled in and over-long focus names shortened.
  - **Icons and interface**: the overlapping German 1933 focus tree is fixed and mutually exclusive lines no longer cross other focuses; missing or wrong decision icons, event pictures, officer portraits and spirit icons are added or replaced; the mod's top-bar entries are down to one button in a new position; from 1946 the "The Great Depression" category becomes "Demobilization and Unemployment" ("Wartime Unemployment" in 1940–1945).
  - **Far fewer log errors**: the dual-portrait effect no longer queries characters that do not exist yet, cutting error.log on the 1950 start day from about 100,000 lines to 89, and the sync warnings for 384 dynamic tokens are gone.
- **Cold War MIOs**:
  - 16 new, 32 in total: Kawasaki Aerospace (Japan), Fiat Aviazione/Aeritalia and Fincantieri (Italy), Hindustan Aeronautics (HAL) and Mazagon Dock (India), Israel Aerospace Industries (IAI) and Israel Military Industries (IMI), Helwan Aircraft and the Arab Organization for Industrialization (Egypt), Saab and Bofors (Sweden), Avro Canada, the Commonwealth Aircraft Corporation (CAC, Australia), Embraer/Engesa (Brazil), CASA (Spain), MKEK/Gölcük (Turkey) and PZL-Mielec (Poland);
  - AI weights are filled in across the Cold War equipment types.
- **Performance**:
  - the AI raid planning interval goes from the mod's earlier 21 days to 60 days (the vanilla 1.20.2 default is 45), and routine AI checks for naval goals, diplomatic requests, reinforcement requests and front-line command refreshes run less often;
  - AI-controlled minor countries and subjects get a soft cap on standing divisions in peacetime 1946–1964, lifted at once on war or DEFCON 2 or lower, and off when the "no unit limit" rule is chosen;
  - weekly custom map-mode refreshes get a 14-day peacetime cooldown.
- **Fixes**:
  - the three Act III counter-insurgency 2.0 decisions now only act on non-core states that actually have resistance;
  - the production line's outdated-equipment marker is now a language-neutral upgrade arrow instead of an image with the English word "Outdated" baked in;
  - the news event window title position and width are corrected.
- **By the numbers**: start dates 2 → 3 (1933, 1946, 1950); focus trees 166 → 177; custom focuses 14,359 → 14,491; Cold War MIOs 16 → 32; countries with 1946 histories +34.

## Notes

- In a new game the trade panel button already reads "Hide Resource Bar" while no resource strip is showing yet; it takes two clicks before the strip appears. After that it toggles normally.
- If you jump to the Cold War from a 1933 game with the "Day-2 Jumpstart: Yalta 1946 (Historical Cold War)" rule, the top bar keeps showing the 1933 date because of an engine limit. For a real 1946 calendar, pick the 1946 "Yalta Cold War" start instead.
- While the strategy hub (the top-bar "Dashboard" button) is open, button states do not update on their own; click Refresh, switch tabs or reopen it. Esc does not close the hub; use the × in its corner.
- **Old saves are not compatible: v6.2.0 changes start dates, focus trees, country histories and start-up events, so saves from v6.1.0 or earlier cannot be continued. Please start a new game.**

## Installation

1. Subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) (no other dependencies needed).
2. In the launcher, check that the game is 1.20.* and enable only this mod in a clean playset.
3. Choose your language and start a new game.

The full package is above GitHub's attachment limit, so it is distributed through the Workshop.
