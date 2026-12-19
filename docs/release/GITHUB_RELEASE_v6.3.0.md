# Darkest Hour: Shattered Dawn v6.3.0

面向 Hearts of Iron IV `1.20.*` 的独立单订阅总转化模组。v6.3.0 新增 35 个事件，涵盖 1936–1980 年的奥运会与世博会、埃及和墨西哥的权力平衡，以及第三幕的历史后果；资料页的 8 个奥运会和世博会条目改为选择事件；政治面板和外交面板显示领导人子意识形态徽章；读取旧版本存档时弹出提示；255 个事件换上与内容相符的配图；另修复第三次世界大战中失效的联合国阵营判断和几处运行时报错。v6.2.1 及更早的改动见 [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md)。

## 更新内容

### 奥运会与世博会
- **资料页编年史**：战略中枢「资料」页的 8 个条目（1936 柏林、1948 伦敦、1952 赫尔辛基、1956 墨尔本、1960 罗马、1964 东京奥运会，1939 纽约和 1958 布鲁塞尔世博会）不再直接给稳定度、政治点数或资金，改为弹出选择事件：
  - 主办国可以花钱「办一届展示国力的奥运」，或选不花钱的「简朴办赛」；其他国家可以「派大型代表团和使节」、「派出代表团」或「抵制本届奥运会」；世博会则是「建造国家馆」、「只派商贸展台」或「拒绝参展」。
  - 1948 年起，只有主办国属于对立阵营时才能抵制或拒绝参展；墨尔本奥运会在苏伊士或匈牙利危机之后也可以抵制。
  - 冷战中，派大型代表团或风光主办会提高国际声望；属于某一阵营的国家抵制时，对立阵营的领袖国会不满，本阵营增加 5 点代理人点数。
  - 每个条目只在当年可用（纽约世博会为 1939–1940 年）；开局晚于该届的剧本不再显示。1933 开局的德国已有原本的柏林奥运会事件，不会重复弹出。
- **新的奥运事件**：
  - 1938 年 7 月后日本若仍在与中国交战，「东京放弃1940年奥运会」：交还主办权，或花钱继续修建体育场。
  - 1968 年「墨西哥城奥运会」由墨西哥决定怎么办赛；美国没有分裂时另有新闻「墨西哥城的举拳」。
  - 1972 年「慕尼黑奥运惨案」：联邦德国或民主政体的德国主办、以色列存在时触发，主办国与以色列各有自己的选择。
  - 1976 年新闻「非洲抵制蒙特利尔奥运会」。
  - 1980 年苏联出兵阿富汗后，美国和所有玩家国家都会收到「莫斯科奥运会去留」，决定是否参赛或加入抵制；7 月 19 日开幕之后另有「莫斯科奥运会开幕」新闻。

### 埃及与墨西哥的权力平衡
- **埃及「王宫与华夫脱党」**：1933 和 1946 开局新增权力平衡条（1950 开局没有），一端是王宫，一端是华夫脱党，最右端是「自由军官崛起」。埃及的多项国策会推动平衡条，另有三个事件：英埃条约签订后的「是谁把条约带回了家？」、阿卜丁宫事件后的「阿卜丁之后」，以及以色列存在时 1949 年的「谁丢掉了巴勒斯坦？」。
- **1952 年埃及革命**：1952 年 1 月 17 日至 1953 年 6 月 17 日之间，如果平衡条已到「自由军官崛起」区间且埃及不是社会主义或共产主义政府，就会触发「自由军官行动」：法鲁克国王退位，穆罕默德·纳吉布出任领导人，革命指导委员会执政，平衡条随之移除。革命发生后，1946 剧本里讲述同一场政变的国策会自动跳过。
- **墨西哥「卡德纳斯派与卡列斯派」**：同样只在 1933 和 1946 开局出现，由墨西哥国策推动；另有两个事件：石油征收之后的「石油的代价」，以及卡德纳斯仍在执政时的「1940年大选」。走阿尔马桑、塞迪略或穆希卡路线后不再出现。
- 两国的平衡条各有两枚新徽记。

