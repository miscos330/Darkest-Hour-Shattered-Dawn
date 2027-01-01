# 坦克与飞机设计器、114 套历史图纸（v7.1.1）

## 一、两种装备模式

装备从 1917 年一直做到 1978 年。开局规则「坦克与飞机 DIY 设计器模式」有两个选项：

- **双轨模式（默认）**：
  - 有 *No Step Back*（NSB）或 *By Blood Alone*（BBA）时，坦克和飞机改用设计器自行设计，旧的固定型号产线会隐藏；开局部队、库存和军工组织不受影响。
  - 有 *Man the Guns*（MtG）时，舰船设计器有 110 个从一战到 1968 年的模块，包括反舰导弹、舰空导弹、相控阵雷达、核动力和两栖攻击舰船体。v6.4.0 起，1950 年型的驱逐舰、潜艇、战列巡洋舰和航空母舰也可以自行设计，其中驱逐舰、潜艇和战列巡洋舰自带默认模块；10 类舰体有蓝图图片。
  - 有 NSB 时，自行火炮、坦克歼击车、自行防空炮和早期主战坦克科技会解锁对应的坦克模块（v6.4.0）。
- **仅经典固定装备线**：全部用传统的固定型号装备，同样做到 1967–1968 年（复合装甲主战坦克、变后掠翼战机、第二代武装直升机和核潜艇），并延续到 1976–1978 年的第四代装备。没有 NSB/BBA 时自动使用这个模式。

## 二、设计器能做到什么

| 类别 | 内容 |
| :--- | :--- |
| 坦克底盘（41 种） | 最新的是 1967 年复合装甲主战坦克底盘和 1958 年重型自行火炮底盘 |
| 坦克模块（91 个） | 顶级的有第二代复合装甲、激光弹道火控和 120 毫米滑膛炮 |
| 战机机体（56 种） | 最新的是 1961 年第二代超音速战斗机和 1967 年变后掠翼多用途战机 |
| 战机模块（92 个） | 顶级的有变后掠翼、激光制导炸弹吊舱和第二代超视距空空导弹 |
| 两栖攻击舰 | 1961 年型自带舰空导弹和相控阵雷达 |

AI 也会给自己设计 1967 年的主战坦克和变后掠翼战机。14 国 95 款装备用的是历史型号名。约 250 条科技和装备名称已补齐中英文，包括列车炮和飞航式巡航炸弹。没有具体型号的装备，短名写明车种或机种，列表里的重名少了很多（v6.7.0）。开局时不再给各国多生成一套重复的坦克和飞机设计（v6.7.0）。

## 三、1976–1978 年第四代科技与装备

- **12 项第四代科技**：第四代主战坦克、多用途战斗机、A-10/苏-25 类强击机、第三代武装直升机、重型火箭炮、模块化步兵装备、第四代核潜艇、宙斯盾导弹巡洋舰、预警机、GPS/格洛纳斯、潜射巡航导弹和热成像火控。科技总数为 804 项，科技树补上了 1976 和 1978 年的年份标签。
- **9 种新装备**：同时支持经典产线和设计器；另有 16 个新的设计器模块。
- **6 个新特别项目**（共 56 个）。
- **12 个现代子学说**包括陆军 4 项、空军 4 项、海军 2 项和特种部队 2 项。它们到了年份，或者研究出对应科技，才会出现在学说页（v6.7.0）；要选用，仍须先完成对应科技。所需经验和训练兵种在学说页查看。

### 特种部队学说

启用 *Arms Against Tyranny* 或 *No Compromise, No Surrender* 后，学说页可显示「特种部队」。没有这两款扩展包时，另外十个现代子学说仍按各自的科技和主学说条件开放。

1. 研究「山地作战」「海军陆战队」「静态拉绳」中的任意一项。
2. 在特种部队页选择数量或质量方向的主学说，基础费用为 60 点陆军经验。第二条训练路线另有解锁条件。
3. 直接行动方向需要「远程渗透侦察特遣队」，敌后纵深破袭方向需要「丛林与极地远程侦察巡逻队」。两项现代子学说各需 95 点基础陆军经验，掌握度来自特种部队。

## 四、科技闪退修复

