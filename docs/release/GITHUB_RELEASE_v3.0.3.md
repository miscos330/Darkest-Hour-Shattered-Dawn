# Darkest Hour: Shattered Dawn v3.0.3 / 至暗时刻：破碎黎明 v3.0.3

HOI4 `1.20.*` · standalone, single subscription · English & Simplified Chinese
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The release package (about 1.89 GB) is too large for a GitHub release asset. Subscribe on the Steam Workshop, or build it locally with `python -X utf8 tools/build_standalone_release.py`.
> 发行包约 1.89 GB，超过 GitHub 附件上限。请在 Steam 创意工坊订阅，或用 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

## 中文

### 本版要点（自上一公开版 v2.0.0 以来）
- **轴心国全面加强（v3.0.3）**：
  - 德国师数上限提高，征兵法与总动员按史实时间推进，另有有限的补充军征召；
  - 德国空军不再被压制；意大利空军设软/硬上限，多出的产能转向陆军装备；
  - 法国战前陆军压回史实规模；
  - 加强“黄色方案”突破、巴巴罗萨、台风行动与 1942 年“蓝色方案”；
  - 意大利 1940-06 参战、9 月进攻埃及、10-28 进攻希腊，1941-04 巴尔干战役，东非守备加强；
  - 日本 1937–38 对华攻势与 1942 年上半年南进加快；
  - 1941-12-11 德意按三国同盟对美宣战。
- **法国陷落之后**：
  - 停战时法属殖民地转为中立；
  - 1940–42 年维希与自由法国争夺殖民地的事件链：法属赤道非洲、达喀尔、加蓬、叙利亚-黎巴嫩、马达加斯加、火炬行动；
  - 新增驻法军事管理当局（`MBF`，巴黎）；阿尔萨斯、摩泽尔并入德国；
  - 比利时-北法 1940–44 年为军事管理，1944 年后才改为帝国专员辖区。
- **新国家与伪政权**：新四军（`N4A`，皖南→苏北）、菲律宾行政委员会（`PHC`，1943 年改第二共和国）、缅甸行政府（`BRC`，1943 年改缅甸国）成为真正上图的国家；各伪政权的建立加上史实日期门禁。
- **AI 编制**：德国以外的主要国与轴心小国也有 1941–45 年的编制迭代；AI 编制全部显示历史名称。
- **修复**：
  - 日本接收法属印度支那后与德意互相开战（v3.0.2 实测问题）；
  - 丹麦保护国 1940 年被再次宣战；
  - 地图相邻规则 2,990 行报错；
  - 芬兰继续战争改为单独对苏作战；保加利亚、斯洛伐克等国不再被提前卷入战争；
  - 重复的“召回志愿军”外交动作。
- **v2.2–v3.0.2 期间加入的内容**：
  - 1933 年殖民地拆分为独立国家，吞并与附庸引擎；
  - 十二大国全部重做，德国新增 4 条替代路线；更多可创立国家；
  - 科技树扩充并接入自动科研；特殊项目与科学家、情报机构与行动、军工组织；
  - 多瑙河与东线、北海与英联邦、中东/非洲/南美、中国与南洋区域内容；
  - 冷战与核力量、雅尔塔终局、成就与新超级事件；
  - 殖民地总督头像与殖民地变体国旗。

### 测试状态（请先读）
- v3.0.0、v3.0.1、v3.0.2 都实机跑过史实观察局（分别到 1943-11、1945-04、1942-08），**全部零崩溃**。
- **v3.0.3 修后未实机复测**：上面的轴心加强与修复只通过了离线检查（`check_mod` 0 错误、本地化缺失 0、打包校验 8,715 个文件、单元测试 142/142），游戏内效果尚未验证。
- v3.0.2 实测里轴心国整体偏弱：法国 1940-09 才投降，东线 1941 年冬后停滞，日本到 1942-08 仍未拿下东南亚任何国家。v3.0.3 针对这些做了调整，效果待复测。
- 其他已知问题：
  - 1942 年后游戏速度下降；
  - 观察者模式下决议、作战室、成就窗口不可用；
  - error.log 仍有 `create_division_template_command` 报错（引擎与底包固有，不影响运行）；
  - v2.0.0 及更早版本的存档不兼容，请新开局。