### 第三幕：历史的后果
以下变化只在历史冷战走向下生效；1950 开局和其他架空世界线不受影响。
- **1971 年联合国第 2758 号决议**：「乒乓外交与安理会席位重组」之后，中华人民共和国（不是别国附庸时）接替中国在安理会的常任席位。
- **葡萄牙撤出非洲**：「里斯本康乃馨革命」选择转向宪政民主时，葡萄牙成为民主政体；无论选哪个选项，葡萄牙仍持有的几内亚比绍、莫桑比克和安哥拉核心领土都会独立。去殖民化规则关闭时不释放。
- **西贡陷落**：「西贡陷落与中南半岛战略重塑」30 天后，越南吞并由 AI 控制的越南共和国。美国可以选「最后援助：向西贡空运武器」（政治点数 -75、战争支持度 -3%，送去 3000 套步兵装备、200 门火炮和 300 套辅助装备），把最后攻势推迟 180 天。玩家控制的南越不会被事件直接吞并，而是要面对一场战争；如果这场战争会把其他国家卷进来，攻势就停在西贡城外。
- **中越边境战争**：
  - 中国在「1978—1979年中越边境自卫冲突」中选「投入合成化炮兵与山地作战集团」时，如果越南仍拥有北部边境州，且开战不会把第三国卷入（阵营伙伴、越南的保证国、正在并肩作战的国家），中国就对越南宣战。双方的附属国可以随宗主国参战。
  - 30 天后「教训已经给过了」：这场战争连同所有参战国一并以白和平结束。打了这一仗，选了这个选项的一方各得陆军经验 +35 和为期一年的「现代山地合成作战经验」。
  - 不开战时，这个选项改为部队增援边境：陆军经验 +20。
  - 中苏分裂时，由 AI 控制的中华人民共和国会退出苏联领导的阵营。
- **伊朗革命**：伊朗成为伊斯兰共和国，霍梅尼执政，伊朗退出阵营并脱离宗主国；美国、英国和所有玩家国家获得为期一年的「1979年石油危机」（燃料获取 -15%、消费品工厂 +4%、稳定度 -3%）。
- **阿富汗战争**：
  - 苏联在「1979 年：“风暴-333”喀布尔行动方案」中选择发动“风暴-333”，或在「1979年阿富汗变局与缓和终结」中选「全面升级战略威慑与反叛乱作战准备」时，由 AI 控制的阿富汗成为苏联傀儡，巴布拉克·卡尔迈勒执政，国内陷入为期九年的「圣战者叛乱」；苏联同期背上「阿富汗战争」（每日政治点数 -0.15、每月人口增长 -10%、战争支持度 -3%）。
  - 玩家控制、已与苏联交战或属于他国附庸的阿富汗不会被接管，选项提示会说明。
  - 美国在「冷战热点危机与战略博弈（1958–1979）」里新增决议「武装圣战者」（花费 50 政治点数，向巴基斯坦送出 2000 套步兵装备），阿富汗的叛乱随之加剧。

### 界面
- **子意识形态徽章**：政治面板的意识形态徽章格和外交面板显示国家领导人的子意识形态徽章，不挡住政党列表；鼠标悬停显示名称和说明。国家没有领导人时显示执政意识形态的徽记。
- **旧存档提示**：读取 v6.3.0 之前的存档时，会弹出「旧版本存档」提示；点「知道了」后，这个存档里不再出现。
- **事件配图**：255 个原本共用同一张占位图的事件换上了与内容相符的配图；新事件另有 6 张配图。

