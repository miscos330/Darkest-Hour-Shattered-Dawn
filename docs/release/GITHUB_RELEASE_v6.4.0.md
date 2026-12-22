# Darkest Hour: Shattered Dawn v6.4.0

面向 Hearts of Iron IV `1.20.*` 的独立单订阅总转化模组。v6.4.0：全部国家的国策图标和持续性国策图标换成按领域分色的新图标；德国、苏联、国共双方、日本和意大利的 33 条路线补上中期危机、结局抉择和对外目标；主菜单、选国界面、开局简报重做，政治面板加上国旗绶带；新增学术机构与阵营科研合作，军舰和坦克设计器开放更多内容；约 190 个返还政治点数多于花费的付费决议已修正；清理了 1946、1950 年开局里不该出现的二战和战前决议。v6.3.0 及更早的改动见 [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md)。

## 更新内容

### 国策图标
- **所有国家的国策**：国策图标统一换成新的圆形徽章，底色按领域区分：政治为红色、经济为金色、陆军为绿色、空军为蓝色、海军为青绿色、外交为紫色，看颜色就能找到要走的分支。
- **持续性国策**：全部 20 个持续性国策也换上了同一风格的图标。
- 这次只换图标；国策效果的改动在下面单独列出。

### 架空路线（1933 年开局）
- **33 条路线**：
  - 德国 8 条：帕彭、施莱歇尔、鲁普雷希特、路易·斐迪南、德国共产党、欧洲共产主义、施特拉塞尔、罗姆。
  - 苏联 8 条：斯大林、布哈林、托洛茨基、红军、沙皇、共和国、邓尼金、罗扎耶夫斯基。
  - 国民政府 4 条：蒋介石、汪精卫、宋庆龄、自由派；中共 4 条：毛泽东、王明、周恩来、张国焘。
  - 日本 5 条：统制派、皇道派、东方会、赤色日本、大正民主；意大利 4 条：新罗马、巴尔博、萨伏依、赤色意大利。
- **中期危机**：每条路线走到中段会遇到一次危机事件，两个选项各带来一个持续 180–240 天的负面国家精神。可以用决议提前化解：花费 40 政治点数和 120–180 资金，14–45 天后完成（视路线而定），解除负面精神并增加 6% 稳定度。
- **结局抉择**：路线后段有一次结局事件，两个选项各给一个永久国家精神。
- **对外目标**：走完结局后，可以花 35 政治点数对该路线的目标国取得一次战争目标，另外还要损失 2–3% 稳定度或再付 20 政治点数（视路线而定）。条件是 1936 年以后、不是附庸、稳定度高于 45%，并且危机的负面国家精神已经消失（用决议化解或自行到期都算）。
- **德国「内阁议程与承诺」**：完成相应国策后，要在 90 天内从两份协议中签一份（15 政治点数），逾期损失 2% 稳定度；到最后结算时再决定兑现还是毁约，兑现的效果持续 365 天。
- **分支只在对应路线出现**：苏联、意大利、日本、国民政府和中共的补充国策分支现在只有走上对应路线才会出现（少数也可以由相关事件或国策打开，例如中共的「遵义会议」和意大利的「巩固斯特雷萨阵线」），附庸国不能完成；奖励也重新安排，不少国策要花资金，换来指定地点的建筑、权力平衡变化或外交关系。
- **路线转换的筹备**：剩余时间不够时不能再开始新的筹备步骤；中止筹备或失去资格会取消进行中的步骤，不给收益也不退还花费；稳定度和人力在步骤完成时才扣除。
- **波兰**：「走廊货车如何过境」现在会开启 45 天的过境谈判，可以请柏林承认波兰海关封签，也可以逐车查验，否则改走国内线路。
- **美国**：林白路线要决定十二艘货轮归本国商船队还是转给英国。
- **英国和法国**：移除 6 个重复的路线筹备决议；这些路线仍可通过各自的决议、事件和国策进入。

