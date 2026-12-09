# Darkest Hour: Shattered Dawn v4.8.1

Hearts of Iron IV 1.20.* · standalone single subscription · Steam Workshop [3849924516](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)

## 中文说明

**v4.8.1 未经实机测试。** 下列修复只通过了离线门禁（check_mod、公开文本检查、1.20 漂移、基线校验、单元测试、独立包校验），按维护者指令直接发布。

- **设计器**：启用 No Step Back / By Blood Alone 时只保留模块化坦克/飞机设计器，153 条旧式固定型号产线隐藏（无 DLC 时或选"仅经典"规则时保留）；开局型号改为中文名；清除 36 处设计器 AI 配置错误（v4.8.0 中让 AI 反复提交 155 次无效型号）、3 处精炼厂模型错误和 81 条装备枚举警告。
- **中国战场**：加强国民政府持久防御；附庸军阀不再无限扩军；东北抗联 1937 年起义后并入中方战争并获长白山要塞；中共投降后，敌后游击、1939 山东冀中扩张与百团大战仍可触发；「新四军盐城重建军部」推迟到皖南事变之后。
- **欧洲**：法国战役放慢（目标 3–5 周）；西班牙内战延长，内战期间不再释放赤道几内亚；盟军 1943 年 4 月前不再登陆西西里；英国战前军工降低；意属索马里重建与阿尔巴尼亚吞并时机修正。
- **美术**：超级事件海报 #41–#120、20 张决议横幅、183 枚成就徽章、35 个国策、20 个特别计划与 15 个军工组织图标（来源见 docs/HISTORICAL_PHOTO_CREDITS.txt）。

**v4.8.0 实机结果**（观察局 1933-01 → 1941-08-04）：全程未闪退，越过 v4.6.0（1940-06-06）与 v4.7.0（1940-12-13）的闪退点；广东撑到 1936 年两广事变，新四军投降后转入流亡游击，挪威 1940-06 投降，埃塞俄比亚正确复国。但判定不通过：中国 1938 年即濒临投降、东北抗联 22 天覆灭、旧版设计器残留、型号名显示代码、法国两周投降、1941 年明显卡顿。v4.8.1 针对这些问题修改，尚未验证。

旧版本存档不兼容，请新开局。

## English

**v4.8.1 has not been tested in-game.** The fixes below have only passed the offline gates (check_mod, public-text lint, 1.20 drift, baseline verification, unit tests, standalone package verification). It was released on the maintainer's instruction.

- **Designers**: with No Step Back / By Blood Alone only the modular tank and plane designers remain; 153 old fixed-model production lines are hidden (kept without the DLC or with the "classic only" rule). Starting designs get real names. Removed 36 AI designer setting errors (which made the AI retry 155 invalid designs in v4.8.0), 3 refinery model errors and 81 equipment-enum warnings.
- **China**: stronger Nationalist defence; subject warlords no longer grow without limit; the 1937 Northeast uprising joins China's war with Changbai Mountain forts; guerrilla waves, the 1939 Shandong/Hebei expansion and the Hundred Regiments Offensive still fire after the Communists capitulate; the New Fourth Army Yancheng HQ event waits until after the Wannan Incident.
- **Europe**: slower Fall of France (target 3–5 weeks); longer Spanish Civil War with no Equatorial Guinea release during it; no Allied landing in Sicily before April 1943; lower British pre-war industry; fixed timing of the Italian Somaliland rebuild and the annexation of Albania.
- **Art**: super event posters #41–#120, 20 decision banners, 183 achievement badges, 35 focus, 20 special project and 15 MIO icons (sources in docs/HISTORICAL_PHOTO_CREDITS.txt).

**v4.8.0 live result** (observe run 1933-01 to 1941-08-04): no crashes, past the crash points of v4.6.0 (1940-06-06) and v4.7.0 (1940-12-13); Guangdong held until the 1936 Liangguang Incident, the New Fourth Army went underground after capitulating, Norway fell in June 1940 and Ethiopia was restored correctly. It still failed: China was close to capitulating in 1938, the Northeast uprising died in 22 days, the old designer was still present, design names showed raw keys, France fell in two weeks and 1941 was very slow. v4.8.1 changes these; not yet verified.

Saves from older versions are not compatible. Start a new campaign.

The standalone package is about 1.9 GB, so it is distributed through the Steam Workshop rather than as a release asset.