### 修复
- 第三次世界大战中的联合国阵营判断（核打击后的战争疲劳、联合国成员参战、战争结局、AI 策略）因大小写写错一直失效并产生报错，现已修正。
- 越南国策不再起用 1934 年已去世的帕斯基耶：「扩编外籍兵团」不再任命他为空军司令，改为空军经验 +45（原为 +20）；「卡特鲁抗命」不再让他出任领导人；「1933年帕斯基耶河内总督府新政」只在 1934 年 1 月 15 日之前起用他。
- 西班牙「七月十八日：向人民发枪」和「七月十八日：国民起事」按内战双方分开：国民军一方不能选前者，共和国一方不能选后者；埃米利奥·莫拉只会在 1937 年 6 月 3 日（他去世）之前被任命为顾问。
- 「丹麦自治的终结」不再在德军占领丹麦后不久就触发；现在要等到 1943 年 8 月 29 日以后、德国投降进度超过 20%，或德国的敌国控制或逼近丹麦本土时才触发。丹麦先与所有交战国停战，再加入仍在对德作战的英国或美国阵营；两者都无法接纳时，德国对丹麦宣战。
- 第三幕的珍宝岛（1969）和阿富汗（1979）事件不再与冷战危机链的同题事件重复出现，只在危机链没有触发时作为后备出现。
- 「发动敌后“铁路破袭战”」只挑有基础设施、还没被破袭的敌占州；没有可破袭的州时不再显示，不会扣掉 25 政治点数却破袭不到任何州。联合国流亡组织的破坏事件只破坏确实存在的建筑，其中较重的一次破坏由军工厂改为落在民用工厂上。

## 注意事项

- 新开一局时，贸易面板上的按钮已经显示「隐藏顶栏资源条」，但顶栏还没有资源条，要连点两次才会出现。之后可以正常切换。
- 在 1933 年的局里用「次日快开：1946年雅尔塔格局（历史冷战）」跳入冷战时，受引擎限制，顶栏日期仍按 1933 年显示。想要真实的 1946 年日历，请直接选 1946「雅尔塔冷战」剧本。
- 仍有一部分付费决议和中枢按钮（成立国家、地区假设、国际会议与峰会、航天发射等）返还的政治点数多于花费，后续版本会逐类修正。
- 1939 年起游戏明显变慢：最高速下每个游戏日约需 1.4 秒，到 1941–1942 年约需 2 秒（视电脑配置而定），我们正在优化。开局规则里的性能模式可以减轻后期卡顿。
- **旧存档不兼容：v6.3.0 改动了事件、权力平衡和界面，v6.2.1 及更早版本的存档不再支持，请开新局。读取这些存档时游戏会弹出「旧版本存档」提示。**

## 安装

1. 在 Steam 创意工坊订阅 [Darkest Hour: Shattered Dawn](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)（无需其他前置或汉化）。
2. 启动器确认游戏版本 1.20.*，在干净播放集中只勾选本模组。
3. 选择语言，新开一局。

完整整合包超出 GitHub 附件上限，请通过创意工坊获取。

---

## What's new in v6.3.0

v6.3.0 adds 35 new events covering the Olympic Games and World's Fairs of 1936–1980, balance of power bars for Egypt and Mexico, and the historical consequences of Act III; the 8 Olympic and World's Fair entries in the Library tab now open choice events; the politics and diplomacy views show the leader's sub-ideology badge; old saves now show a notice; 255 events get pictures that match their text; plus fixes for the World War III United Nations checks and several runtime errors. Changes in v6.2.1 and earlier are in [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md).