### 界面
- **主菜单**：换上新的主菜单，标出 1933、1946、1950 三个开局年份。
- **选国界面**：分为剧本、国家、开局设置三步；每个剧本有两排共 16 张国旗卡片，第二排的 8 个推荐国家也有完整介绍，写明当前处境和可能方向；可以随时更换剧本。较高的两档难度改名为「困难」和「极难」。
- **开局简报**：改为「处境、方向、第一步」三段；德国 1933 年的简报会随授权法表决和联盟支持度变化。
- **国旗绶带**：政治面板和「破碎黎明」总览加上国旗绶带；德国、苏联、英国、法国的绶带随政体变化，中国按国共区分。只是装饰，没有数值效果。
- **贸易面板**：顶栏资源条默认隐藏，点一次「显示顶栏资源条」就会出现，不用再点两次。
- **建造速度**：只保留一个明细面板，默认收起；重复的旧窗口已移除。
- **决议面板**：「国家议会与联合政府席位」的席位图恢复显示（之前是空的），各派系图例和美国「私营军工企业契约」的公司卡片不再右移、被裁掉；政治面板上的联合政府指示条不再压住选举日期。
- **自动化**：新增中坦、战斗机、强击机试产按钮，每次投入 1 座军工厂；自动科研默认只托管 2 个科研槽（原为 4 个）；说明文字重写。

### 学术、特殊项目与设计器
- **国家学术与研究设施**：各开局的主要国家、部分有科研传统的国家和工厂超过 20 座的国家可用。花 25 政治点数「定调国家学术方针」，在「基础讲座自治」和「国防实验室直属」之间选择，满 360 天后可以改换；还可以审批重点课题。
- **阵营科研合作委员会**：25 个联合研究组，每个花 10 政治点数加入，另有 3 个合作决议；1946 年开局时，苏联阵营的共产主义国家（如苏联和蒙古）已在「苏联阵营军工技术协作」里；1950 年开局时，德国、日本、美国阵营的成员以及意大利和希腊已在本阵营的部分研究组里；其余研究组要用决议加入。
- **各国内容**：捷克斯洛伐克「查理与斯柯达联研」和瑞典「皇家理工博福斯试射」各花 75 政治点数、90 天，获得一座陆军研究设施和 50% 火炮研究加成；中国新增中央研究院的委托研究与战时内迁；1933 年开局新增 5 个科学家流亡事件，涉及冯·诺依曼和普拉切克等人。
- **科学家与核设施**：1946 和 1950 年开局按历史调整了科学家的所在国，例如费米、冯·诺依曼在美国；1946 年美国和苏联、1950 年德国、美国和日本开局就有核设施。
- **军舰设计器（需要《Man the Guns》）**：1950 年型驱逐舰、潜艇、战列巡洋舰和航空母舰现在可以自行设计，其中驱逐舰、潜艇和战列巡洋舰带有默认模块；10 类舰体有了蓝图图片。
- **坦克设计器（需要《No Step Back》）**：自行火炮、坦克歼击车、自行防空炮和早期主战坦克科技会解锁对应的模块。
- **学说**：之前无法选择的特种部队大学说现在可以选择（需要《Arms Against Tyranny》或《No Compromise, No Surrender》），花费 60 陆军经验，并需要山地或登陆等相关科技；12 个现代子学说各需要一项对应科技。
- **后期蓝图**：每张只会生成一次，生成成功才扣 5 点经验。

### 平衡
- **政治点数**：约 190 个付费决议和中枢的航天发射不再返还比花费更多的政治点数，包括成立国家、地区假设、国际会议与峰会，以及阿根廷、智利、埃及、波斯等国的决议。以前点这些决议会净赚政治点数，现在不会了。
- **日本**：陆军预算、海军预算和御前调停只保留在「日本权力平衡」里；「国内军需建设」只留扩建运输线和发行公债。

### 1946 与 1950 年开局
- **二战和战前决议**：一批二战和战前决议现在只在 1933 年开局出现，例如「安东行动」、「铁拳行动」、「索取比萨拉比亚」和进驻冰岛的「叉子行动」。
- **战后历史日期**（从 1933 年玩到战后时也适用）：以下决议现在要到历史日期才对玩家开放（以前只有 AI 会等），相关战争爆发时可以提前：昔兰尼加（1949 年 3 月）、利比亚（1951 年 12 月 24 日）、驱逐罗马尼亚国王（1947 年 12 月 30 日）、韩国（1948 年 8 月 15 日）、朝鲜（1948 年 9 月 9 日）、民主德国（1949 年 10 月 7 日）。

### AI
- **空军规模**：AI 空军到达上限后基本停止造飞机。上限（和平/战时）：美国 4500/6500，德国、苏联、英国、日本 3800/5500，意大利、法国和中国 2200/2800，其他国家最多 450/600。关闭师团上限规则时，这个限制也不生效。
- **附庸部队**：普通 AI 附庸的师数上限战时为 4（原为 6）、和平时为 2（原为 4）。
- **海上登陆**：战时船坞少于 4 座的 AI 小国不再筹划登陆，加拿大、澳大利亚、荷兰和西班牙除外。
- **检查频率**：AI 更新部队模板、学说、突袭和海军目标的间隔拉长；按日期触发的事件改为每 10 天检查一次（原为 7 天），所以历史事件可能比日期晚几天出现。