- 在 v5.1.2 中，点开任何带设计器模块的科技都会让游戏闪退，例如电子分页「计算」下的基础计算机器，以及装甲分页的坦克科技。v6.0.0 已修复。
- 同时排查了全部科技树，又修了几处同类问题：带地形或将领加成的科技详情窗口、装甲和轻/重型飞机分页的紧凑科技格、超重型坦克 1917 和战略轰炸机 1916 引用了不存在的装备、四种设计器装备引用了不存在的模块槽，以及 9 个错误的科技图标（芬兰重坦、德国步兵装备、法国 1912 年战列舰）。

## 五、114 套历史图纸

- **是什么**：114 套历史装备型号的一键图纸，包括坦克、飞机和舰船，例如德国豹式、美国 XM1、米格-23、鲟鱼级核潜艇。点一下就按历史配置生成对应的装备型号，省去自己在设计器里逐个装模块。
- **两种模式都能用**：有 No Step Back / By Blood Alone 时生成模块化设计，没有时走经典型号。
- **1967–1968 年的冷战图纸**（第 97–102 套）：
  - 第 97 套：美国 XM1 复合装甲主战坦克（1967）
  - 第 98 套：苏联 T-64A 主战坦克（1967）
  - 第 99 套：德国 KPz-70 / 豹 1A3 主战坦克（1967）
  - 第 100 套：美国 F-111A 土豚变后掠翼战斗轰炸机（1967）
  - 第 101 套：苏联米格-23M 截击机（1967）
  - 第 102 套：鲟鱼级 / 胜利级二代攻击核潜艇（1968）
- **1976–1978 年的第四代图纸**（第 103–114 套，v6.0.0 新增）：
  - 第 103–106 套：主战坦克，美国 M1 艾布拉姆斯、德国豹 2A0、苏联 T-80B、英国挑战者 1（1978，需研究第四代主战坦克）
  - 第 107–110、112 套：战机，F-15A 鹰、F-16A 战隼、米格-29 支点、苏-27 侧卫、幻影 2000 / 狂风（1978，需研究多用途战斗机）
  - 第 111 套为 A-10A 雷电 II。研究 1961 年超音速强击机与 1976 年重甲强击机。若启用飞机设计器，还需 1958 年两倍音速战斗机。设计器路线装备 30 毫米转管炮和小牛导弹，经典路线强化固定强击机。
  - 第 113 套：1978型垂发导弹舰（1978，需 Man the Guns 和宙斯盾导弹巡洋舰科技）
  - 第 114 套：俄亥俄级 / 台风级第四代战略核潜艇（1978，需 Man the Guns 和第四代核潜艇科技）
- 打开生产页右上方的「历史图纸」，检查前置科技、配套设备和经验。第 103–114 号图纸每款生成一次，消耗对应军种 5 点经验。删除设计不会重置领取资格。
- 生成设计后还要安排生产。以第 111 号为例，在自动化生产页开启助手，检查强击机试产状态。可用时点击「强击机试产」，再到生产页查看型号与实际分配。助手会优先尝试已生成的第 111 号设计。若同时持有多款同类图纸，或曾手动改名，请从生产页手动选定所需型号。

## English: what changed in v6.7.0

- **Names**: equipment without a model name of its own shows its type in the short name, so far fewer names in the lists repeat.
- **Starting designs**: countries no longer get a second, duplicate set of tank and aircraft designs.
- **Doctrines**: the 12 modern subdoctrines appear on the doctrine page once their year has come or the matching technology is researched. Picking one still needs the technology.

## English: what changed in v6.4.0

- **Ship designer (needs Man the Guns)**: 1950 destroyers, submarines, battlecruisers and carriers can now be designed. The destroyers, submarines and battlecruisers come with default modules, and 10 hull types have blueprint pictures.
- **Tank designer (needs No Step Back)**: self-propelled gun, tank destroyer, self-propelled anti-air and early main battle tank technologies unlock the matching modules.
- **Doctrines**: the 12 modern subdoctrines (4 land, 4 air, 2 naval, 2 special forces) each need a matching technology. The special forces grand doctrines need Arms Against Tyranny or No Compromise, No Surrender, one of the technologies Mountain Warfare, Naval Landing Forces or Static Line, and 60 army experience.
- **Blueprints 103–114**: each one is created once and costs 5 experience of the matching service, charged only when it succeeds. Blueprint 113 is now called "1978 VLS Missile Escort".