### Olympic Games and World's Fairs
- **Library chronicle**: the 8 entries in the strategy hub's Library tab (the 1936 Berlin, 1948 London, 1952 Helsinki, 1956 Melbourne, 1960 Rome and 1964 Tokyo Olympics, and the 1939 New York and 1958 Brussels World's Fairs) no longer hand out stability, political power or money directly; each opens a choice event instead:
  - the host can pay to "Stage a showcase Games" or choose the free "Hold modest Games"; everyone else can "Send a large team and envoys", "Send a team" or "Boycott the Games"; at a World's Fair the choices are "Build a national pavilion", "Send a trade stand" or "Stay away".
  - From 1948 on, a boycott (or staying away) is open only when the host is in the rival bloc; Melbourne can also be boycotted after the Suez or Hungarian crisis.
  - In the Cold War, a large team or a showcase host raises international prestige; when a country in one of the blocs boycotts, the rival bloc leader resents it and your own bloc gains 5 proxy points.
  - Each entry is open only in its year (the New York World's Fair in 1939–1940), and a start that begins after the event no longer shows it. Germany in a 1933 start already has the original Berlin Olympics events, so the hub does not repeat them.
- **New Olympic events**:
  - If Japan is still at war with China after July 1938, "Tokyo Gives Up the 1940 Games": hand the Games back, or pay to keep building the stadium.
  - In 1968 Mexico decides how to run "The Mexico City Olympics"; while the United States has not split, the news event "Raised Fists in Mexico City" follows.
  - In 1972 "Massacre at the Munich Games" fires when West Germany or a democratic Germany hosts and Israel exists; the host and Israel each get their own choices.
  - In 1976 the news event "Africa Walks Out of Montreal".
  - In 1980, once the Soviet Union has intervened in Afghanistan, the United States and every player country get "The Moscow Olympics Question" and decide whether to go or join the boycott; the news event "The Moscow Games Open" follows after the opening on 19 July.

### Egypt and Mexico balance of power
- **Egypt, "Palace and Wafd"**: a new balance of power bar on the 1933 and 1946 starts (not on the 1950 start), with the Palace at one end and the Wafd at the other; the far Wafd end is "Free Officers Ascendant". A number of Egypt's focuses move the bar, and three events follow its history: "Who Brought the Treaty Home?" after the Anglo-Egyptian treaty, "After Abdeen" after the Abdeen Palace incident, and, if Israel exists, "Who Lost Palestine?" in 1949.
- **The 1952 Egyptian revolution**: between 17 January 1952 and 17 June 1953, if the bar is in the "Free Officers Ascendant" range and Egypt is not under a socialist or communist government, "The Free Officers Move" fires: King Farouk goes, Muhammad Naguib takes over, the Revolutionary Command Council rules and the bar is removed. Once the revolution has happened, the 1946 focus that tells the same coup is skipped.
- **Mexico, "Cardenistas and Callistas"**: also only on the 1933 and 1946 starts and moved by Mexico's focuses, with two events: "The Price of the Oil" after the oil expropriation, and "The Election of 1940" while Cárdenas is still in office. They do not appear once Mexico has taken the Almazán, Cedillo or Múgica path.
- Each bar has two new emblems.

### Act III: historical consequences
These changes apply only on the historical Cold War track; the 1950 start and the alternate-history worlds are not affected.
- **UN Resolution 2758 (1971)**: after "Ping-Pong Diplomacy & UNSC Realignment", the People's Republic of China (if it is not another country's subject) takes China's permanent seat on the Security Council.
- **Portugal leaves Africa**: choosing democracy in "The Carnation Revolution in Lisbon" makes Portugal a democracy; with either option, Guinea-Bissau, Mozambique and Angola become independent from the core territory Portugal still holds. Nothing is released when the decolonisation rule is off.
- **The Fall of Saigon**: 30 days after "Fall of Saigon & Indochina Realignment", Vietnam annexes an AI-held South Vietnam. The United States can pick "Last-ditch aid: airlift arms to Saigon." (-75 political power, -3% war support, 3,000 infantry equipment, 200 artillery and 300 support equipment sent) to put off the final offensive by 180 days. A player's South Vietnam is not annexed by an event; it faces a war instead, and if that war would draw in other countries the offensive halts outside Saigon.
- **The Sino-Vietnamese border war**:
  - When China picks "Commit modernized artillery & mountain corps" in "The 1978-1979 Sino-Vietnamese Border Conflict", China declares war on Vietnam, provided Vietnam still holds its northern border state and no third country would be drawn in (a faction partner, a guarantor of Vietnam, or a country already fighting beside either side). Subjects of either side may join their overlord.
  - 30 days later comes "The Lesson Has Been Taught": the war ends in a white peace for everyone who joined it. If the war was fought, each side that took this option gets +35 army experience and one year of "Modern Mountain Combined Arms".
  - When no war is fought, the option reinforces the border instead: +20 army experience.
  - When the Sino-Soviet split breaks out, an AI People's Republic of China leaves the Soviet-led faction.