## English

### Highlights (since the last public release, v2.0.0)
- **Stronger Axis across the board (v3.0.3)**:
  - higher German division caps, conscription and total mobilisation on the historical schedule, plus limited replacement-army drafts;
  - the Luftwaffe is no longer held back; Italian air force growth has soft/hard caps and the spare industry goes to army equipment;
  - pre-war France is cut back to its historical army size;
  - stronger Fall Gelb breakthrough, Barbarossa, Typhoon and the 1942 Case Blue;
  - Italy enters in June 1940, attacks Egypt in September and Greece on 28 October, joins the Balkan campaign in April 1941, and holds East Africa longer;
  - Japan's 1937–38 China offensives and its early-1942 southern advance are faster;
  - Germany and Italy declare war on the USA on 11 December 1941 under the Tripartite Pact.
- **After the Fall of France**:
  - French colonies turn neutral at the armistice;
  - a 1940–42 Vichy vs Free French event chain: French Equatorial Africa, Dakar, Gabon, Syria–Lebanon, Madagascar, Torch;
  - new Military Administration in France (`MBF`, Paris); Alsace and Moselle go to Germany;
  - Belgium–Northern France is a military administration from 1940 to 1944 and only then becomes a Reichskommissariat.
- **New countries and collaborator regimes**: the New Fourth Army (`N4A`, southern Anhui → northern Jiangsu), the Philippine Executive Commission (`PHC`, Second Republic from 1943) and the Burmese Executive Administration (`BRC`, State of Burma from 1943) are real countries on the map; collaborator regimes now have historical date gates.
- **AI templates**: majors other than Germany and the Axis minors get 1941–45 template updates; every AI template shows a historical name.
- **Fixes**:
  - Japan going to war with Germany and Italy after taking French Indochina (found in the v3.0.2 test);
  - Germany re-declaring war on the Danish protectorate in 1940;
  - 2,990 adjacency-rule error lines;
  - Finland fights a separate Continuation War against the USSR only; Bulgaria, Slovakia and others are no longer dragged into wars early;
  - the duplicate "recall volunteers" diplomatic action.
- **Added during v2.2–v3.0.2**:
  - 1933 colonies split into their own countries, plus an annexation and subject engine;
  - all twelve majors reworked, four German alternate paths, more formable nations;
  - an expanded tech tree with auto-research; special projects and scientists, intelligence agencies and operations, military-industrial organisations;
  - Danube and Eastern Front, North Sea and Commonwealth, Middle East/Africa/South America and China/Southeast Asia content;
  - Cold War and nuclear systems, a Yalta endgame, achievements and new super-events;
  - colonial governor portraits and colonial flag variants.

### Testing status (please read)
- v3.0.0, v3.0.1 and v3.0.2 were each live-tested with historical observe runs (to 1943-11, 1945-04 and 1942-08), **all with zero crashes**.
- **v3.0.3 has not been re-tested in-game after these fixes**: the Axis changes and fixes above have only passed offline checks (`check_mod` 0 errors, 0 missing localisation keys, 8,715 package files verified, 142/142 unit tests).
- In the v3.0.2 test the Axis was weak overall: France only fell in September 1940, the Eastern Front stalled after winter 1941, and Japan had not taken any Southeast Asian country by August 1942. v3.0.3 targets these; results still need a re-test.
- Other known issues:
  - the game slows down after 1942;
  - decisions, the War Room and achievement windows cannot be used in observer mode;
  - error.log still shows `create_division_template_command` lines (engine/base-game behaviour; harmless);
  - saves from v2.0.0 or earlier are not compatible; start a new game.

## Credits / 致谢
Darkest Hour (base framework and map) and Darkest Hour CN (base Chinese localisation and fonts). The New Order: Last Days of Europe inspired some mechanics such as subject autonomy levels; none of its files were copied. Full list: `CREDITS_AND_ATTRIBUTION.md` in the package.
