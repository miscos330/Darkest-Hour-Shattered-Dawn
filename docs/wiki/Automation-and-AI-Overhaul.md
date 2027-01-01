# 自动化总控台与 AI（v7.1.0）

## 一、自动化总控台

点顶栏「破碎黎明」按钮打开战略中枢，在「自动化」页里操作。它只对玩家生效，不影响 AI；1080p 125% 缩放下也能完整显示。

1. **自动科研**按 12 个领域选择课题。v6.7.0 的 804 项科技中，778 项可参与代研，另有 25 项隐藏科技和 1 项有特殊条件的山炮科技。默认最多托管 2 槽，1 槽和 2 槽档至少保留 1 个手动槽。主动切到 4 槽档才允许用尽手动槽。空槽会归还，补课不借槽。科研页给 4 个科研槽各留一行，写明课题和进度（v6.7.0）。取消项目将清空该项进度。允许超前时，常规选题用尽才考虑下一年的重点技术，工期为基础值的 2.8 倍。
2. **自动编制与自动改型**可按科技调整编制和型号。装甲和航空自动改型保留旧设计，启用后可能花费军种经验。若只想使用自己的设计，可关闭自动改型。
3. **军工调度与装备试产**在自动化的生产页。面板分列首要缺口、上次申请的具体型号、请求厂数和累计申请。助手看不到每条线最终分到几座工厂，请在生产队列查看。
   - 开启助手后，可手动申请中坦、战斗机或强击机试产。每次只申请 1 座军工，和自动开线共用 7 天间隔。手动试产不要求开启自动开线，也不扣设计经验。
   - 首次军工调度只申请 1 座，记录当时的可用军工总量。之后只动用超过已计入总量的部分。损失再收复相同数量不会触发重复开线。每轮最多三条，单条一般最多申请 5 座，轻武器、火炮和战斗机在增量充足时可申请 10 座。没有合适型号时保留未用额度。关闭助手不会删除已有产线。
   - 缺口和申请型号可以不同。例如缺战斗机却没有可识别的设计时，助手仍保留战机提示，并尝试下一种可生产的装备。不会把第二种装备算入战机。人工改名或删除的版本请在生产页自行核实。
4. **自动建设**：按电力、资源缺口和民转军时机安排建设；资源严重不足时自动建精炼厂。
5. **自动贸易**：按需进口资源，燃油不足时优先购买，进口占用的民用工厂约以总数的 25% 为限，最多 18 座；工厂很少的国家也可以用到 3 座。
6. **自动财政与附庸管理**：自动发债、还债，并管理附庸的军工、资源和自治度。

## 二、后期流畅度

- 每月的大型计算分散到 1、8、15、22 日进行，月初不会集中卡一下。
- 大量全局脚本改为错峰的月度调度，纯界面窗口不再参与 AI 运算。
- 1968 年以后，各大国在和平时期的常备军规模有上限；1964 年以后，刚独立的一两个州的小国不会再成批释放。
- 各国 AI 的编制维护只给还存在的国家运行。
- 原版的随机触发事件改为在固定时间检查，减少后期每天的计算量。
- AI 更换编制和装备、学说、突袭和海军目标的检查间隔拉长（v6.4.0），所以 AI 换装会慢一些。
- 按日期触发的事件每 10 天检查一次（v6.4.0，原为 7 天），可能比历史日期晚几天出现。
- 1939 年以后的游戏仍然偏慢，这个问题还没有解决，我们会继续优化。
- 仍然卡的话，开局时把“中后期性能优化模式”调高（见[开局规则](./Custom-Game-Rules-and-FAQ.md)）。

## 三、AI 的作战逻辑

- **动态弹性难度**：AI 难度选「动态弹性（逆风韧性）」时有两层帮扶。一是投降帮扶：AI 大国在战争中投降进度超过 20% 时获得「战时紧急韧性动员」（军用工厂产出 +16%、军用工厂建造速度 +12%、师组织度恢复速度 +12%、补给消耗 −12%、损耗 −12%、动员速度 +20%），投降进度降到 8% 以下、战争结束或改由玩家控制时撤销。二是 v6.0.0 新增的「自适应战略工业动员（动态AI 2.0）」：约每三个月按人类玩家中工厂最多的一国重新计算，给所有 AI 大国只涉及经济的加成——该玩家不到 100 座工厂时为军用工厂产出 +5%、建造速度 +5%、科研速度 +3%、政治点数获取 +5%；100–179 座时为 +10%、+9%、+5%、+8%；180–299 座时为 +15%、+14%、+8%、+12%；300 座及以上时为 +22%、+20%、+12%、+18%。两层都没有攻击和防御加成。
- **燃油管理**：燃油不足时，AI 会减少空军出动，把油留给装甲部队。
- **避免无效行动**：运输船不够时不跨海登陆，燃油或陆军经验太少时不做无效操作。
- **按历史节奏推进**：太平洋分阶段跳岛；盟军在西线按火炬、哈士奇、霸王行动的顺序登陆；不会在 1941 年就过早登陆意大利，德国也不会越界吞并荷属东印度。
- **空军规模上限（v6.4.0）**：到达上限后 AI 基本停止造飞机，已有的飞机不会被删除。上限（和平/战时）：美国 4500/6500，德国、苏联、英国、日本 3800/5500，意大利、法国和中国 2200/2800，其他国家最多 450/600。只管 AI；开局规则「动态师团上限」选“关闭”时不生效。
- **附庸部队（v6.4.0）**：普通 AI 附庸战时最多 4 个师（原为 6）、和平时 2 个师（原为 4）。加拿大、澳大利亚、英属印度、满洲国和中国各地军阀等不受这一条限制。
- **海上登陆（v6.4.0）**：战时船坞少于 4 座的 AI 小国不再筹划登陆，加拿大、澳大利亚、荷兰和西班牙除外。

## English: what changed in v6.7.0

- **Automatic research**: the research page gives each of the four research slots its own row, with the project and its progress.

## English: what changed in v6.4.0

- **Imports** (unchanged in this version): automatic trade uses about 25% of your civilian factories at most, and never more than 18; very small economies may still use 3.
- **How often things are checked**: the AI reviews templates, equipment, doctrines, raids and naval goals less often, so it re-equips more slowly. Dated events are checked every 10 days (was 7) and can arrive a few days after their date.
- **Speed**: the game is still slow from 1939 onwards. This version does not solve that, and we are continuing to work on it.
- **Air force size**: the AI almost stops building aircraft once it reaches a limit; existing aircraft stay. Limits in peace/war: United States 4500/6500; Germany, the Soviet Union, Britain and Japan 3800/5500; Italy, France and China 2200/2800; other countries at most 450/600. The limits do not apply if the "Dynamic Division Limit" rule is disabled.
- **Subject armies**: ordinary AI subjects keep at most 4 divisions in war (was 6) and 2 in peace (was 4). Canada, Australia, British India, Manchukuo, the Chinese warlords and some others are not covered by this limit.
- **Naval invasions**: in war, small AI countries with fewer than 4 dockyards no longer plan landings, except Canada, Australia, the Netherlands and Spain.