- **The Iranian Revolution**: Iran becomes the Islamic Republic under Khomeini and leaves its faction and any overlord; the United States, Britain and every player country get the "1979 Oil Shock" for a year (-15% fuel gain, +4% consumer goods factories, -3% stability).
- **The Afghan War**:
  - When the Soviet Union launches Storm-333 in "1979: Operation Storm-333 on the Table", or picks "Escalate strategic deterrence & COIN operations" in "1979 Intervention in Afghanistan & the End of Detente", an AI Afghanistan becomes a Soviet puppet under Babrak Karmal and faces nine years of "Mujahideen Insurgency"; the Soviet Union takes on "The Afghan War" for the same nine years (-0.15 daily political power, -10% monthly population growth, -3% war support).
  - A player's Afghanistan, one already at war with the Soviet Union, or another country's subject is not taken over, and the option tooltip says so.
  - The United States gets a new decision, "Arm the Mujahideen", under "Cold War Flashpoints & Strategic Crises (1958-1979)" (50 political power; 2,000 infantry equipment sent to Pakistan), which makes the Afghan insurgency worse.

### Interface
- **Sub-ideology badge**: the politics view's ideology emblem slot and the diplomacy view show the country leader's sub-ideology badge, clear of the party list; hover it for the name and description. A country with no leader shows the emblem of its ruling ideology group.
- **Old-save notice**: loading a save made before v6.3.0 shows a "Save from an older version" notice; after "Understood" it does not appear again in that save.
- **Event pictures**: 255 events that shared one placeholder picture now have pictures that match their text, and the new events bring 6 new pictures.

### Fixes
- The World War III United Nations checks (war exhaustion after nuclear strikes, UN members joining the war, the war's outcome, AI strategy) never worked because of a capitalisation error and wrote errors; they work now.
- Vietnam's focuses no longer bring back Pasquier, who died in 1934: "Expand the Legion" gives +45 air experience (was +20) instead of making him air chief; "Catroux Defies Vichy" no longer makes him leader; "1933: Pasquier's Indochinese Union" uses him only before 15 January 1934.
- Spain's "July 18: Open the Arsenals" and "July 18: The National Rising" now belong to the two sides of the civil war: the Nationalists cannot take the first and the Republic cannot take the second; Emilio Mola is appointed as an adviser only before 3 June 1937, when he died.
- "The End of Danish Self-Rule" no longer fires soon after Germany occupies Denmark; it now waits for 29 August 1943, German surrender progress above 20%, or Germany's enemies holding or nearing Danish home soil. Denmark first makes peace with everyone it is at war with, then joins the British- or American-led faction still at war with Germany; if neither can take it in, Germany declares war on Denmark.
- Act III's Zhenbao Island (1969) and Afghanistan (1979) events no longer repeat the Cold War crisis chains' events on the same subject; they now appear only as a fallback when those chains have not run.
- "Launch Rail War (Relsovaya Voyna)" picks only enemy-held states that have infrastructure and are not already sabotaged; with no such state left it is hidden, instead of taking 25 political power without sabotaging anything. The UN exile organisations' sabotage events only damage buildings that exist, and their heavier hit now lands on civilian factories instead of military factories.

## Notes

- In a new game the trade panel button already reads "Hide Resource Bar" while no resource strip is showing yet; it takes two clicks before the strip appears. After that it toggles normally.
- If you jump to the Cold War from a 1933 game with the "Day-2 Jumpstart: Yalta 1946 (Historical Cold War)" rule, the top bar keeps showing the 1933 date because of an engine limit. For a real 1946 calendar, pick the 1946 "Yalta Cold War" start instead.
- Some paid decisions and hub buttons (country formation, regional what-ifs, international conferences and summits, the space launch, among others) still give back more political power than they cost; later versions will fix them category by category.
- The game slows down noticeably from 1939: at top speed a day takes about 1.4 seconds, and about 2 seconds by 1941–1942, depending on your PC. We are working on it. The performance mode game rule eases the late-game slowdown.
- **Old saves are not compatible: v6.3.0 changes events, balance of power bars and the interface, so saves from v6.2.1 or earlier are not supported. Please start a new game. Loading such a save shows a "Save from an older version" notice.**

## Installation

1. Subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) (no other dependencies needed).
2. In the launcher, check that the game is 1.20.* and enable only this mod in a clean playset.
3. Choose your language and start a new game.

The full package is above GitHub's attachment limit, so it is distributed through the Workshop.