### 修复
- 绥远战役（1933 年开局）每局只打一次，奖励只结算一次，双方各收到自己的战报；战斗没能打起来时退还 50 政治点数。
- 秘鲁与厄瓜多尔的战争（1933 年开局）会先检查双方的状况；双方都是 AI 时，45 天后停战。
- 哈拉哈庙、波兰与立陶宛、扎奥尔杰、萨鲁米利亚和北塔山的边境冲突（1933 年开局），在事件弹出时会重新核对双方是否仍满足条件；双方在边境都有部队时才出现军事选项。
- 1933 年开局：德国和日本在占领区建立的政权，成立时就加入宗主国的战争，不再与敌国单独停战。
- 已经走上布哈林或红军路线的苏联，不再看到白俄复辟的筹备决议。
- 第四代特殊项目的奖励不能重复领取。
- 雅尔塔格局（1946 年开局）里不再出现轴心胜利世界的 10 个决议，例如美国的「通过TOFA兵工厂拨款法案」。
- 法国、英国、日本、美国现任政府国策，以及德国、苏联、波兰、埃塞俄比亚等国架空分支的占位说明，已换成正式文字；海德里希等人名的译法统一。

## 注意事项

- 1939 年以后的游戏仍然偏慢，本版没有解决这个问题，我们会继续优化。开局规则里的「中后期性能优化模式」可以减轻后期负担。
- 在 1933 年的局里用规则「直接开始：1946年历史冷战」进入冷战时，受引擎限制，顶栏日期仍按 1933 年显示。想要真实的 1946 年日历，请直接选 1946「雅尔塔冷战」剧本。
- **旧存档不兼容：v6.4.0 改动了国策、决议、装备和界面，v6.3.0 及更早版本的存档不再支持，请开新局。读取旧存档时会弹出提示。**

## 安装

1. 在 Steam 创意工坊订阅 [Darkest Hour: Shattered Dawn](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)（无需其他前置或汉化）。
2. 启动器确认游戏版本 1.20.*，在干净播放集中只勾选本模组。
3. 选择语言，新开一局。

完整整合包超出 GitHub 附件上限，请通过创意工坊获取。

---

## What's new in v6.4.0

In v6.4.0, every country's focuses and the continuous focuses get new icons coloured by domain; 33 routes of Germany, the Soviet Union, both Chinas, Japan and Italy gain a mid-route crisis, an ending choice and foreign aims; the main menu, country selection and opening briefing are redone, and the politics view gets national ribbons; national academies and bloc research boards are new, and the ship and tank designers offer more; about 190 paid decisions that gave back more political power than they cost are fixed; and pre-war and Second World War decisions that did not belong in the 1946 and 1950 starts are gone from them. Changes in v6.3.0 and earlier are in [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md).

### Focus icons
- **Every country's focuses**: focus icons are now round medallions whose background shows the domain: red for politics, gold for the economy, green for the army, blue for the air force, teal for the navy and purple for diplomacy, so you can find a branch by its colour.
- **Continuous focuses**: all 20 continuous focuses get icons in the same style.
- This changes only the pictures; changes to focus effects are listed separately below.

### Alternative routes (1933 start)
- **33 routes**:
  - Germany, 8: Papen, Schleicher, Rupprecht, Louis Ferdinand, the Communist Party, Eurocommunism, Strasser and Röhm.
  - Soviet Union, 8: Stalin, Bukharin, Trotsky, the Red Army, the Tsar, the Republic, Denikin and Rodzaevsky.
  - Nationalist China, 4: Chiang Kai-shek, Wang Jingwei, Soong Ching-ling and the liberals; Chinese Communists, 4: Mao Zedong, Wang Ming, Zhou Enlai and Zhang Guotao.
  - Japan, 5: Toseiha, Kodoha, Tohokai, Red Japan and Taisho democracy; Italy, 4: Nova Roma, Balbo, Savoy and Red Italy.
