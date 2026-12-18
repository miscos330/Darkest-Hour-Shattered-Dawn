# Darkest Hour: Shattered Dawn v6.2.1

面向 Hearts of Iron IV `1.20.*` 的独立单订阅总转化模组。v6.2.1 是 v6.2.0 之后的修复版：战略中枢开着时每天自动刷新、按 Esc 可关闭；12 处返还政治点数多于花费的决议和按钮已修正；60 条开局规则说明改短；另有几处界面排版和 1950 开局报错的修复。v6.2.0 及更早的改动见 [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md)。

## 更新内容

### 战略中枢
- **自动刷新**：中枢开着时，按钮状态每天自动刷新。政治点数攒够后，按钮最迟第二天就会变成可点；财政页的国库数字也每天更新。关闭中枢后停止刷新。
- **Esc 关闭**：中枢开着时按 Esc 直接关闭中枢；中枢关着时按 Esc 照常打开暂停菜单。

### 政治点数返还修正
- 12 处付费决议和中枢按钮返还的政治点数不再多于花费：
  - 马歇尔计划、经互会、不结盟论坛、亚太贸易圈不再返还政治点数，改为稳定度 +3%；
  - 航天里程碑、盟国财政援助、结清租借欠款不再返还政治点数；
  - 资助冷战热点（花费 25）后选「欧陆与地中海战区」时，返还由 40 降为 20；
  - 美国「调查 1933 华尔街密谋」选择支持巴特勒作证时不再返还政治点数，该选项的稳定度 +4% 保留；
  - 双占区合并、萨尔公投、的里雅斯特作为决议执行时，受益国（美占德国区 / 德意志联邦共和国 / 意大利）得到的政治点数由 60 / 40 / 35 降为 20 / 25 / 20（决议花费 25 / 30 / 25）；由国策或事件触发时不变。
- 相关的中英文鼠标提示一并改正。

### 文本与界面
- **开局规则说明**：60 条超过 40 字的中文说明改短，英文说明同步改写；施莱西尔统一改为通行译名施莱歇尔，并更正苏联战时工业东迁、日本人名顺序，以及专家难度、动态难度、小国限兵、核威慑等几条与实际效果不符的说明。
- **勋章提示**：每师勋章上限从 8 改为实际生效的 12。
- **财政页**：按政体互斥的凯恩斯、梅福券、五年计划三个按钮共用第一格，行首不再空出一格。
- **冷战页**：未开放时的提示不再单独折行。
- **美国私营军工契约**：说明文字移到标题图下方，不再压在图上。

### 修复
- 1950 开局：英国没有阵营时，盟军 AI 策略不再产生 2 行报错。

## 注意事项

- 新开一局时，贸易面板上的按钮已经显示「隐藏顶栏资源条」，但顶栏还没有资源条，要连点两次才会出现。之后可以正常切换。
- 在 1933 年的局里用「次日快开：1946年雅尔塔格局（历史冷战）」跳入冷战时，受引擎限制，顶栏日期仍按 1933 年显示。想要真实的 1946 年日历，请直接选 1946「雅尔塔冷战」剧本。
- 仍有一部分付费决议和中枢按钮（成立国家、地区假设、国际会议与峰会、航天发射等）返还的政治点数多于花费，后续版本会逐类修正。
- **旧存档不兼容：v6.2.1 改动了决议、事件和界面，v6.2.0 及更早版本的存档不保证能继续，请开新局。**

## 安装

1. 在 Steam 创意工坊订阅 [Darkest Hour: Shattered Dawn](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)（无需其他前置或汉化）。
2. 启动器确认游戏版本 1.20.*，在干净播放集中只勾选本模组。
3. 选择语言，新开一局。

完整整合包超出 GitHub 附件上限，请通过创意工坊获取。

---

## What's new in v6.2.1

v6.2.1 is a fix release on top of v6.2.0: the strategy hub now refreshes daily while open and closes with Esc; 12 decisions and hub buttons that refunded more political power than they cost are fixed; 60 game rule descriptions are rewritten (shortened in Chinese); plus a few layout fixes and an error fix for the 1950 start. Changes in v6.2.0 and earlier are in [CHANGELOG.md](https://github.com/miscos330/Darkest-Hour-Shattered-Dawn/blob/main/CHANGELOG.md).

### Strategy hub
- **Live refresh**: while the hub is open, its buttons refresh once a day. Once you have enough political power, a button becomes clickable within a day, and the finance tab's treasury figures update daily too. Refreshing stops when the hub is closed.
- **Esc closes the hub**: with the hub open, Esc closes it; with the hub closed, Esc opens the pause menu as usual.

### Political power refunds
- 12 paid decisions and hub buttons no longer give back more political power than they cost:
  - the Marshall Plan, Comecon, the Non-Aligned forum and the Asia-Pacific trade bloc no longer refund political power and give +3% stability instead;
  - the space milestone, allied financial aid and settling the lend-lease debt no longer refund political power;
  - funding a Cold War hotspot (cost 25) and choosing Europe & Mediterranean now returns 20 instead of 40;
  - the American Business Plot investigation no longer grants political power when you back Butler's testimony; that option's +4% stability stays;
  - when taken as decisions, the Bizone merger, the Saar referendum and Trieste now give the receiving country (the US Occupation Zone / West Germany / Italy) 20 / 25 / 20 political power instead of 60 / 40 / 35 (decision cost 25 / 30 / 25); unchanged when a focus or event triggers them.
- The matching English and Chinese tooltips are corrected.

### Text and interface
- **Game rule descriptions**: 60 descriptions whose Chinese text ran past 40 characters are shortened in Chinese and rewritten in English, with fixes to the Chinese rendering of Schleicher's name, the Soviet wartime evacuation of industry to the east, Japanese name order, and several descriptions that did not match their effects (Expert and Dynamic AI difficulty, minor-nation division caps, nuclear deterrence).
- **Medal tooltip**: the per-division medal cap now reads 12, the value actually in effect, instead of 8.
- **Finance tab**: the Keynesian, MEFO and Five-Year Plan buttons, which are exclusive by government type, now share the first slot, so the row no longer starts with an empty slot.
- **Cold War tab**: in the Chinese interface, the note shown before the tab opens up is shorter and now fits on one line.
- **US private defence contracts**: the description now sits below the banner instead of on top of it.

### Fixes
- 1950 start: the Allied AI strategy no longer writes 2 error lines when Britain is not in a faction.

## Notes

- In a new game the trade panel button already reads "Hide Resource Bar" while no resource strip is showing yet; it takes two clicks before the strip appears. After that it toggles normally.
- If you jump to the Cold War from a 1933 game with the "Day-2 Jumpstart: Yalta 1946 (Historical Cold War)" rule, the top bar keeps showing the 1933 date because of an engine limit. For a real 1946 calendar, pick the 1946 "Yalta Cold War" start instead.
- Some paid decisions and hub buttons (country formation, regional what-ifs, international conferences and summits, the space launch, among others) still give back more political power than they cost; later versions will fix them category by category.
- **Old saves are not compatible: v6.2.1 changes decisions, events and the interface, so saves from v6.2.0 or earlier are not guaranteed to continue. Please start a new game.**

## Installation

1. Subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) (no other dependencies needed).
2. In the launcher, check that the game is 1.20.* and enable only this mod in a clean playset.
3. Choose your language and start a new game.

The full package is above GitHub's attachment limit, so it is distributed through the Workshop.