- **Mid-route crisis**: each route meets a crisis event halfway, and each of its two options brings a negative national spirit for 180–240 days. A decision can end it early: it costs 40 political power and 120–180 money, takes 14–45 days depending on the route, removes the spirit and adds 6% stability.
- **Ending choice**: late in the route an ending event offers two options, each with a permanent national spirit.
- **Foreign aims**: after the ending you can spend 35 political power, once, for a war goal against that route's target; depending on the route it also costs 2–3% stability or another 20 political power. It needs 1936 or later, not being a subject, stability above 45% and the crisis spirit gone (ended by the decision or expired).
- **Germany's "Cabinet commitments"**: after the matching focus you have 90 days to sign one of two agreements (15 political power); missing the deadline costs 2% stability. At the final bill you honour or break it, and the effects of honouring it last 365 days.
- **Branches appear only on their route**: the extra focus branches of the Soviet Union, Italy, Japan, Nationalist China and the Chinese Communists now show only on the matching route, and subjects cannot complete them. A few can also be opened by related events or focuses, such as the Communists' "The Zunyi Conference" and Italy's "Hold the Stresa Front". Their rewards are reworked: many now cost money and give buildings in named places, balance of power shifts or better relations.
- **Preparing a change of route**: a preparation step can no longer start when too little time is left; stopping the preparation or losing eligibility cancels steps in progress, with no benefit and no refund; stability and manpower are charged when a step completes.
- **Poland**: "Freight through the Corridor" now opens 45 days of transit talks: ask Berlin to accept Polish customs seals, or inspect every wagon; otherwise freight moves to domestic lines.
- **United States**: the Lindbergh route decides whether twelve freighters join its own merchant marine or go to Britain.
- **Britain and France**: 6 duplicate route-preparation decisions are removed; those routes are still open through their own decisions, events and focuses.

### Interface
- **Main menu**: a new main menu that shows the three starting years 1933, 1946 and 1950.
- **Country selection**: three steps for scenario, country and starting settings. Each scenario has two rows with 16 flag cards in all, and the 8 recommended countries in the second row now have full entries with their situation and possible paths. You can change the scenario at any time. The two higher difficulty levels are now called "Hard" and "Very hard".
- **Opening briefing**: now in three parts: situation, paths and first step. Germany's 1933 briefing follows the Enabling Act vote and coalition support.
- **National ribbons**: the politics view and the "Dashboard" overview carry a ribbon in national colours. Those of Germany, the Soviet Union, Britain and France change with the government, and China's differs between Nationalists and Communists. They are decoration and have no effect on numbers.
- **Trade view**: the top-bar resource strip is hidden by default and appears with one click on "Show Resource Bar", no longer two.
- **Construction speed**: there is now a single breakdown panel, closed by default; the old duplicate window is gone.
- **Decision panels**: the seat chart in "National Parliament & Coalition Chamber" is drawn again (it was empty), and its party legend and the company cards of the American arms contracts are no longer shifted to the right and cut off. In the politics view, the coalition strip no longer covers the election date.
- **Automation**: new trial buttons for medium tanks, fighters and close air support, each using 1 military factory; automatic research manages 2 research slots by default (was 4); the explanations are rewritten.

### Academies, special projects and designers
- **National Academies & Research Facilities**: in every start, for the major countries, some countries with a research tradition and any country with more than 20 factories. "Charter Academy Policy" (25 political power) chooses between "Autonomous Chairs" and "Defense Laboratories", and you can change it after 360 days; you can also approve priority grants.
- **Coalition Research Boards**: 25 joint research groups that cost 10 political power each to join, plus 3 cooperation decisions. In the 1946 start, the communist countries of the Soviet bloc, such as the Soviet Union and Mongolia, are already in the "Soviet Bloc Arms Exchange"; in the 1950 start, the members of the German, Japanese and American blocs, plus Italy and Greece, are already in some of their bloc's groups. All other groups are joined by decision.
- **National content**: Czechoslovakia's "Charles-Skoda Joint Lab" and Sweden's "KTH-Bofors Proving Site" each take 75 political power and 90 days, and give a land research facility and a 50% artillery research bonus. China gets commissions and a wartime evacuation for Academia Sinica. The 1933 start gets 5 events about scientists in exile, among them von Neumann and Placzek.
- **Scientists and nuclear facilities**: in the 1946 and 1950 starts scientists are placed where they were in history, for example Fermi and von Neumann in the United States. The United States and the Soviet Union in 1946, and Germany, the United States and Japan in 1950, start with nuclear facilities.
- **Ship designer (needs Man the Guns)**: 1950 destroyers, submarines, battlecruisers and carriers can now be designed, and the destroyers, submarines and battlecruisers come with default modules; 10 hull types have blueprint pictures.
- **Tank designer (needs No Step Back)**: self-propelled gun, tank destroyer, self-propelled anti-air and early main battle tank technologies unlock the matching modules.
- **Doctrines**: the special forces grand doctrines could not be selected before; now they can (needs Arms Against Tyranny or No Compromise, No Surrender), for 60 army experience and a related technology such as mountain warfare or naval landing. 12 modern subdoctrines each need a matching technology.
- **Late blueprints**: each one is created only once, and the 5 experience is charged only when it succeeds.

### Balance
- **Political power**: about 190 paid decisions and the Dashboard's space launch no longer give back more political power than they cost. They include country formation, regional what-ifs, international conferences and summits, and decisions of Argentina, Chile, Egypt, Persia and others. They used to leave you with more political power than before; now they do not.
- **Japan**: the army budget, the navy budget and imperial mediation are now only under "Imperial Japan Balance"; "Domestic military construction" keeps only transport links and bonds.

### The 1946 and 1950 starts
- **Pre-war and Second World War decisions**: a number of them now appear only in the 1933 start, for example "Fall Anton", "Operation Panzerfaust", "Demand Bessarabia" and "Operation Fork" in Iceland.
- **Post-war dates** (also when a 1933 game reaches the post-war years): these decisions now open to players on the historical date (before, only the AI waited), or earlier if a related war breaks out: Cyrenaica (March 1949), Libya (24 December 1951), ousting the King of Romania (30 December 1947), South Korea (15 August 1948), North Korea (9 September 1948) and East Germany (7 October 1949).

### AI
- **Air force size**: the AI almost stops building aircraft once it reaches a limit. Limits in peace/war: United States 4500/6500; Germany, the Soviet Union, Britain and Japan 3800/5500; Italy, France and China 2200/2800; other countries at most 450/600. The limits do not apply if you turn the division limit rule off.
- **Subject armies**: ordinary AI subjects keep at most 4 divisions in war (was 6) and 2 in peace (was 4).
- **Naval invasions**: in war, small AI countries with fewer than 4 dockyards no longer plan landings, except Canada, Australia, the Netherlands and Spain.
- **How often things are checked**: the AI reviews division templates, doctrines, raids and naval goals less often. Dated events are checked every 10 days (was 7), so a historical event can arrive a few days after its date.

### Fixes
- The Suiyuan campaign (1933 start) is fought only once per game, its rewards are given once, and each side gets its own report; if the fighting cannot start, the 50 political power is refunded.
- The Peru–Ecuador war (1933 start) checks the state of both sides first; if both are AI, it ends after 45 days.
- The Halaha Temple, Polish–Lithuanian, Zaolzie, Zarumilla and Beitashan border clashes (1933 start) check again, when the event appears, that both sides still meet the conditions; the military option needs troops of both sides at the border.
- 1933 start: governments that Germany and Japan set up in occupied land join their overlord's war when they are founded, instead of being at peace with its enemies.
- A Soviet Union already on the Bukharin or Red Army route no longer sees the White restoration preparations.
- The rewards of fourth-generation special projects cannot be claimed twice.
- The Yalta world (the 1946 start) no longer shows 10 decisions that belong to the Axis-victory world, such as the American TOFA appropriations bill.
- Placeholder descriptions are replaced with proper text for the sitting governments' focuses in France, Britain, Japan and the United States, and for alternative branches in Germany, the Soviet Union, Poland, Ethiopia and others; Chinese spellings of names such as Heydrich are consistent.

## Notes

- The game is still slow from 1939 onwards. This version does not solve that, and we are continuing to work on it. The "Late-Game Performance Mode" game rule eases the late game.
- If you jump to the Cold War from a 1933 game with the "Start Directly: Historical Cold War of 1946" rule, the top bar keeps showing the 1933 date because of an engine limit. For a real 1946 calendar, pick the 1946 "Yalta Cold War" start instead.
- **Old saves are not compatible: v6.4.0 changes focuses, decisions, equipment and the interface, so saves from v6.3.0 or earlier are not supported. Please start a new game. Loading an old save shows a notice.**

## Installation

1. Subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) (no other dependencies needed).
2. In the launcher, check that the game is 1.20.* and enable only this mod in a clean playset.
3. Choose your language and start a new game.

The full package is above GitHub's attachment limit, so it is distributed through the Workshop.
