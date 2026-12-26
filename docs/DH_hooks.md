# DH 外部钩子与非 `DHGE_` 标识登记表

本文件用于集中登记本扩展（`DH Germany Expanded`）为了与 Darkest Hour 本体互操作而**读取、写入或引用的非 `DHGE_` 标识**（如旗标、变量、scripted_effect、scripted_trigger、国策 ID、事件 ID、外观标签、闲置精神与图标）。

规则：
1. 本扩展新增的一切文件、国策、事件、决议、精神、变量、旗标均以 `DHGE_` 开头。
2. 任何不以 `DHGE_` 开头但在本扩展脚本中作为**写入目标或桥接钩子**出现的 DH 标识，必须先在此表登记并注明 DH 来源文件与行号，供 `tools/check_mod.py` 校验及 DH 更新后逐项回归。
3. 下表按 `| 标识 | 类型 | 用途 | DH 来源位置 | 状态 |` 格式维护，`tools/check_mod.py` 会解析第一列作为白名单。

## 已登记的 DH 外部标识

| 标识 | 类型 | 用途 | DH 来源位置 | 状态 |
|---|---|---|---|---|
| `GER_fascist` | focus_tree | 德国主国策树（受控补丁挂载 `shared_focus`） | `common/national_focus/GER_focus.txt:3` | 已核实（M0） |
| `GER_Reichswehr` | focus | 德国解除凡尔赛编制锁前置判断 | `common/national_focus/GER_focus.txt:168` | 已核实（M0） |
| `GER_The_Brown_Revolution` | focus | 占位国策（M2+ 解锁后调用 `load_focus_tree = DHGE_GER_brown_revolution` 切入独立大树） | `common/national_focus/GER_focus.txt:238` | 已启用（M2+） |
| `GER_Oberkommando_Putsch` | focus | 占位国策（M3 解锁后切入 `DHGE_GER_military_empire` 81 国策大树） | `common/national_focus/GER_focus.txt:3288` | 已启用（M3） |
| `GER_Walk_in_the_Backyard` | focus | 与 `GER_Oberkommando_Putsch` 互斥的原版历史国策 | `common/national_focus/GER_focus.txt:3312` | 已核实（M3） |
| `GER_Chancellor_Hitler` | focus | 1933 开局首国策（M3/M4/M5 危机分歧前置） | `common/national_focus/GER_focus.txt:14` | 已核实（M3） |
| `GER_The_Final_Struggle` | focus | 占位国策（M6 解锁；v2.9.0 起退休 1f 桥接树，直切 `DHGE_GER_act2a_hegemony` 第二幕霸权树） | `common/national_focus/GER_focus.txt:4214` | 已启用（M6 / v2.9.0） |
| `GER_Unternehmen_Kolibri` | focus | DH 历史线长刀之夜国策（M6 继任危机前置） | `common/national_focus/GER_focus.txt:273` | 已核实（M6） |
| `GER_SS` / `GER_GREATER_REICH` / `GER_GREATER_GERMANIC_REICH` / `GER_NSDAP_GCW` | cosmetic_tag | DH 党卫队骑士团国/大德意志/大日耳曼/党国外观标签 | `localisation/english/countries_l_english.yml:24-37` | 已启用（M6） |
| `GER_Albert_Speer` / `GER_Hermann_Goring` / `GER_Martin_Bormann` / `GER_Joseph_Goebbels` / `GER_Erwin_von_Witzleben` | character | DH 历史线继任巨头与党卫队清洗目标 | `common/characters/GER.txt` | 已核实（M6） |
| `RTU` / `RUR` / `RSB` | country_tag | DH 原版预留但未启用的远东三专员辖区（突厥斯坦/乌拉尔/西伯利亚，M6 正式启用） | `common/country_tags/00_countries.txt`, `history/countries/{RTU,RUR,RSB}*` | 已启用（M6） |
| `405` / `653` / `568` | state_id | 塔什干 / 斯维尔德洛夫斯克 / 克拉斯诺亚尔斯克（`RTU`/`RUR`/`RSB` 首府州） | `history/countries/{RTU,RUR,RSB}*` | 已启用（M6） |
| `GER_Adolf_Hitler` / `GER_Adolf_Hitler_Deputy` | character/idea | DH 希特勒人物与总理顾问精神（M2+/M3/M4/M5/M6 政变/继任清理目标） | `common/characters/GER.txt`, `events/GER_events.txt:250,606` | 已核实（v1.1） |
| `GER - Germany.txt` | history_override | 受控历史补丁（开局招募全部 52 名 `DHGE_*` 人物，各角色用 `visible` 严格按路线旗标隔离） | `history/countries/GER - Germany.txt:380` | 已启用（v1.1） |
| `GER_Treaty_of_Versailles` | idea | DH 凡尔赛条约惩罚精神（M3/M4/M5 废除目标） | `common/ideas/GER.txt` | 已核实（M3） |
| `GER_OKH` / `GER_EMPIRE` / `GER_GREATER_KAISERREICH` | cosmetic_tag | DH 德国军政府 / 帝国 / 大德意志帝国外观标签与旗帜 | `localisation/english/countries_l_english.yml:30-43`, `gfx/flags/` | 已启用（M3） |
| `GER_Heinrich_Himmler` / `GER_Reinhard_Heydrich` / `GER_Ferdinand_Schorner` | character | DH 党卫队与希特勒死忠（M3/M4/M5 清洗目标） | `common/characters/GER.txt` | 已核实（M3） |
| `GER_Ludwig_Beck` / `GER_Henning_von_Tresckow` / `GER_Wilhelm_II` / `GER_Wilhelm_III` | character | DH 反纳粹将领与霍亨索伦皇室（M3 晋升/登基目标） | `common/characters/GER.txt` | 已核实（M3） |
| `28` | state_id | DH 阿尔萨斯-洛林州编号（M3 复辟核心） | `history/states/` | 已启用（M3） |
| `GER_WEIMAR` | cosmetic_tag | DH 魏玛共和国黑红金旗帜与外观标签 | `gfx/flags/GER_WEIMAR.tga` | 已启用（M4） |
| `GER_Enabling_Act` | focus | DH 授权法国策（M4 魏玛宪政阻止入口前置条件） | `common/national_focus/GER_focus.txt` | 已核实（M4） |
| `GER_Otto_Wels` / `GER_Konrad_Adenauer` / `GER_Theodor_Heuss` / `GER_Franz_von_Papen` | character | DH 魏玛民主/保守领导人（M4 四子支执政目标） | `common/characters/GER.txt` | 已核实（M4） |
| `GER_KPD` | cosmetic_tag | DH 德共红旗与外观标签 | `gfx/flags/GER_KPD_communist.tga` | 已启用（M5） |
| `GER_Ernst_Thalmann` / `GER_Walter_Ulbricht` / `GER_Otto_Ruhle` / `GER_Ernst_Toller` / `GER_Otto_Grotewohl` | character | DH 德国左翼/共产/社会主义领导人（M5 四子支执政目标） | `common/characters/GER.txt` | 已核实（M5） |
| `GER_Hitler_Youth` | idea | DH 希特勒青年团精神（M2+ 革命青年团替换目标） | `common/ideas/GER.txt:49` | 已启用（M2+） |
| `GER_Werner_von_Blomberg` | character | DH 德国将领（M2+ 人民军清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Wilhelm_Keitel` | character | DH 德国将领（M2+ 将领清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Alfred_Jodl` | character | DH 德国将领（M2+ 将领清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Gerd_von_Rundstedt` | character | DH 德国将领（M2+ 人民军清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Wilhelm_Ritter_von_Leeb` | character | DH 德国将领（M2+ 人民军清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Paul_Hausser` | character | DH 党卫队将领（M2+ 将领清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Sepp_Dietrich` | character | DH 党卫队将领（M2+ 将领清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Felix_Steiner` | character | DH 党卫队将领（M2+ 将领清洗目标） | `common/characters/GER.txt` | 已核实（M2+） |
| `GER_Kurt_von_Schleicher` | character | DH 德国将领（M2+ 折中线晋升元帅目标） | `common/characters/GER.txt:543` | 已核实（M2+） |
| `PRU_Ecuador_War` | country_flag | 秘厄正式战争结束后清除秘鲁的战争标记，避免过期胜利事件再次结算 | `events/PRU_events.txt:155,291,408`（6.3.0） | 已核实（6.5.0 P2） |
| `SA_Coup` | country_flag | 触发 DH 现成冲锋队政变后续事件链（`.3~.9`） | `events/GER_events.txt:1050` | 已启用（M2） |
| `SA_Coup_Unlocked` | country_flag | DH 占位国策 `GER_The_Brown_Revolution` 条件旗标 | `common/national_focus/GER_focus.txt:250` | 已启用（M2） |
| `Purge_SA` | country_flag | DH 历史线清理冲锋队旗标（M2 入口清除） | `events/GER_events.txt:1036` | 已启用（M2） |
| `Purge_SA_Unlocked` | country_flag | DH 历史线蜂鸟行动条件旗标（M2 入口清除） | `events/GER_events.txt:1133` | 已启用（M2） |
| `money` | variable | DH 国家资金变量（只读判断阈值） | `history/countries/GER - Germany.txt:13` | 已核实（M0） |
| `character_token` | variable | DH 原生双肖像角色标识（v5.5.0 静态展开 `DHGE_v550_char_tokens_effects.txt` 替代 `DH_on_startup.txt` `meta_effect` 循环） | `common/on_actions/DH_on_startup.txt` | 已启用（v5.5.0） |
| `expenses_from_our_nuclear_upkeep` | variable | v2.8.0 核武库每周维护开支（负值，与 Patch 22 `expenses_from_our_navy_air_spending` 符号一致，按月 ×4 扣费并显示于 Patch 28 `MONEY_TOOLTIP`） | `common/scripted_effects/DHGE_v280_demob_upkeep_effects.txt`, `localisation/*/_Money_l_*.yml` | 已启用（v2.8.0） |
| `money_to_gain` | temp_variable | DH 货币增减接口入参 | DH 货币 scripted_effects | 已核实（M0） |
| `add_money_with_inflation_included_with_tooltip_effect` | scripted_effect | DH 含通胀扣款/拨款标准接口 | DH 货币 scripted_effects | 已核实（M0） |
| `amount_of_money_to_check` | temp_variable | DH 含通胀余额检查入参 | `common/scripted_guis/_Decision_category_scripted_gui.txt:300` | 已核实（M1A） |
| `has_specific_amount_of_money_with_inflation_included` | scripted_trigger | DH 含通胀余额检查标准接口 | DH 货币 scripted_triggers | 已核实（M0） |
| `unemployment_value` | temp_variable | DH 失业率变更入参 | DH 失业 scripted_effects | 已核实（M0） |
| `add_unemployment_effect` | scripted_effect | DH 失业率变更标准接口 | DH 失业 scripted_effects | 已核实（M0） |
| `reserve_or_militia_id` | temp_variable | DH 预备役/民兵编号入参（10=SA, 11=SS） | `common/national_focus/GER_focus.txt:297` | 已核实（M0/M2） |
| `add_possible_reserve_or_militia_effect` | scripted_effect | DH 预备役/民兵新增标准接口 | `common/national_focus/GER_focus.txt:30` | 已核实（M0/M2） |
| `remove_possible_reserve_or_militia_effect` | scripted_effect | DH 预备役/民兵移除标准接口 | `common/national_focus/GER_focus.txt:300` | 已核实（M2） |
| `faction_id` | temp_variable | DH 派系系统编号入参（16=SA, 17=SS, 29=NSDAP, 30=State, 31=Conglomerates, 36=Church） | `common/scripted_effects/_Factions_scripted_effects.txt` | 已核实（M2） |
| `influence_to_add` | temp_variable | DH 派系影响力变更入参 | `common/scripted_effects/_Factions_scripted_effects.txt` | 已核实（M2） |
| `loyalty_to_add` | temp_variable | DH 派系忠诚度变更入参 | `common/scripted_effects/_Factions_scripted_effects.txt` | 已核实（M2） |
| `force_remove_active_faction_tooltip` | temp_variable | DH 移除活跃派系提示开关 | `common/scripted_effects/_Factions_scripted_effects.txt:349` | 已核实（M2） |
| `remove_active_faction` | scripted_effect | DH 移除活跃派系标准接口 | `common/scripted_effects/_Factions_scripted_effects.txt:351` | 已核实（M2） |
| `change_faction_influence` | scripted_effect | DH 修改派系影响力标准接口 | `common/scripted_effects/_Factions_scripted_effects.txt:6` | 已核实（M2） |
| `change_faction_loyalty` | scripted_effect | DH 修改派系忠诚度标准接口 | `common/scripted_effects/_Factions_scripted_effects.txt:167` | 已核实（M2） |
| `set_ger_army_faction_id` | scripted_effect | DH 德国陆军派系动态选择接口（18/19） | `common/scripted_effects/_Factions_scripted_effects.txt:571` | 已核实（M2） |
| `One_Demarcator` | loc_key | DH 国策奖励分隔线提示键 | `common/national_focus/GER_focus.txt:814` | 已核实（M1B） |
| `1057` | state_id | DH 柏林州编号（日耳曼尼亚工程 / 冲锋队突击师部署目标） | `history/states/1057-Berlin.txt` | 已核实（M1B/M2） |
| `SPA` | country_tag | DH 西班牙主标签（秃鹰军团内战条件） | `common/country_tags/00_countries.txt:324` | 已核实（M1B） |
| `GER_Historical` | ai_strategy_plan | DH 德国历史线 AI 计划（受控补丁插入 16 国策并预埋 `DHGE_ai_override` 与 `DHGE_GER_PATH` 退出钩子） | `common/ai_strategy_plans/GER.txt:1` | 已核实（M1B/M2） |
| `GER_Berlin_Moscow_Alliance` | ai_strategy_plan | DH 德苏联盟 AI 计划（受控补丁同步加入 `DHGE_ai_override` 与 `DHGE_GER_PATH` 退出钩子） | `common/ai_strategy_plans/GER.txt:137` | 已核实（M2） |
| `GER_SA` | cosmetic_tag | DH 德意志社会主义工人国外观标签与旗帜 | `events/GER_events.txt:1241`, `gfx/flags/GER_SA.tga` | 已核实（M2） |
| `RULE_GROUP_COUNTRY_PATHS` | game_rule_group | DH 国家路线游戏规则分组 | `common/game_rules/00_game_rules.txt:622` | 已核实（M2） |
| `RNR` / `RND` / `RBF` / `RKS` / `GGP` / `ROS` / `RUK` / `RMO` / `RKA` | country_tag | DH 原版 9 个德国专员辖区/总督府标签（M2+ 复用并挂载 `DHGE_AUTONOMY_Sturmkommissariat` 与 `DHGE_SA_*` 外观标签） | `common/decisions/_Occupation_GER_decisions.txt` | 已启用（M2+） |
| `806` / `85` / `9` | state_id | DH 萨尔兰 / 但泽 / 波希米亚州编号（M2+ 扩张国策条件与核心判定） | `history/states/` | 已启用（M2+） |
| `110` / `7` / `6` / `141` / `88` / `12` / `202` / `219` / `229` / `1027` / `126` | state_id | DH 11 个冲锋队专员辖区首府州编号（奥斯陆/阿姆斯特丹/布鲁塞尔/斯德哥尔摩/克拉科夫/里加/基辅/莫斯科/巴库/巴黎/伦敦） | `history/states/` | 已启用（M2+） |
| `134` / `135` / `404` | strategic_region | DH 高加索三个战略区编号（外高加索/前高加索/北高加索，M2+ 高加索专员辖区划界） | `map/strategicregions/{134,135,404}-*.txt` | 已启用（M2+） |
| `AI_Using_Premade_Templates` | country_flag | DH 9 大国预制锁定编制驱动旗标（v3.0 Track B 接管首月清除以阻断 DH 旧坏编持续膨胀） | `events/_System_events.txt:343`, `common/on_actions/DH_AI_Templates_on_actions.txt:7` | 已启用（v3.0） |
| `GER_Barbarossa_Allowed` | country_flag | DH 德国巴巴罗萨作战许可旗标（v3.0.3 1941 夏末历史 AI 防卡死兜底触发时同步补齐） | `common/national_focus/GER_focus.txt:4055`, `common/ai_strategy/GER.txt:2068` | 已启用（v3.0.3） |
| `Spanish_Civil_War` | global_flag | DH 1936 西班牙内战爆发全局旗标（v3.0.3 西班牙历史线与国民军分支入口前置） | `events/SPA_events.txt:442` | 已启用（v3.0.3） |
| `Fall_of_France` | global_flag | DH 法国陷落全局旗标（v3.0.3 日本南进/轴心战时分支入口前置） | `events/FRA_events.txt:3618` | 已启用（v3.0.3） |
| `SPN` | country_tag | DH 1936 西班牙内战国民军标签（v3.0.3 共享西班牙 210 国策树并锁定历史佛朗哥线） | `events/SPA_events.txt:419` | 已启用（v3.0.3） |
| `DH_Country_Optimised` | country_flag | DH 每周资金循环跳过旗标（v2.0.1 开局仅标记 12 个 1 州 0 IC 的 AI 微型国，玩家接管时由 `DH_on_weekly.txt` 自动清除） | `common/on_actions/DH_on_weekly.txt:7` | 已启用（v2.0.1） |
| `ECON_SPHERE_LEADER` | variable | v2.2.0 经济势力圈宗主 TAG 国家变量（共享于经济势力圈地图模式与双边关税圈外交动作） | `common/map_modes/DHGE_map_modes.txt`, `common/scripted_diplomatic_actions/DHGE_v220_diplo_actions.txt` | 已启用（v2.2.0） |
| `HAS_ECON_SPHERE` | country_flag | v2.2.0 经济势力圈核心圈主国家旗标（共享于经济势力圈地图模式与双边关税圈外交动作） | `common/on_actions/DHGE_v220_qol_on_actions.txt`, `common/scripted_diplomatic_actions/DHGE_v220_diplo_actions.txt` | 已启用（v2.2.0） |
| `War_Exhaustion_Modifier` | dynamic_modifier | DH 三战战争疲惫动态修正（v2.3.0 `DH_on_weekly.txt` 在和平或进入第四幕/1946–1962 后平滑清理残留疲惫及配套变量/旗标） | `common/dynamic_modifiers/DH_UN_dynamic_modifiers.txt:53`, `common/scripted_effects/_UN_scripted_effects.txt:1122` | 已启用（v2.3.0） |
| `Pailingmiao_Split` | global_flag | DH 绥境蒙政会分立全局旗标（v5.2.0 1936.1–2 百灵庙兵变与绥远抗战前置，解锁 `MEN_Suiyan_campaign` 决议链路） | `common/decisions/MEN_decisions.txt:94,100` | 已启用（v5.2.0） |
| `current_loans_sum` | variable | DH 国家未偿债务总额（v2.3.0 Patch 23 战后还债决议 `DHGE_postwar_debt_retirement_dec` 读取并扣减本金） | `common/scripted_effects/_money_scripted_effects.txt:280`, `common/decisions/_Money_decisions_decisions.txt` | 已启用（v2.3.0） |
| `current_inflation` | variable | DH 通胀率变量（v2.3.0 Patch 23 通过 `add_inflation_with_tooltip_effect` 在战后财政退出决议中平滑压降通胀） | `common/scripted_effects/_money_scripted_effects.txt:80`, `common/on_actions/DH_on_weekly.txt:59` | 已启用（v2.3.0） |
| `add_money_with_tooltip_effect` | scripted_effect | DH 资金增减标准接口（不含通胀倍率，v2.3.0 战后财政退出决议与美国 90 天战争债券复用） | `common/scripted_effects/_money_scripted_effects.txt:23` | 已启用（v2.3.0） |
| `add_inflation_with_tooltip_effect` | scripted_effect | DH 通胀变更标准接口（自带下限夹紧，v2.3.0 Patch 23 战后财政退出决议复用） | `common/scripted_effects/_money_scripted_effects.txt:80` | 已启用（v2.3.0） |
| `economy_decisions` | decision_category | DH 原生财政经济决议分类（v2.3.0 Patch 23 幂等追加 `DHGE_postwar_debt_retirement_dec` 与 `DHGE_postwar_demob_dividend_dec`） | `common/decisions/_Money_decisions_decisions.txt:4` | 已启用（v2.3.0） |
| `law_civilian_economy` / `law_early_mobilisation` | idea | DH 民用经济 / 早期动员法案（v2.3.0 Patch 23 战后复员红利决议前置与渐进动员追踪） | `common/ideas/_Economic_Policy.txt` | 已启用（v2.3.0） |
| `incumbent_deputy_var` | variable | DH 原生在任副手/首相角色 ID 变量（v3.1.0 为 `mod/` 全部 105 名 `Deputy_Leader` 补齐 `OWNER = { set_variable / clear_variable = incumbent_deputy_var }` 与 `mark_focus_tree_layout_dirty = yes`） | `common/characters/HUN.txt:52`, `common/characters/SPA.txt:17` | 已启用（v3.1.0） |
| `war_exhaustion_check` | temp_variable | DH 三战疲惫度阈值临时参数（v4.5.0 Sprint 3E `UN_War_Exhaustion.2` 事件驱动分发复用） | `events/_UN_events.txt`, `common/on_actions/DHGE_v450_major_mtth_on_actions.txt` | 已启用（v4.5.0） |
| `total_support_to_check` | temp_variable | DH 法国议会支持度阈值临时参数（v4.5.0 Sprint 3E `FRA_Government_Collapse.1` 事件驱动分发复用） | `events/FRA_events.txt`, `common/on_actions/DHGE_v450_major_mtth_on_actions.txt` | 已启用（v4.5.0） |
| `operation_id` | temp_variable | DH 作战室行动 ID 临时参数（v4.5.0 Sprint 3E `GER_Unternehmen_Barbarossa.4` 事件驱动分发复用） | `events/GER_events.txt`, `common/on_actions/DHGE_v450_major_mtth_on_actions.txt` | 已启用（v4.5.0） |
| `amount` | temp_variable | DH 作战室行动进度阈值临时参数（v4.5.0 Sprint 3E `GER_Unternehmen_Barbarossa.4` 事件驱动分发复用） | `events/GER_events.txt`, `common/on_actions/DHGE_v450_major_mtth_on_actions.txt` | 已启用（v4.5.0） |
| `inflation_political_power_gain` | variable | DH 通胀动态修正政治点惩罚变量（v5.1.0 Slot 2 月度经济调度复写） | `common/dynamic_modifiers/dh_money_dynamic_modifiers.txt:5`, `common/scripted_effects/_money_scripted_effects.txt:119` | 已启用（v5.1.0） |
| `inflation_stability_factor` | variable | DH 通胀动态修正稳定度惩罚变量（v5.1.0 Slot 2 月度经济调度复写） | `common/dynamic_modifiers/dh_money_dynamic_modifiers.txt:4`, `common/scripted_effects/_money_scripted_effects.txt` | 已启用（v5.1.0） |
| `loans_amount` | temp_variable | DH 自动借贷脚本 `take_loan_effect` 笔数入参（v5.1.0 Slot 2 月度经济调度复用） | `common/scripted_effects/_money_scripted_effects.txt:268` | 已启用（v5.1.0） |
| `show_automatic_loan_popup` | variable | DH 自动借贷弹窗显示旗标变量（v5.1.0 Slot 2 月度经济调度写入） | `common/scripted_guis/_Money_scripted_gui.txt:1051` | 已启用（v5.1.0） |
| `automatic_loan_amount` | variable | DH 自动借贷弹窗借贷笔数显示变量（v5.1.0 Slot 2 月度经济调度写入） | `common/scripted_guis/_Money_scripted_gui.txt:1061`, `localisation/english/_Money_l_english.yml:125` | 已启用（v5.1.0） |
| `hoover_commission_funds` | variable | DH 联合国胡佛委员会资金池变量（v5.2.0 自退役 `DH_on_weekly.txt` 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `hoover_last_income` | variable | DH 联合国胡佛委员会上期收入变量（v5.2.0 自退役 `DH_on_weekly.txt` 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `un_hoover_dirty_d` | variable | DH 联合国胡佛委员会界面脏标记（v5.2.0 自退役 `DH_on_weekly.txt` 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `United_Nations_Hoover_Commission` | global_flag | DH 联合国胡佛委员会激活全局旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `United_Nations_Hoover_Commission_Over` | global_flag | DH 联合国胡佛委员会结束全局旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `United_Nations_Hoover_Commission_Failed` | global_flag | DH 联合国胡佛委员会失败全局旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `War_Exhaustion_Times_Up` | country_flag | DH 三战战争疲惫时限到期旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `War_Exhaustion_The_Ticking_Clock` | country_flag | DH 三战战争疲惫倒计时旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `World_War_3_War_Effort_Collapsed` | country_flag | DH 三战战时动员崩盘旗标（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_current_tier` | variable | DH 三战战争疲惫当前阶段变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `un_war_exhaustion_progress` | variable | DH 联合国阵营三战疲惫进度变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `su_war_exhaustion_progress` | variable | DH 苏联阵营三战疲惫进度变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_modifier_half` | variable | DH 三战疲惫半档修正变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_modifier_one_quarter` | variable | DH 三战疲惫四分之一档修正变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_modifier_three_quarters` | variable | DH 三战疲惫四分之三档修正变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_last_casualties_k` | variable | DH 三战疲惫上期伤亡计数变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_casualties_counted_k` | variable | DH 三战疲惫累计伤亡计数变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `war_exhaustion_passive` | variable | DH 三战疲惫被动增量变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `the_clock_ticks_on_value` | variable | DH 三战疲惫时钟计数值变量（v5.2.0 迁入 Slot 2 月度调度） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `SOV_Stalin_Paranoia` | variable | DH 苏联大清洗偏执度变量（v5.2.0 自退役 `on_weekly_SOV` 迁入 Slot 2 月度调度，×4.33 缩放） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `GER_Influence` | variable | DH 德国多瑙河影响力变量（v5.2.0 自退役 `on_weekly_GER` 迁入 Slot 2 月度调度，×4.33 缩放） | `common/scripted_effects/DHGE_v500_scheduler_effects.txt` | 已启用（v5.2.0） |
| `Allows_Authoritarian_Ministers` | country_flag | DH 威权阁员许可旗标（v6.4.0 仅在 1946 开局为共产党执政的罗马尼亚安放米哈伊一世副手时临时设置并随即清除） | `common/scripted_triggers/_General_scripted_triggers.txt:237` | 已启用（v6.4.0） |
| `Allows_Fascists_Ministers` | country_flag | DH 法西斯阁员许可旗标（九月密谋恢复共和国时设置：政府换成民主以后，仍在任的部长和仍有效的法律不会当场被撤下） | `common/scripted_triggers/_General_scripted_triggers.txt:236` | 离线检查通过，未实机 |
| `Suiyan_Campaign` | global_flag | DH 绥远战役已发生旗标（v6.5.0 晚于战役的开局由台账预设，避免重演） | `common/decisions/MEN_decisions.txt:105,128` | 已启用（v6.5.0） |
| `GER_flag_Reichstag_Fire` | country_flag | DH 国会纵火案已发生旗标（v6.5.0 晚于事件的开局由台账预设，避免重演） | `events/GER_events.txt:495,540` | 已启用（v6.5.0） |
| `ITA_Won_Against_Ethiopia` | global_flag | DH 意大利已征服埃塞俄比亚旗标（1938 开局由台账预设，避免重演战争） | `common/scripted_effects/DHGE_s38_ledger_effects.txt` | 离线检查通过，未实机 |
| `End_of_Czechoslovakia` | global_flag | DH 捷克斯洛伐克灭亡旗标（1938 历史线由定日事件 `DHGE_s38_ger.823` 在 1939-03-15 替 AI 德国设，代替决议 `GER_End_of_Czechoslovakia`） | `common/decisions/GER_decisions.txt`、`events/DHGE_s38_history.txt` | 离线检查通过，未实机 |
| `CHI_Sino_Japanese_War` | global_flag | DH 全面抗战已爆发旗标（1938 开局由台账预设，避免重演卢沟桥） | `common/scripted_effects/DHGE_s38_ledger_effects.txt` | 离线检查通过，未实机 |
| `CHI_NAP_with_Soviets` | country_flag | DH 中苏互不侵犯条约已签旗标（1938 开局由台账预设） | `common/scripted_effects/DHGE_s38_ledger_effects.txt` | 离线检查通过，未实机 |
| `Allows_Socialists_Ministers` | country_flag | DH 社会主义阁员许可旗标（1938 开局共和国保留，国民军建国时清除） | `common/scripted_effects/DHGE_s38_spain_effects.txt` | 离线检查通过，未实机 |
| `show_dh_message_log_window` | variable | DH 消息窗口开关（选边改打国民军后重新打开） | `common/on_actions/DH_on_startup.txt:71` | 离线检查通过，未实机 |
| `ITA_Ethiopian_Unrest_partisan` | variable | DH 意属东非抵抗强度（1938 开局沿用旧事件的 0.5） | `common/dynamic_modifiers/DH_ITA_dynamic_modifiers.txt` | 离线检查通过，未实机 |
| `ITA_Ethiopian_Unrest_damage` | variable | DH 意属东非抵抗破坏（同上） | `common/dynamic_modifiers/DH_ITA_dynamic_modifiers.txt` | 离线检查通过，未实机 |
| `faction_influence_7` | variable | DH 日本派系影响力（派系 7，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_7` | variable | DH 日本派系忠诚（派系 7，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_influence_8` | variable | DH 日本派系影响力（派系 8，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_8` | variable | DH 日本派系忠诚（派系 8，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_influence_9` | variable | DH 日本派系影响力（派系 9，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_9` | variable | DH 日本派系忠诚（派系 9，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_influence_10` | variable | DH 日本派系影响力（派系 10，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_10` | variable | DH 日本派系忠诚（派系 10，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_influence_25` | variable | DH 日本派系影响力（派系 25，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_25` | variable | DH 日本派系忠诚（派系 25，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_influence_26` | variable | DH 日本派系影响力（派系 26，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |
| `faction_loyalty_26` | variable | DH 日本派系忠诚（派系 26，1938 开局第 1 小时写入） | `common/scripted_effects/_Factions_scripted_effects.txt` | 离线检查通过，未实机 |

## 已登记的 `dh_base_patch_specs.py` v2.3.0 幂等底层补丁

- **Patch 21 (`_patch_v230_curated_subideologies`)**：向 `common/ideologies/00_ideologies.txt` 五大意识形态组幂等追加 **47** 个精选历史子意识形态（`fascist +10 / authoritarian +10 / democratic +11 / socialist +8 / communist +8`，保留全部 41/41 DH 原生子意识形态，合计 **88** 个；全部标记 `can_be_randomly_selected = no`；其中 45 个由 `DHGE_v230_laws_mio_l_*.yml` 本地化，`national_bolshevism` 与 `metaxism` 复用 DH 原生 `parties_l_*.yml`）。
- **Patch 22 (`_patch_v230_naval_air_money_upkeep`，v2.5.1 调优)**：向 `common/scripted_triggers/_money_scripted_triggers.txt` 的 `calculate_money_expenses`（`calculate_army_spending_modifiers = yes` 之后）幂等注入（并支持 `--preserve-base` 从旧值原地升级）`hidden_trigger` 包裹的保守海空军维护费（`num_ships` / `num_deployed_planes`）。严格保留 AI 财政兜底：对 `DH_Country_Optimised`、`DHGE_colonial_passive_admin` 以及 `money <= 600`（v2.5.1 由 `300` 上调）的 AI 收取 `0`；AI 仅按平时 `0.20x` / 战时 `0.08x`（v2.5.1 由 `0.12x` 下调）计费且上限 `12%` 总收入；玩家维护费保持不变（上限 `35%` 总收入且硬底 `-45/wk`）。
- **Patch 23 (`_patch_v230_postwar_fiscal_decisions`)**：向 `common/decisions/_Money_decisions_decisions.txt` 的 `economy_decisions` 块末尾幂等追加 `DHGE_postwar_debt_retirement_dec`（和平期偿还 200 贷款并降通胀 1.5%，180d 冷却）与 `DHGE_postwar_demob_dividend_dec`（1945 后和平复员红利 +200 资金 / -1% 通胀 / +2% 稳定，365d 冷却）。

## 已登记的 v2.4.0 受控 DH 覆写与新增引擎兼容文件

- **科技树扩展（8 项新增覆写，与 v2.1.0 原有 4 项及 `interface/countrytechtreeview.gui` 共同覆盖全部 12 个可见分页，`524 -> 681` 项科技、`0` 环）**：`AIR_Heavy_Aircraft.txt`、`AIR_Light_Aircraft.txt`、`LAND_Armor.txt`、`LAND_Artillery.txt`、`LAND_Infantry.txt`、`LAND_Special_Forces.txt`、`LAND_Support_Companies.txt`、`Rocketry_And_Nuclear.txt`；与 `dh_base_patch_specs.py` 中 `POWER_GRID_TECHS`、`LAND_Special_Forces.txt` 去重边及 `countrytechtreeview.gui` 补丁完全兼容且幂等（`apply=0, verify=[]`）。
- **兵种与装备数值平衡（5 项最小化覆写 + 2 项尾缀加载文件）**：`common/units/UNIT_Anit_Tank.txt`、`common/units/UNIT_Anti_Air.txt`、`common/units/equipment/LAND_Artillery.txt`、`common/units/equipment/LAND_Armor_Medium.txt`、`common/units/equipment/LAND_Armor_Heavy_Super.txt`（共 21 处单数值调整：线列 AT/AA 宽度 `3 -> 1`、牵引炮软攻上调、SPG 软攻回调、1944 超重坦 IC `150 -> 240`），以及 `common/units/equipment/zzz_DHGE_v240_postwar_tiers_eq.txt`（v2.4.0，扩展 `APC_equipment`/`medium_armor_equipment`/`SS_equipment`）与 `common/units/equipment/zzz_DHGE_v280_late_coldwar_eq.txt`（v2.8.0，按字典序加载于 `AIR_*`/`LAND_*`/`SEA_*` 及 `zzz_DHGE_v240_postwar_tiers_eq.txt` 之后，新增 1 个原型 `dhge_attack_heli_equipment` + 28 个 1958–1964 冷战装备世代，`0` 前向引用）。
- **特别项目脚本常量（增量 `DHGE_` 文件，0 碰撞）**：`common/script_constants/DHGE_v240_sp_constants.txt` 恢复原版 HOI4 `1.20.1.0` `sp_complexity`（`small`/`medium`/`large`/`insane`），因 `descriptor.mod` 启用 `replace_path="common/script_constants"`，供 `DHGE_v240_projects.txt` 使用原版 `complexity = sp_complexity.*` 语法。
- **开局科研槽微调（复用既有 `mod/history/countries/` 覆写）**：`ENG - Britain.txt` 与 `FRA - France.txt` 的 `set_research_slots` 由 `3 -> 4`，匹配 `+157` 项科技扩展并与 `GER`/`USA`/`JAP` 持平；`SOV`（`3` 槽 + `industrializing_economy` `-30%`）与 `ITA`（`3` 槽 + `5` 国策槽）保持不变，确保 `v2.2.2` 巴巴罗萨平衡零回归。
- **冷战 Stage-5 AI 编制挂钩说明**：`common/ai_templates/DHGE_v240_ai_templates.txt` 中 `CW_Stage5_*` 对未锁编制核心国（`CHI`/`PRC`/`SPA`/`TUR`）在 `1948.1.1` 后自动生效；对预制锁编 8 大国保留 `DHGE_ai_tpl_stage_5` 旗标门控，未在 `DHGE_ai_templates_on_actions.txt` 中盲目置位以避免与 `country_lock_all_division_template = yes` 冲突。

## 已登记的 `dh_base_patch_specs.py` v2.4.1 幂等底层补丁

- **Patch 24 (`_patch_v241_map_modes_debounce`)**：在 `common/on_actions/DH_Map_Modes_on_actions.txt` 为高频 `on_state_control_changed`（7 天 `DHGE_mm_upd_cd`）与 `on_war`（1 天 `DHGE_mm_war_cd`）调用 `dh_map_mode_update_custom_map_modes_effects = yes`（内部使用 `mapmode =`）增加全局防抖旗标，抑制 1942 战时地图模式重复重建卡顿；校验器同时禁止非法 `map_mode =`。
- **Patch 25 (`_patch_v241_script_enums_equipment`)**：向 `common/script_enums.txt` 的 `script_enum_equipment_bonus_type` 幂等登记全部 **25** 个 v2.4.0 新增装备原型与世代标识（`light/heavy_sp_artillery`、`light/heavy_tank_destroyer`、`light/heavy_sp_anti_air`、`sam_equipment`、`dhge_ifv_equipment_1955`、`dhge_mbt_equipment_1950/1956`、`dhge_ssn_equipment_1956`），消除 25 条启动期告警。
- **Patch 26 (`_patch_v241_sov_antitank_oob`)**：修复 `history/units/SOV_antitank.txt:34` 非法占位符 `location = XXX # Narofominsk` 为已核实省份 `6348`（Naro-Fominsk，属州 `219-Moskva`），并移除多余 UTF-8 BOM。
- **Patch 27 (`_patch_v241_sov_econ_policy_unlock`)**：在 `common/ideas/_Economic_Policy.txt`（`mixed_economy` / `planned_economy`）中将已移除的 DH 原生国策 `SOV_Pragmatic_Approach_to_Target_Figures` 替换为 `date > 1936.1.1`，解除玩家苏联被永久锁死在 `industrializing_economy` 的问题。

## 已登记的 v2.5.0 受控 DH 覆写与 `dh_base_patch_specs.py` 幂等底层补丁

- **MIO 政策受控覆写（3 项，登记于 `ALLOWED_COLLISION_PATHS`）**：`common/military_industrial_organization/policies/_air_policies.txt`、`_general_policies.txt`、`_land_policies.txt`，将全部 `51` 处旧 BBA/NSB `*_airframe*` / `*_tank_chassis*`（及不存在的 `flame` 类型、`fighter_equipment_0`）替换为已核实的 DH 固定线装备原型，并将 `production_efficiency_cap_factor` 移入 `production_bonus`。
- **科技中文补全 `replace/` 本地化（2 项，登记于 `ALLOWED_REPLACE_LOC_PATHS`）**：`localisation/{english,simp_chinese}/replace/zzz_DHGE_tech_cn_fill_l_*.yml`，补全全部 `172` 项未汉化科技名（`loc_cn_has_cjk: 483/655 -> 655/655`，`loc_cn_same_as_en: 0`）。
- **Patch 28 (`_patch_v250_money_tooltip_navy_air`)**：在 `localisation/{english,simp_chinese}/_Money_l_*.yml` 的 `MONEY_TOOLTIP` 中补齐分项海空军维护开支 `expenses_from_our_navy_air_spending`（与 Patch 22 `total_expenses_temp` 一致），严格保留 UTF-8 **WITH BOM** 与原始 CRLF/LF 行尾。
- **Patch 29 (`_patch_v250_clamp_current_loans_sum`)**：在 `common/scripted_effects/_money_scripted_effects.txt` 的 `take_loan_effect` 内将 `current_loans_sum` 夹紧至 `[0, 1500000]` 并附带符号回绕保护，避免 1945–1965 长局 32 位定点数溢出（与 L35–56 `money` `[-2000000, 2000000]` 夹紧一致）。
- **Patch 30 (`_patch_v250_base_country_characters`)**：向 16 个未覆写的 DH 原生国家历史文件（`POL/TUR/CAN/AST/SWE/HOL/BEL/SWI/CZE/HUN/ROM/FIN/YUG/BRA/ARG/RAJ`）幂等注入 `37` 条 `recruit_character`（`19` 名科学家 + `18` 名顾问将领；其余 10 个核心大国 `72` 条通过 `tools/history_patches.json` + `tools/build_history_override.py` 注入 `mod/history/countries/`，合计 `109` 名），满足 HOI4 `1.20` 仅允许历史文件招募角色的引擎约束，输出 UTF-8 NO-BOM。
- **Patch 31 (`_patch_v250_case_recall_and_navy_policy`)**：修复两处 `recruit_character` 大小写不一致（`ITA - Italy.txt` `ITA_Alcide_de_Gasperi -> ITA_Alcide_De_Gasperi`［保留 `idea_token` 小写］、`SAF - South Africa.txt` `SAF_Johannes_van_Rensburg -> SAF_Johannes_Van_Rensburg`）；在 `common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt` 以 `allowed = { always = no }` 屏蔽与 `DHGE_diplo_recall_volunteers` 重复的旧版撤回志愿军外交动作；将 `common/military_industrial_organization/policies/_navy_policies.txt:39` 的非 DH 原型 `ship_hull_carrier` 替换为 `CV_equipment` / `CVL_equipment` / `CVE_equipment`。

## 已登记的 v2.5.1 受控 DH 覆写与 `dh_base_patch_specs.py` 幂等底层补丁

- **作战室 `meta_trigger` 静态展开覆写（2 项，登记于 `ALLOWED_COLLISION_PATHS`）**：`common/scripted_triggers/_war_room_scripted_triggers.txt`（`35 -> 0` `meta_trigger`，`operation_id` `1..8` 与 `108` 个 `decision_id` token 两级 `OR` 分桶展开，最长连续 `else_if` 链 `11`）与 `common/scripted_triggers/_war_room_operations_spy_operations_scripted_triggers.txt`（`4 -> 0` `meta_trigger`），消除 `1940-04-19` AI 决议多线程求值竞争崩溃（UTF-8 NO-BOM）。
- **实验设施名册覆写（1 项，登记于 `ALLOWED_COLLISION_PATHS`）**：`interface/special_projects/facility_roster.gui`，恢复原版 HOI4 `1.20.1.0` 实验设施名册（移除 DH 占位图与 `3× hide = yes`，保留 `faction_icon` 与滚动条；与既有 `interface/countrytechnologyview.gui` / `interface/countrytechtreeview.gui` 配套）。
- **Patch 22 调优（`_patch_v230_naval_air_money_upkeep`）**：针对 `v2.5.0` 遥测中 `ITA`/`JAP` 战时资金跌破 `300` 的情况，将 AI 免维护费资金底线由 `300 -> 600`、AI 战时倍率由 `0.12 -> 0.08`，玩家维护费完全不变；同时支持全新 DH 本体注入与 `--preserve-base` 原地幂等升级。
- **Patch 32 (`_patch_v251_special_projects_gui_unlock`)**：幂等移除两处 DH 原生实验设施配套控件的 `hide = yes`：`interface/countryconstructionsview.gui:402`（`possible_facility_constructions`）与 `interface/topbar.gui:940,953`（`prototype_rewards_aquired_bg`、`prototype_rewards_aquired`），输出 UTF-8 NO-BOM 并校验括号配平。
- **新增静态校验门禁（`tools/check_mod.py`）**：`[ideology-token-guard]`（拦截组级语境中的原版 `communism`/`fascism`/`neutrality`，放行合法子意识形态 `ideology = fascism` 与外交理念 `neutrality`）与 `[mastery-subdoctrine-guard]`（校验 `sub_doctrine = <key>` 属于 `dh_dir`/`mod_dir` 实际顶层子学说，拦截误填 `rewards` 键）。

## 已登记的 v2.6.0 增量模块与零覆写架构说明

- **受控 DH 覆写与二进制增量**：**`0` 项新增 DH 本体覆写**（无需扩展 `ALLOWED_COLLISION_PATHS`），**`0 B` 新增二进制贴图/照片**；全部新增文件均为增量 `DHGE_*` 文本文件与既有贴图 `.gfx` 别名。
- **西欧/北欧/中立国与英联邦国策大修（`+747` 净国策，`17` 份文件纳入 `V21_OVERHAUL_TREES` `32 -> 49` / `V22_ZERO_SHORT_TREES` `31 -> 48`）**：
  - 西欧/北欧/中立（`+360f`）：`DHGE_swe_focus.txt`、`DHGE_hol_focus.txt`、`DHGE_bel_focus.txt`、`DHGE_por_focus.txt`、`DHGE_nor_focus.txt`、`DHGE_den_focus.txt`（最短路线 `679d -> 2,051–2,114d`）、`DHGE_swi_focus.txt`、`DHGE_ire_focus.txt`、`DHGE_west_nordic_focus.txt`（新增 `LUX`/`ICE` 独有 `allow_branch` 翼）、`DHGE_shared_nordic.txt`（`24f` 共享北欧模块），配套 `DHGE_v260_wnord_{bop,dynmod,ideas,events}.txt`。
  - 英联邦与英法深化（`+387f`）：`DHGE_can_focus.txt`、`DHGE_ast_focus.txt`、`DHGE_raj_focus.txt`（兼容 1937.4 `BRM` 分治）、`DHGE_saf_focus.txt`、新建 `DHGE_nzl_focus.txt`（`74f`, `add = 30`）、`DHGE_dominions_focus.txt`（`NFL`/`RHD`/`BWI` 独有翼，`RHD`/`BWI` `add = 8` 合计 `26 > 25`）、新建 `DHGE_shared_commonwealth.txt`（`28f`），以及 `DHGE_eng_focus.txt`（`+34f`）与 `DHGE_fra_focus.txt`（`+34f`，`tag = FRA -> original_tag = FRA` 以覆及动态 `FFL`/`VIC` 及各自 9 国策战时翼），配套 `DHGE_v260_cw_{bop,dynmod,ideas,events}.txt`。
- **HOI4 `1.20` 原生 `focus_inlay_windows` 零轮询试点**：`common/focus_inlay_windows/DHGE_eng_fra_inlay.txt`（`DHGE_eng_cabinet_inlay_window`、`DHGE_fra_cabinet_inlay_window`，`internal = yes`，原生 `scripted_images` + 180d `scripted_buttons`）+ `interface/DHGE_eng_fra_inlay.gui`，分别挂载于 `DHGE_eng_focus.txt`（`x=160 y=1800`）与 `DHGE_fra_focus.txt`（`x=160 y=1680`）；在独立版 `replace_path="common/focus_inlay_windows"` 下仅加载本模组增量文件。
- **情报、行动、第二批 MIO 与大国企业合同**：`common/intelligence_agencies/DHGE_v260_agencies.txt`（`+72` 机构，`30 -> 102`，接入 `TUR`/`GRE`/`BUL` 既有图标）、`common/operations/DHGE_v260_operations.txt`（`+16` LaR 行动，`23 -> 39`）、`common/military_industrial_organization/organizations/DHGE_v260_mios_wave2.txt`（`+33` 固定线 MIO，`60 -> 93`）、`DHGE_v260_{contracts_categories,major_contracts_decisions,contracts_ideas}.txt`（`GER`/`SOV`/`ENG`/`JAP` 零帧 90d 企业合同，AAT 门控 `add_mio_funds`）。
- **空壳 TAG 人物补全、顺从度整合、军事 Wave 2B 与战间期风味事件**：`common/characters/DHGE_v260_shell_fill.txt`（`+242` 名人物写入 `66/66` `dhge_v230`+`dhge_v220` 历史文件，每国 `>= 3` `recruit_character`）、`DHGE_v260_compliance_{categories,decisions,dynmod}.txt`（50% 半整合 / 80% 造核联动 `DHGE_update_overextension_effect`）+ `DHGE_v260_puppet_garrison_on_actions.txt`（月度傀儡驻军人力兜底）、`DHGE_v260_projects.txt`（`+6` 特别项目，`9 -> 15`）、`DHGE_v260_raids.txt`（`+4` 经典突袭，`10 -> 14`，配套 `interface/DHGE_v250_mil.gfx` 4 条 `GFX_raid_type_icon_dhge_raid_*` 原版贴图别名）、`HTD_GUI`（`44 -> 52` 预设）、`DHGE_v260_interwar_flavor_events.txt`（`+65` 事件，`0` MTTH，`0` `on_daily`）。
- **动态地名内名引擎、世界年鉴 UI、政府首脑徽章、战终横幅与子意识形态图标**：`DHGE_v260_endonyms_{rule,on_actions,effects}.txt`（仅 `on_state_control_changed`，160 州 217 胜利点，排除 24 处本体 `set_province_name` 及 `3151`/`3529`；修正德语组 `PRU -> PRS`）、`DHGE_almanac_gui.txt` + `DHGE_hog_and_warend_gui.txt`（均登记于 `SGUI_V220_STRICT_FILES`，复读 DH 既有 `incumbent_deputy_var` / `leader_title_two` / `leader_name_two`）、`DHGE_v260_recon_decisions.txt`（挂入既有 `economy_decisions`）、`interface/DHGE_subideologies.gfx`（补齐 `49` 条缺失 `GFX_ideology_*` 别名达成 `88/88` 全覆盖），并同步 Auto Hub 建筑 `14/15` 与战后装备世代。
- **新增静态校验门禁（`tools/check_mod.py`）**：`STATE_DYNMOD_STRICT_FILES` 纳入 `DHGE_v260_{compliance,cw,wnord}_dynmod.txt`（`11/11` 含 `remove_trigger`）；新增 `[meta-trigger-guard]` 禁止 `common/scripted_triggers/DHGE_*.txt`、`common/decisions/**/DHGE_*.txt` 及两份 `_War_Room*_scripted_triggers.txt` 中出现任何 `meta_trigger`。

## 已登记的 v2.7.0 增量模块、Patch 33 与零覆写架构说明

- **受控 DH 覆写与二进制增量**：**`0` 项新增 DH 本体覆写**（无需扩展 `ALLOWED_COLLISION_PATHS`），**`0 B` 新增二进制贴图/照片**；全部新增文件均为增量 `DHGE_*` 文本文件与既有贴图 `.gfx` 别名（`interface/DHGE_v270_mil.gfx` 4 条、`interface/DHGE_v270_ui.gfx` 25 条）。
- **Patch 33（`tools/dh_base_patch_specs.py` `DISABLED_DUPLICATE_BASE_FORMABLES` `4 -> 5`）**：将 `Formable_PRB`（秘鲁-玻利维亚，原用 3 字符化妆 TAG `PRB`，与 `DHGE_dec_form_31` / `DHGE_FORM_PERU_BOLIVIA` 精确重复）纳入 `DISABLED_DUPLICATE_BASE_FORMABLES`，由 `_patch_base_tag_typos_and_formable_dups` 幂等改写 `common/decisions/_Formable_Nations_decisions.txt` 中对应 `allowed = { always = no }` 并由 `_verify_base_tag_typos_and_formable_dups` 校验（`build_standalone_release.py --preserve-base` 自动调用）。
- **美洲与中东/非洲/殖民地 v2 国策大修（`+1,048` 净国策，`8,271 -> 9,319` 非德总国策；`18` 份新登记纳入 `V21_OVERHAUL_TREES` `49 -> 67` / `V22_ZERO_SHORT_TREES` `48 -> 66`）**：
  - 美洲（`+476f`，10 份）：`DHGE_bra_focus.txt`、`DHGE_arg_focus.txt`、`DHGE_mex_focus.txt`、`DHGE_chl_focus.txt`、新建 4 棵 `add = 30` 独立树 `DHGE_col_focus.txt`（`DHGE_COL_v270_*` 前缀隔离）、`DHGE_pru_focus.txt`（秘鲁 `PRU`）、`DHGE_ven_focus.txt`、`DHGE_cub_focus.txt`、`DHGE_latam_focus.txt`（新增 `BOL`/`PAR`/`URG`/`ECU` `allow_branch` 套件）、新建 `DHGE_shared_pan_american.txt`（`28f` 共享泛美模块，根 `DHGE_PANAM_good_neighbor_charter`），配套 `DHGE_v270_amer_{categories,bop,dynmod,ideas,events}.txt`（`DHGE_bop_BRA`/`DHGE_bop_ARG`，16 项 `remove_trigger` 动态修正，71 国策精神，38 事件）。
  - 中东/非洲/殖民地 v2（`+572f`，9 份，`DHGE_shared_colonial_modules.txt` 已预登记）：`DHGE_per_focus.txt`、`DHGE_egy_focus.txt`、`DHGE_eth_focus.txt`（3 条互斥单线 `3,647–3,717d` 均高于本体 `2,870d`）、新建 3 棵 `add = 30` 独立树 `DHGE_irq_focus.txt`、`DHGE_sau_focus.txt`、`DHGE_afg_focus.txt`、`DHGE_mena_africa_focus.txt`、`DHGE_shared_colonial_modules.txt`（`50 -> 222f`，含 6 条互斥宗主国轨道与 `SYR`/`ALG`/`MOR`/`NGA`/`PAL`/`LIB` 独有 `allow_branch` 套件，保持 `add = 25` 以保留 `RHD`/`BWI` `add = 26`）、新建 `DHGE_shared_mena_oil.txt`（`28f` 共享石油模块，根 `DHGE_MOIL_petroleum_charter`），配套 `DHGE_v270_mena_{bop,dynmod,ideas,events}.txt`（`DHGE_bop_PER`，7 项 `remove_trigger` 动态修正，80 国策精神，48 事件）。
- **可组建国家、双边外交、军贸、国际会议、勋章与第三批 MIO**：`DHGE_v270_formables_decisions.txt`（`+20` 实核可组建国家，`30 -> 50`，复用 `DHGE_formables_cat`）、`DHGE_v270_diplo_actions.txt`（`+8` 双边外交动作，`8 -> 16`）、`DHGE_v270_arms_market_decisions.txt`（`12` 项 AAT 军贸/租借决议含 DH 库存兜底）、`DHGE_v270_conferences_decisions.txt` + `DHGE_v270_conference_events.txt` + `DHGE_v270_conf_on_actions.txt`（`12` 场多边峰会 `39` 触发事件 + `25d` 互斥单例调度器）、`DHGE_v270_diplo_ideas.txt`（`33` 定时理念）、`DHGE_v270_unit_medals.txt`（`+24` 部队勋章，`104 -> 128`）、`DHGE_v270_mios_wave3.txt`（`+12` 第三批固定线 MIO，`93 -> 105`，`72` 特质，`sub_visibility` 严格限 `submarine`）。
- **P0-4 第二幕单例时钟、25 战略地标、海军模块、子学说、内河工兵与冷战阵营**：
  - 重构 `DHGE_act2*_on_actions.txt`（`5` 份文件 `0` 处活跃 `on_monthly_GER` / `on_weekly_GER`），改由全局 `on_monthly` 25 天互斥锁 `DHGE_act2_monthly_pulse_lock` 经 `USA -> SOV -> GER -> ENG -> JAP -> random_country` 确定性选主调度；俄国一次性加载器改用 `on_weekly` 5 天互斥锁 `DHGE_act2_rus_init_weekly_lock`。
  - `DHGE_v270_landmarks_{dynmod,categories,decisions,on_actions}.txt`：`25` 座核实州地标 × 3 态（`75` 项带 `remove_trigger` 动态修正，`on_state_control_changed` 零轮询降级 + `3` 项 O(25) 地图决议）。
  - `DHGE_v270_ship_modules.txt`（`+10` 增量冷战舰船模块，`88 -> 98`，未覆写 `00_ship_modules.txt`）、`DHGE_v270_{sea,sf}_subdoctrines.txt`（`+6` 海军/特种无 AAT 锁子学说，`107 -> 113`）、`DHGE_v270_riverine_support.txt`（`dhge_riverine_support`，经 `dhge_subdoc_riverine_assault_flotilla` 的 `unlock_subunit` 解锁，零新产线）、`DHGE_factions.txt`（`+4` 冷战阵营模板 `11 -> 15`）+ `DHGE_v270_faction_goals.txt`（`12` 项 HOI4 `1.20` `ratio_progress` 目标，`0` `calc_true_if`）。
- **UI、地图模式 Wave 2A、主预设、割地返还核心、战区作战室与利益集团**：`DHGE_map_modes.txt`（`4 -> 6` 零轮询地图模式，全 `update_daily = no`，零 `map_mode =`）、`DHGE_master_preset.txt` + `DHGE_v270_preset_on_actions.txt`（`7` 档 `DHGE_MASTER_PRESET`）、`DHGE_state_transfer_gui.txt` / `.gui`（新增二段确认返还盟友核心按钮）、`DHGE_theater_warroom_gui.txt` / `.gui` + `DHGE_v270_warroom_{effects,loc}.txt`（顶栏 `x=-571 y=9`、`640x460` 模态窗口，登记于 `SGUI_V220_STRICT_FILES`）、`DHGE_v270_interest_groups_decisions.txt` + `DHGE_v270_ig_{categories,ideas}.txt`（`16` 项四动词 IG 决议与 `21` 理念）。
- **新增静态校验门禁（`tools/check_mod.py`）**：`STATE_DYNMOD_STRICT_FILES` 纳入 `DHGE_v270_{amer,mena,landmarks}_dynmod.txt`（`98/98` 含 `remove_trigger`）；`SGUI_V220_STRICT_FILES` 纳入 `DHGE_theater_warroom_gui.txt`；`SGUI_V220_STRICT_PREFIXES` 纳入 `DHGE_v270_`；新增 `[act2-no-ger-singleton]` AST 门禁禁止 `common/on_actions/DHGE_act2*_on_actions.txt` 中出现任何活跃 `on_monthly_GER` 或 `on_weekly_GER`。

## 已登记的 v2.8.0 增量模块与 Patch 25 / 28 / 34 补丁说明

- **受控尾缀加载与二进制增量**：在 `ALLOWED_COLLISION_PATHS` 新增 `common/units/equipment/zzz_dhge_v280_late_coldwar_eq.txt`（对应文件 `mod/common/units/equipment/zzz_DHGE_v280_late_coldwar_eq.txt`，与 `zzz_dhge_v240_postwar_tiers_eq.txt` 同模式，确保尾缀加载 `0` 前向引用），**`0 B` 新增二进制贴图/照片**（全部 `.gfx` 别名复用既有贴图）。
- **Patch 25 扩展（`tools/dh_base_patch_specs.py` `V280_SCRIPT_ENUM_EQUIPMENT_TOKENS`，`25 -> 54`）**：保留既有 `V241_SCRIPT_ENUM_EQUIPMENT_TOKENS`（`25`），向 `common/script_enums.txt` 的 `script_enum_equipment_bonus_type` 幂等追加 **`29`** 个 v2.8.0 装备原型/世代标识（`dhge_attack_heli_equipment` + 28 个 1958–1964 装备世代，`0` 重复），支持全新与 `--preserve-base` 原地升级。
- **Patch 28 扩展（`tools/dh_base_patch_specs.py` `V280_MONEY_TT_NUCLEAR_SPECS`）**：在 `localisation/{english,simp_chinese}/_Money_l_*.yml` 的 `MONEY_TOOLTIP` 中于海空军维护开支后幂等追加 `expenses_from_our_nuclear_upkeep` 行（`Nuclear Arsenal Upkeep` / `核武库维护开支`，保留 UTF-8 **WITH BOM** 与原始 CRLF/LF 行尾），兼容全新 DH 本体与已打 v2.5.0 Patch 28 的 `release_standalone/ShatteredDawn`。
- **Patch 34（`tools/dh_base_patch_specs.py` `V280_BASE_COUNTRY_CHARACTERS`）**：参照 Patch 30 架构，向 `17` 份未覆写的 DH 原生 `history/countries/*.txt`（`EHB/MEN/PHI/SIA/DEI/VIN/MON/TIB/PRU/VEN/COL/CHL/EGY/SAU/POR/DEN/IRE`）幂等注入 **`95`** 条 `recruit_character`（与 `8` 份 `mod/history/countries/*.txt` 内 `32` 条合为 **`127/127`** 名 `DHGE_v280_*` 角色），输出 UTF-8 NO-BOM 并校验括号配平。
- **科技树与自动科研（`681 -> 780`，`+99`）**：全部 12 个既有科技分页扩展至 `1958/1961/1964`（`countrytechtreeview.gui` `+420px` + 42 个年份标签，不新增第 13 页）；接线全部 `10/10` 项 `v2.7.0` 冷战舰船模块（`enable_equipment_modules`）；新增 2 个支援连（`dhge_atgm_company`、`dhge_attack_heli_company`）；重生成 `baseline/dh_catalog.json`、`baseline/auto_research_manifest.json`、`DHGE_auto_research_gen_effects.txt` 与 `DHGE_auto_research_gen_loc.txt`（`754` 项可自动科研、`19` 个子分块全 `<= 50`、`0` DAG 环、`754/754` 中文含 CJK）。
- **中国与东南亚/东亚国策大修（`+1,162f` 净增，`9,319 -> 10,481` 非德总国策）**：中国区（`+696f`，14 份）：`MAN/NEA/NAJ/GSU` 合并为单树（`0` `keep_completed = no`，同步修补 `DHGE_naj_events.txt` 与 `DHGE_naj_on_actions.txt`），新建 7 棵 `add = 30` 独立树（`SHX/GXC/GND/YUN/SCP/XIJ/ma_clique`）+ `DHGE_shared_china_unification.txt`（`30f`），翻新 `DHGE_china_warlords_focus.txt` 与 `DHGE_china_collab_focus.txt`（`+90f`，`0` 短国策）；东南亚/东亚区（`+466f`，10 份）：大修 `SIA/PHI/DEI+INS`（统一单树 `add = 50`）/`VIN`，新建 5 棵 `add = 30` 树（`KOR/BRM/MAL/MON/TIB`），`DHGE_asia_regional_focus.txt` 新增 `TAN` `8f` 翼。
- **冷战军事、三位一体核突袭、HTD 84 预设与系统 UX**：新增 `10` 子学说（`113 -> 123`）、`12` 特别项目（`15 -> 27`）、`8` 突袭（`14 -> 22`，含 `3` 项三位一体核突袭 `DHGE_v280_nuclear_raids.txt`，`ai_will_do`/`available`/`launchable` 三重 DEFCON 1 MAD 门锁）、`HTD_GUI`（`52 -> 84` 预设 + 三态时代筛选）、`14` 军官团精神（`77 -> 91`）+ `6` 冷战将领特质、核维护费与战后复员引擎（`on_monthly` 25d 互斥）；新增 Wave-4 MIO（`+14 -> 119`）、`+9` 自治等级（`55 -> 64`）、`195` 触发风味/选举事件（`0` MTTH）、`4` 项萧条/战创州动态修正与 1948+ 能源开发、地图模式 `7`（`DHGE_crisis_flashpoint`，`update_daily = no`）、内名 v2（`+76 -> 293` 唯一胜利点，`0` 重叠）与 360d 单例年度性能清理（`86` 微型国 + 1946+ AI 陈旧库存回收）。
- **新增静态校验门禁（`tools/check_mod.py`）**：`V21_OVERHAUL_TREES` 纳入 23 份新大修国策文件（`13` 中国 + `10` 东南亚/东亚，`DHGE_china_collab_focus.txt` 同步纳入 `V22_ZERO_SHORT_TREES`）；`STATE_DYNMOD_STRICT_FILES` 纳入 `DHGE_v280_{china,sea,scars}_dynmod.txt`；`SGUI_V220_STRICT_PREFIXES` 纳入 `DHGE_v280_`；新增 `[v280-single-tree-guard]` 与 `[nuclear-raid-defcon-guard]`。

## 已登记的 v2.9.0 增量模块与零覆写架构说明

- **受控 DH 覆写与二进制增量**：**`0` 项新增 DH 本体覆写**（`GER_focus.txt` SHA-256 `8992827f8b48219207c1b9c5048ee4e100aa2fbe6be055d87741618d8b14a8f1` 保持冻结；`_Diplomatic_action_scripted_gui.txt` 与 `DHGE_se_18_med_storm.png` 零改动），**`0 B` 新增二进制贴图/音频/照片**；全部新增资源均为增量 `DHGE_*` 文本文件与既有贴图 `.gfx` / `EVENTSOUND_*` 别名。
- **十二大核心国零轮询原生内嵌窗（`DHGE_majors_inlay`）**：新建 `common/focus_inlay_windows/DHGE_majors_inlay.txt`（`10` 个 `internal = yes` 窗口：`USA/JAP/POL/SPA/ITA/CHI/PRC/SOV/TUR/GER`）与 `interface/DHGE_majors_inlay.gui`（`0` `click_to_front`、`0` `ESCAPE`、`0` `log =`），与既有 `DHGE_eng_fra_inlay.{txt,gui}`（`ENG/FRA` `2` 个）合为 **`12/12`** 核心大国全覆盖（`GER` 挂载于 `DHGE_{wei,mil,sa,red}_focus.txt`，冻结的 `GER_focus.txt` 未动）。
- **核心大国/德四线/第二幕轴心/俄区与 Track C 国策扩充（`+1,027f` 净增，`10,481 -> 11,508` 非德总国策）**：
  - 强国与共享模块（`+448f`）：`USA/JAP/POL/SPA/ITA/CHI/PRC` 深化（`+258f`），`DHGE_hist_focus.txt`（`56 -> 100f`，`0 <=14d`，含 `49` 处 `DHGE_bop_GER` 联动节点），德四线 `wei/mil/sa/red`（`+88f`）+ `DHGE_v290_ger_alt_events.txt`（`180` 触发叙事事件，`0` MTTH），`DHGE_obg_focus.txt`（`48 -> 64f`，`0 <=14d`），`DHGE_universal_sovereign_focus.txt`（`69/70` 富效果），新建共享模块 `DHGE_shared_minor_mil_ind.txt`（`24f`）与 `DHGE_shared_formable_epilogue.txt`（`18f`），配套 `DHGE_v290_maj_{dynmod,ideas,events}.txt`（`26` 动态修正、`106` 精神、`64` 事件）。
  - 轴心第二幕核心翻倍（`+216f` 净增，`+217f` 实增 / `-1f` 退休桥接）：`DHGE_fin_focus.txt`（`152 -> 260f`，退休 `1f` 桥接树 `DHGE_GER_final_struggle`，`DHGE_fin_effects.txt:62` 与 `DHGE_act2_on_actions.txt` 旧桥接检查已清理并直切 `DHGE_GER_act2a_hegemony`）、`DHGE_act2_{jap_sphere,wjw,gnd,med,tofa}_focus.txt`（`7` 个动态 Phase 2 翼 + `mark_focus_tree_layout_dirty = yes`），配套 `DHGE_bop_GER_act2`、`DHGE_v290_axis_ger_{categories,decisions,dynmod,ideas,events}.txt`（`8` 动态修正、`45` 精神、`42` 事件）与 `DHGE_v290_gcw_accel_on_actions.txt`（GCW `<= 24` 月自动加速单例调度器）。
  - 非洲/南非/俄区/中亚 + Track C 多极模块（`+363f`）：`DHGE_act2_{africa_rks,rus_west,rus_wsib,rus_csib,rus_fareast,rus_superregional,central_asia}_focus.txt`（`397 -> 572f`，俄四区合计 `300f`、`14` 军阀翼完好，超区域 `96f` 含 2WRW 链）+ 新建 `DHGE_act2_trackc_alt_focus.txt`（`7` 棵多极树 `188f`，严格门控 `DHGE_act2_active` + `DHGE_trackc_*`），配套 `DHGE_v290_axis_rus_{dynmod,ideas,events}.txt`（`20` 动态修正、`48` 精神、`45` 事件）。
- **五大 O(1) 冷战引擎与 `DHGE_proxy_theater_gui`**：
  - `DHGE_v290_cw_engines_{on_actions,effects,loc}.txt`（`on_startup`、`25d` 全局互斥单例 `on_monthly`、`on_peace` & `on_peaceconference_ended` 自动 `recall_volunteers_from` 清扫；`0` `on_daily` / `0` `on_monthly_GER` / `0` `on_weekly_GER`），维护动态 `global.SD_superpowers`（Top 3–5 超级大国数组，核三位一体分 `DHGE_triad_score`）、`17` 处核实州 ID 代理人热点阵列、9 阶太空竞赛（1950–1969）、军控条约（热线 / PTBT / SALT I）与 DEFCON 双向同步（`global.DHGE_defcon_level` <-> `global.DHGE_act2_alert_level` + `DHGE_defcon_1_mad_authorized` + 平时复员联动）。
  - 旧版 `DHGE_act2_launch_mad_salvo_effect`（`DHGE_act2_setup_effects.txt`）保留 `SANDBOX_TACTICAL` 入口，其 `DETERRENCE_MAD` 分支已转发至 `DHGE_v290_set_defcon_level_effect` + `DHGE_v290_launch_dynamic_mad_effect`（全动态 `capital_scope` 目标解析，消除硬编码州 `1057/282/784/358`）。
  - `DHGE_act2_coldwar_gui.{txt,gui}`（升级 3 页签懒加载 HUD，移除旧 `shortcut = "ESCAPE"`）与新建 `DHGE_proxy_theater_gui.txt` / `DHGE_proxy_theater.gui`（`dirty = DHGE_proxy_dirty`，`ai_enabled = { always = no }`，`0` `ESCAPE` / `0` `click_to_front`）；`DHGE_factions.txt` 追加 4 个区域冷战阵营模板（`seato`/`cento`/`arab_league`/`oas`，`15 -> 19`）；新建 `DHGE_v290_decol_rule.txt`（`DHGE_rule_decol_mode`、`DHGE_rule_ww3_mode`）。
- **超级事件 `#41–#60` 与地图模式 `8`（`DHGE_coldwar_bloc_nuclear`）**：
  - `DHGE_map_modes.txt` 追加第 8 个零轮询地图模式 `DHGE_coldwar_bloc_nuclear`（`update_daily = no`，复用既有 `dh_map_mode_world_war_map_mode.dds` `18x18`/`20x18`）。
  - `DHGE_v290_superevents_{on_actions,effects}.txt` + `interface/DHGE_v290_superevents.gfx` 新增超级事件 `#41–#60`（`40 -> 60`，`DHGE_se_41_fired..DHGE_se_60_fired`，`20/20` 复用既有独立 `580x320` PNG 别名 + `20/20` 既有 `EVENTSOUND_*` 音轨，`0 B` 二进制增量）；同步扩展 `DHGE_redux_ui_loc.txt`、`DHGE_redux_ui_effects.txt`、`DHGE_v260_almanac_{effects,loc}.txt` 与 `DHGE_redux_gui.txt`（画廊回绕 `40 -> 60`）。
- **新增静态校验门禁（`tools/check_mod.py`）**：`V21_OVERHAUL_TREES` / `V22_ZERO_SHORT_TREES` 纳入 `19` 份 v2.9.0 大修/新增国策文件（`90 -> 109`）；`STATE_DYNMOD_STRICT_FILES` 纳入 `DHGE_v290_{maj,axis_ger,axis_rus}_dynmod.txt`（`16 -> 19`）；`SGUI_V220_STRICT_FILES` 纳入 `DHGE_act2_coldwar_gui.txt` 与 `DHGE_proxy_theater_gui.txt`（`17 -> 19`）；`SGUI_V220_STRICT_PREFIXES` 纳入 `DHGE_v290_`；`ger_alt_tree_ids` 移除已退休的 `DHGE_GER_final_struggle`；`[act2-no-ger-singleton]` 扩展覆盖 `common/on_actions/DHGE_v290_*.txt`。

## v3.0.0 GOLD 历史雅尔塔冷战、432 国静态标签、成就系统与超事件 `#61–#80` 增量挂钩

- **24 个新休眠静态 TAG（`408 -> 432`，`states_1933 = 0`，`+0` 开局 AI 国）与 `AND -> ADU` 关键字黑名单**：
  - `common/country_tags/DHGE_v300_coldwar_tags.txt`、`common/countries/DHGE_<TAG>.txt`（24 份）、`common/countries/colors.txt`（追加 24 条，`449 -> 473`）、`history/countries/<TAG> - <Name>.txt`（24 份）、`common/units/names_divisions/DHGE_v300_cw_div_names.txt`（72 列表，`0` `history/units/` 分叉）、`common/units/names_ships/DHGE_v300_cw_ship_names.txt`（60 列表，20 个沿海 TAG）与 `common/decisions/DHGE_v300_annex_partition_decisions.txt`（27 项分治/释放决议，含 `SAR`/`TRS`/德意志三占区合并）。
  - Clausewitz 保留布尔关键字 `AND` 已从 `tools/tag_registry.json` 的 `static_tags` 移除并加入 `reserved_collision_blacklist`，安达卢西亚改用静态 TAG `ADU`（`WSH` 继续弃用，西撒哈拉沿用既有活跃 TAG `SAH`）；`planned_v300_static: 19 -> 0`，`planned_post_v200_total = 0`，唯一 3 字符代码 `518`，碰撞 `0`。
  - 旗帜资产：`mod/gfx/flags/{,medium/,small/}<TAG>.tga` 共 **`72`** 份纯 Python 程序化几何矢量无压缩 32 位左下角原点 RGBA TGA（`type=2, bpp=32, desc=0x08`，合计 **`519,696 B`** / `0.4956 MiB`，`0` 外部照片）。
- **112 位冷战人物与独立包补丁 Patch 35（`V300_BASE_COUNTRY_CHARACTERS`）**：
  - `common/characters/DHGE_v300_coldwar_leaders.txt` 定义 `112` 位唯一人物（`0 B` 肖像增量）：`80` 位已直接招募于 `24` 份新建 `mod/history/countries/*.txt`；`32` 位既有 TAG 战后政治家（严格作为 `date > 1945.1.1` / `DHGE_act2_active` 门控 `advisor`，不覆盖 1933 开局元首）分两条路径招募——`19` 位直接追加至 `9` 份既有 `mod/history/countries/*.txt`（`USA/SOV/ENG/FRA/JAP/KOR/ITA/PRC/CHI`），其余 **`13` 位**由 `tools/dh_base_patch_specs.py` 新增 **Patch 35（`_patch_v300_base_country_characters` / `_verify_v300_base_country_characters`）** 幂等注入 `9` 份未覆盖的底座 `history/countries/*.txt`（`RAJ/PAK/ISR/EGY/CUB/COG/POL/YUG/INS`；紧随 Patch 30 与 Patch 34 运行并顺带剥离 5 份上游残余 UTF-8 BOM）。
- **Track A 历史雅尔塔冷战国策、小国尾声与去殖民化引擎（`+1,293f` -> `12,801` 非 GER 国策，`0` `keep_completed = no`）**：
  - `6` 大支柱（`+456f`：`USA 90 / SOV 90 / ENG 68 / FRA 68 / PRC 72 / CHI 68`）+ `11` 战后前线（`+552f`：`WGR 56 / EGR 52 / JAP 60 / ITA 52 / POL 52 / KOR 48 / DPR 48 / RAJ 52 / PAK 44 / ISR 44 / EGY 44`，其中 `WGR/EGR/DPR` 无全局旗门控 `add = 250` 释放即自动绑定）+ `DHGE_shared_decol_nam.txt`（`26f`）+ `DHGE_v300_coldwar_minors_epilogues.txt`（`219f`：`15` 个 Tier-2A 尾声 `150f` + `20` 个新 TAG `69f`）+ `DHGE_csa_focus.txt`（`40f`）。
  - Day-2 直通游戏规则 `DIRECT_YALTA_1946` / `DIRECT_MULTIPOLAR_ALT`（`common/game_rules/DHGE_act2_game_rules.txt`，不增设第二剧本），`DHGE_act2_jumpstart_research_offset` 抵消 1933 日历超前惩罚；`common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt` 挂载 **`DHGE_v300_reload_yalta_track_a_trees_effect`**（`14` 个既有 Track A TAG 的 `country_exists` 守护 `load_focus_tree = { keep_completed = yes }` + `mark_focus_tree_layout_dirty = yes`）与 `DHGE_v300_reload_tier2a_epilogue_trees_effect`（`15` 个 Tier-2A TAG），在 1946 直通、1949 直通与有机雅尔塔切换三处入口同步生效。
  - `8` 个 O(1) 经济圈、`5` 波去殖民化/联邦引擎（`AOF/AEF/BWA/BEA/NRF/BHC/BWI` 联邦模式节省约 `32` 个 AI TAG）、`110` 个纯 `is_triggered_only = yes` 高冷战里程碑事件（`events/DHGE_act2_yalta_events.txt`，`0` MTTH）、`42` 支柱事件（`DHGE_v300_yalta_p_events.txt`）与 `44` 前线事件（`DHGE_v300_yalta_f_events.txt`）。
- **60 项懒加载成就系统、20 项原生镜像与超级事件 `#61–#80`**：
  - `DHGE_achievements_gui.txt` + `interface/DHGE_achievements.gui`（顶栏 `x=-482 y=9` `76x29`，`dirty = DHGE_ach_dirty`，`ai_enabled = { always = no }`，`0` `ESCAPE` / `0` `click_to_front`），配合 `common/achievements/DHGE_v300_achievements.txt`（`unique_id = DHGE_shattered_dawn_v300`，`20` 项原生 1.20 成就镜像，与底座 `DHachievements_28244` 增量共存，无 `replace_path` 冲突）。
  - `DHGE_v300_superevents_{on_actions,effects}.txt` + `interface/DHGE_v300_superevents.gfx` 扩展至 `80/80` 超级事件（`20/20` 复用 `580x320` PNG + `20/20` `EVENTSOUND_*`，`0 B` 增量），`DHGE_redux_ui.gui` 增加 6 页签分类过滤条（`ALL/ACT1/HIST/ALT/CW/WW3`）并移除 2 处遗留 `shortcut = "ESCAPE"`；画廊回绕与年鉴时间线同步扩展至 `80`。
- **只读底座 DH 技术债审计（刻意不复制底座源码至 `mod/` 以零回归风险）**：
  - **MTTH 事件审计（`release_standalone/ShatteredDawn/events/*.txt`）**：共检出 **`72`** 处活跃 `mean_time_to_happen` 块分布于 **`14`** 份上游 DH 事件文件（`42` 项 `fire_only_once = yes`，`30` 项可重复；高频热点为 `_Political_events.txt` 14 项、`_System_events.txt` 9 项 2d AI 动员法、`_AI_Balancing.txt` 15 项、`JAP_SOV_Border_Conflict.txt` 9 项 2d）；`DHGE_*` 事件为 **`0` MTTH**。
  - **SGUI `ai_enabled` 审计（`release_standalone/ShatteredDawn/common/scripted_guis/*.txt`）**：共 `158` 个 SGUI 块中 `DHGE_*` 全部显式 `ai_enabled = { always = no }`（`0` 缺失）；上游 DH 有 `75` 块分布于 `22` 份文件未设 `always = no`——其中 **`5` 块为活跃 AI 必需**（`ai_enabled = { always = yes }`：`dh_reserves_and_militias_window` 24h、`economy_window` 48h、`open_economy_window` 168h、`dh_war_room_event_window` 100h、`dh_focus_event_window` 168h，严禁盲关），其余 **`70` 块缺失 `ai_enabled`** 且无 AI 权重逻辑（未来如需进一步压榨帧率，仅宜在独立包构建器中按 AST 定点注入 `always = no` 或将 `24h/48h` 节流至 `168h`）。
- **新增静态校验门禁（`tools/check_mod.py`）**：`V21_OVERHAUL_TREES` / `V22_ZERO_SHORT_TREES` 纳入 `20` 份 v3.0.0 国策文件（`109 -> 129`）；`STATE_DYNMOD_STRICT_FILES` 纳入 `DHGE_v300_{yalta_p,yalta_f,decol}_dynmod.txt`（`19 -> 22`）；`SGUI_V220_STRICT_FILES` 纳入 `DHGE_achievements_gui.txt`（`19 -> 20`）；`[act2-no-ger-singleton]` 扩展覆盖 `DHGE_v300_*.txt` 并同时禁止 `on_daily`；`[loc-stale-guard]` 放行正式版本号 `v3.0.0` 同时继续拦截裸 `v3.0` 与旧 `v3.0.4`。

## v3.0.1 实测修复、独立包补丁 Patch 36–41、顶栏死区迁移与遥测日志挂钩

- **独立包底座补丁 Patch 36–41（`tools/dh_base_patch_specs.py`，100% 幂等，无 BOM，保留 CRLF）**：
  - **Patch 36（`V301_COLONIAL_GOVERNORS`）**：向 `history/countries/{SOM - Somalia,ERI - Eritrea}.txt` 招募 1933–1935 史实意属总督（`DHGE_v301_SOM_Maurizio_Rava`、`DHGE_v301_SOM_Rodolfo_Graziani`、`DHGE_v301_ERI_Riccardo_Astuto`、`DHGE_v301_ERI_Emilio_De_Bono`，配合 `on_startup` 晋升与 1935 轮换事件）。
  - **Patch 37（`V301_ETS_KHOTAN_SCOPE`）**：收窄 `events/ETS_events.txt` `ETS.1` 和田起义仅转移 `831`（和田）+ `1072`（昆仑山，移除过早转移 `830/1701/1700`），并将 `history/units/ETS_1933.txt` 中 `"Kyrgyz Militia"` 刷兵点由 `1766`（属 `830`）迁至 `8042`（属 `831`）。
  - **Patch 38（`V301_SPY_COLLAB_AI`）**：向 `common/scripted_effects/operation_strat_effects.txt` `update_operation_ai` 接入 `dhge_op_enhanced_collab`、`dhge_op_ultra_enigma`、`dhge_op_heavy_water_sabotage`、`operation_steal_tech_army/civilian` 与 `operation_targeted_sabotage_industry`（全部带 `num_of_operatives > 1` 门控）及 `DHGE_TELEMETRY_OPS` 日志；在 `common/ai_strategy/_Operation_Strategies.txt` 新增 `DHGE_v301_major_prewar_operative_missions`（受控战前 `boost_ideology=60`/`propaganda=80`）；在 `common/synchronized_dynamic_tokens/DH_tokens.txt` 注册全部 6 个行动同步动态令牌，避免 HOI4 1.20 OOS 启动告警。
  - **Patch 39（`V301_COMPLIANCE_MANPOWER`）**：下调 `common/resistance_compliance_modifiers/compliance_modifiers.txt` 非核心占领区人力（`compliance_25` `recruitable_population` `0.005 -> 0.001`，`compliance_60` `recruitable_population_factor` `0.2 -> 0.04`）。
  - **Patch 40（`V301_EGY_FLIP_GUARD`）**：加固 `events/ITA_events.txt` `ITA_Egypt.1`（开罗陷落），要求同时控制 `446`（开罗）+ `447`（三角洲/亚历山大）+ `773`（苏伊士）+ `452`（西北沙漠）且史实模式下 `date > 1942.6.1`，防止单州失守触发埃及全境倒戈轴心。
  - **Patch 41（`V301_BUL_COUP_GUARD`）**：加固 `events/BUL_events.txt` `BUL_September_Coup.1`，要求非史实模式、`date > 1944.1.1` 或苏军/共产国际控制索非亚（`48`），防止 1942-11 过早倒戈。
- **`v3.0.1` 顶栏点击死区迁移（解决 v3.0.0 实测 L2 弹窗无响应）**：
  - `DHGE_twr_topbar_entry`（`interface/DHGE_theater_warroom.gui`）：自 `x=-571, y=9`（中心 `-529.5` 落入 `[-550, 0]` 死区）迁至第二行 **`x=-1038, y=43`**（`83x29`，`GFX_sort_button_83x29`，距 `-550` 死区左缘 405 px）。
  - `DHGE_ach_topbar_entry`（`interface/DHGE_achievements.gui`）：自 `x=-482, y=9`（100% 落入死区）迁至第二行 **`x=-949, y=43`**（`83x29`，由 `corneredTileSpriteType` 改为标准 `textSpriteType` `GFX_sort_button_83x29` + `buttonText`，距 `-550` 死区左缘 316 px，在 2560×1440 与 1920×1080 下均与第一行及 `DHGE_ar_topbar_hud` 零重叠）。
- **跨文件协同与西线 AI 计划重排**：
  - `common/on_actions/DHGE_v300_yalta_on_actions.txt`：`on_startup` 内 `DHGE_v300_init_econ_sphere_vars_effect` 包裹于 `random_country = { limit = { exists = yes } ... }`，消除 `None` scope 运行时报错；`DHGE_china_collab_focus.txt` 全部 19 处 `add_compliance` 补齐 `has_resistance = yes`；`DHGE_v221_colonial_names_l_*.yml` 修正 `RIF_SPA_*`（`RIF_SPA_AUTONOMY_Protectorate` 改为 `"Spanish Morocco"` / `"西属摩洛哥保护国"`）。
  - `tools/ai_plan_patches.json`（`28 -> 30` 补丁）经 `build_ai_plan_override.py` 基于 SHA-256 精确校验上游 `GER.txt`（`bc12b83b...`）重排 `GER_Historical`：将 `DHGE_hist_condor_legion`（28d）与 `DHGE_hist_lessons_of_spain`（21d）前置至 `GER_Bewegungskrieg` 与 `GER_Secure_the_North` 之间，并在 `GER_Around_the_Maginot` 后追加 `DHGE_hist_brandenburgers`（28d）+ `DHGE_hist_nebelwerfer_corps`（28d）短缓冲，避免 AI 过早跳过 `date > 1940.4.5` 锁误入 70d `GER_Formalize_the_Berlin_Pact`。
- **新增遥测日志标签（零 `on_daily`、零 GER 单例绑定）**：
  - `DHGE_TELEMETRY_EASTFRONT`（月度东线 4 阶段/投降度/师数/关键城市控制）、`DHGE_TELEMETRY_NAVAL`（季度七强舰队结构）、`DHGE_TELEMETRY_LENDLEASE`（季度美援财政与装备累计）、`DHGE_TELEMETRY_OCC_MANPOWER`（季度七强人力/师/营/占领州）、`DHGE_TELEMETRY_TECH`（年度科技进度）、`DHGE_TELEMETRY_JAP_PIVOT`（半年度日军转向/船坞/空军/燃油）、`DHGE_TELEMETRY_CHINA_REMNANT`（季度中国战区残余势力与汪伪/华北/维新）、`DHGE_TELEMETRY_OPS`（Patch 38 间谍行动选择）、`DHGE_TELEMETRY_H1_XINJIANG`（1934-12 新疆断言）、`DHGE_TELEMETRY_EGY_TRANS`（开罗/苏伊士控制与宗主翻转）、`DHGE_FOCUS_DONE` / `DHGE_FOCUS_HEARTBEAT`（55 项关键年份国策哨兵）、`DHGE_COLLAB_CREATED`（伪政权/维持会/东南亚委员会建立）、`DHGE_EXPLOIT`（德/日占领区榨取与合作度）、`DHGE_JAP_CHINA_POLICY`（对华军阀处置）、`DHGE_SJW_VICTORY`、`DHGE_CAP_TRACE` / `DHGE_CAP_LOOP_GUARD`、`DHGE_NONBELLIG`、`DHGE_AI_TPL`、`DHGE_V301_GOV_SWAP`。
- **新增 7 项永久 AST 回归门禁（`tools/check_mod.py`）**：`[diplo-action-uppercase-loc]`、`[focus-no-invalid-include-locked]`、`[add-popularity-no-value]`、`[unit-leader-has-tech-scope]`、`[sp-no-country-modifiers]`、`[topbar-deadzone-guard]`、`[focus-year-gate-guard]`；`[act2-no-ger-singleton]` 扩展覆盖 `DHGE_v301_*.txt`；`[loc-stale-guard]` 更新为放行 `v3.0.1` 并拦截裸 `v3.0`、旧 `v3.0.0`/`v3.0.3`/`v3.0.4`。

## v3.0.2 实测全量修复、独立包补丁 Patch 42–56（+ Patch 36/38 升级）与门禁挂钩

- **既有补丁升级（支持全新底座与 `--preserve-base` 幂等迁移）**：
  - **Patch 36 扩展（`V301_COLONIAL_GOVERNORS`）**：新增 `SUD`（`John_Maffey`、`Stewart_Symes`）、`PAL`（`Arthur_Wauchope`、`Harold_MacMichael`）、`NGA`（`Donald_Cameron`、`Bernard_Bourdillon`）、`RIF`（`Luciano_Lopez_Ferrer`、`Juan_Moles`）共 8 位史实殖民总督 `recruit_character` 注入（`AOF`/`BNB` 已直接在 `mod/history/countries/` 维护）。
  - **Patch 38 升级（`V301_SPY_COLLAB_AI`）**：
    - `common/ai_strategy/_Operation_Strategies.txt`：`DHGE_v301_major_prewar_operative_missions` 移除无效枚举 `boost_ideology`/`propaganda`，替换为 `script_enums.txt` 合法枚举 `quiet_network`（`60`）与 `control_trade`（`80`），冷启动报错 `90 -> 88`。
    - `common/scripted_effects/operation_strat_effects.txt`：`DHGE_TELEMETRY_OPS` 节流至七强（`GER/SOV/ENG/USA/JAP/ITA/FRA`）+ 90 天冷却旗 `DHGE_ops_log_cd`（`game.log` 由 `40,948` 行降至约 `336` 行，降幅 `99.2%`），同时保留 `DHGE_TELEMETRY_OPS` 哨兵令牌。
- **新增独立包底座补丁 Patch 42–56（`41 -> 56`，共 +15 项，100% 幂等，`.txt`/`.asset` 无 BOM 保留 CRLF，CN `.yml` 严守 UTF-8 BOM + LF）**：
  - **Patch 42（`events/SOV_events.txt`）**：`SOV_Generals_Promotions.1..11` 全部由 `original_tag = SOV` 改为 `tag = SOV`（阻止动态标签 `D04` 抢占 `fire_only_once` 并消除 32 条字符作用域报错）；`.7` 补齐 `has_character = SOV_Konstantin_Rokossovsky` 守卫；`SOV_Nuclear_Bomb.2` 在核试前为 `1785`（塞米巴拉金斯克）标记 `nuclear_test_site`。
  - **Patch 43（`events/_Misc_Flavor_events.txt`）**：`AtrocityEvents.5.B` 触发器将 `tag = SOV` 与 `is_ally_with = SOV` 包裹入 `OR = { ... }`（消除 `4×` No valid option）。
  - **Patch 44（`history/countries/SWI - Switzerland.txt`）**：招募 `SWI.txt` 已定义的 6 位 1943–1950 瑞士联邦主席（`Celio`、`Stampfli`、`von_Steiger`、`Kobelt`、`Nobs`、`Petitpierre`）。
  - **Patch 45（`sound/DH_animation_sound{,effects}.asset`）**：移除磁盘缺失的 `MN1891_30_fire_5.wav` 定义与引用（仅存在 `fire_1..4`，消除 `18×` 报错）。
  - **Patch 46（`common/decisions/MEN_decisions.txt`）**：`MEN_Second_Assembly_Of_The_Mongols` 推迟至 `date < 1939.8.31`（避免 1939-09 前出现 `MEN_ASSEMBLY`）。
  - **Patch 47（`localisation/simp_chinese/{state_names,countries,SWK}_l_simp_chinese.yml`）**：统一砂拉越译名 `沙捞越 -> 砂拉越`（`19` 处替换：`2 + 13 + 4`），严格保留 UTF-8 BOM 与 LF。
  - **Patch 48（`events/GER_events.txt`，单遍无冲突合并）**：`GER_Reichskanzler_Hitler.5/.6` 为 `GER_Kurt_von_Schleicher_Deputy` 增加 `is_character_slot = Deputy_Leader is_hired_as_advisor = yes` 守卫；`GER_Fall_Weserubung.2/.3`（Spec C）在史实模式下将丹麦 `DEN` 保持为独立非交战保护国 `DHGE_den_protectorate` 直至野生动物园行动；`GER_Danube.1/.3`（Spec G1）将 `HUN`/`BUL` 设为非交战三国同盟成员 `DHGE_tripartite_pact_member`。
  - **Patch 49（`common/decisions/SOV_decisions.txt`）**：`SOV_Launch_Operatsiya_Sochuvstviye`（Spec A）禁止对已属 `ENG`/`USA` 阵营或傀儡的 `PER` 宣战；`SOV_Occupy_Lithuania`（Spec H）补齐 `11/189/965`（及 `LIT` 拥有时的 `188`）宣称。
  - **Patch 50（War Room & 巴巴罗萨循环，Spec B/E）**：`_War_Room_Operations_scripted_triggers.txt` 为 `operation_red_dawn` / `operation_unthinkable` 增加史实 AI `date > 1946.1.1` 门控；`00_on_actions.txt` 与 `_War_Room_Operations_scripted_effects.txt` 从 `add_to_war` 全员循环排除 `DEN/BUL/FIN/VIC/PBM/GGP/RNR/RND/RBF/ROS/RUK/RMO/RKA`，并将 `FIN` 保持为 `DHGE_FIN_cobelligerent` 而不拉入轴心阵营。
  - **Patch 51（维希安东行动与中立，Spec D）**：`common/decisions/GER_decisions.txt` 将 `GER_Fall_Anton` 门控至 `date > 1942.11.1` 且 `459`（阿尔及尔）由 `ENG`/`USA` 控制（或 `date > 1942.11.11`）并置位 `DHGE_case_anton_triggered`；`events/FRA_events.txt` `FRA_Capitulation_of_France.2` 增设 `can_not_declare_war = yes`。
  - **Patch 52（芬/保协同与傀儡拒战，Spec F/G2/I1）**：`events/FIN_events.txt` `FIN_Continuation_War.1` 改为独立 `declare_war_on` 对苏宣战并兼容 `FIN_Moscow_Armistice.1/.2`；`events/BUL_events.txt` `BUL_September_Coup.1/.2` 兼容 `DHGE_tripartite_pact_member`（承接 Patch 41）；`common/autonomous_states/01_GER_Marionettenstaat.txt` 设 `can_decline_call_to_war = yes`。
  - **Patch 53（`common/decisions/_Occupation_GER_decisions.txt`）**：修复 `RBF` 刷兵州复制粘贴 Bug（`7` 荷兰 -> `6` 布鲁塞尔）、补充 `is_controlled_by_ROOT_or_ally = yes` 与 `ai_will_do` `+120`；放宽 `ROS`（`date > 1941.7.20`、`12` + `{805,206,13}` 2/3）与 `RUK`（`date > 1941.8.25`、`1499` + `{201,202}` 1/2，`202/1499` 安全刷兵），改为严格 `is_controlled_by = GER` 转移并记录 `DHGE_RK_CREATED`。
  - **Patch 54（`history/units/GER_SS_Waffen_Mech.txt`）**：为 `SS-Panzer-Division` 增配 `heavy_armor_company = { x = 1 y = 1 }`。
  - **Patch 55（`events/USA_events.txt`）**：`USA_Trinity_Test.1` 为 `1076`（三位一体试验场）标记 `nuclear_test_site`。
  - **Patch 56（`common/national_focus/JAP_focus.txt`）**：`JAP_Hakko_Ichiu` 史实 `1940.6.1` 后追加 `ai_will_do add = 40`。
- **Gate G5 哈希基线白名单（`tools/hash_baseline.py`）**：`BASE_PATCHED_KEY_FILES` 新增 `"common/decisions/ger_decisions.txt"` 与 `"common/decisions/_occupation_ger_decisions.txt"`（与既有 `events/ger_events.txt`、`common/characters/ger.txt` 共 4 项）。
- **协同 `mod/` 收口与工具/门禁更新**：
  - `mod/`：`DHGE_v300_superevents_on_actions.txt` 移除 SE #80 触发器中误置的 `has_global_flag = DHGE_limited_ww3_active`（与 Ach #57 保持一致）；`DHGE_finland_events.txt:192` 史实模式改为 `DHGE_FIN_cobelligerent` + 军通；`00_GER_Reichskommissariat` / `00_GER_Reichsprotectorate` / `01_GER_Militarverwaltung` 全部设为 `can_decline_call_to_war = yes`；`DHGE_sia_events.txt` 阻断 `DHGE_sia.17.b` 对日属 `VIN` 残留宣战目标；`Rocketry_And_Nuclear.txt` 推迟 AI `Nuclear_Bomb_Tech` 至 `1945.1.1`（非美史实 `1945.7.1`）；`DHGE_v301_ai_research.txt` 增补 `Medium_SPG_1939 = 160`；`DHGE_ai_theaters_europe.txt` 下调德军四阶段后方缓冲 `0.12 -> 0.05` 并对齐天王星/巴格拉季昂日期。
  - `tools/check_mod.py`：`is_standalone_dhge_overlay_path()` 放行 7 份殖民总督肖像 PNG（`sud_john_maffey`、`sud_stewart_symes`、`pal_arthur_wauchope`、`nga_donald_cameron`、`rif_luciano_lopez_ferrer`、`rif_juan_moles`、`aof_jules_brevie`）；新增永久 AST 门禁 **`[on-monthly-no-root-or-ally-inside-tag]`**；`[act2-no-ger-singleton]` 扩展覆盖 `DHGE_v302_*.txt`；`[loc-stale-guard]` 更新放行 `v3.0.2`。
  - `tools/parse_live_telemetry.py`：修复 `game.log` / `error.log` 重复前导时间戳剥离（`strip_log_prefixes()` 循环剥离并保留最内层时间戳，在 `20261207_v301_live` 正确还原 `14` 超级事件与 `47` 投降事件），并新增 `v3.0.2` 遥测标记计数（`DHGE_DECLARE_WAR`、`DHGE_NUKE_DROP`、`DHGE_RK_CREATED`、`DHGE_N4A_`、`DHGE_AI_TPL_GER`、`DHGE_ITA_ARMISTICE`、`DHGE_SCW_PHASE`、`DHGE_COLLAB_CREATED`）。

## v3.0.3 实测全量修复、436 TAG、独立包补丁 Patch 57–70（+ Patch 31 升级）与门禁挂钩

- **既有补丁升级（支持全新底座 `_cold_backup` 与 `--preserve-base` 幂等迁移）**：
  - **Patch 31 升级（`common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt`）**：在既有 `allowed = { always = no }` 基础上同步设置 `visible = { always = no }`（兼容全新底座 `V250_RECALL_OLD` 与 `--preserve-base` 既有 `V250_RECALL_V250_PATCHED` 双分支及校验正则），彻底消除外交菜单重复「召回志愿军」行（L2 FAIL）。
- **新增 4 个静态休眠 TAG（`432 -> 436`，总唯一三字码 `518 -> 522`，零 1933 开局州、零冲突）**：
  - `MBF`（驻法军事管理当局，`DHGE_v303_euro_tags.txt`，6 份 TGA 复制自 `RBF.tga`，`43,308 B`）、`PHC`（菲律宾行政委员会/第二共和国）、`BRC`（缅甸行政府/缅甸国）、`N4A`（国民革命军陆军新编第四军，`DHGE_v303_asia_tags.txt`，9 份 TGA 复制自 `PHI/BRM/PRC.tga`，`66,525 B`）；已同步写入 `mod/common/countries/colors.txt` 与 `tools/tag_registry.json`。
- **新增独立包底座补丁 Patch 57–70（`56 -> 70`，共 +14 项，100% 幂等；冻结基线 `mod/common/national_focus/GER_focus.txt` 严格零改动，SHA-256 `8992827f...a8f1` 保持不变）**：
  - **Patch 57（`map/adjacency_rules.txt`）**：丹麦海峡（大/小贝尔特海峡）`DEN` `overlord` 检查补齐 `is_subject = yes` 与 `DHGE_den_protectorate` -> `GER = { has_war_with = ROOT }` 分支（消除 `2,990` 行运行时 `error.log` 报错）。
  - **Patch 58（`events/FRA_events.txt`）**：`FRA_Capitulation_of_France.2` 对全部附庸及 11 个法属殖民地（`ALG/TUN/MOR/AOF/AEF/SYR/LEB/MAD/DJI/FWI/VIN`，不碰英属 `WPC`）执行退盟与对轴心白和（`DHGE_VICHY_COLONIES_NEUTRALIZED`）；阿尔萨斯 `28`/洛林 `1169` 划归 `GER`；北/西法 20 州移交 `MBF`（`AUTONOMY_Militarverwaltung`、双重作用域 `set_occupation_law`、`DHGE_RK_CREATED tag=MBF`）；安全设置 `FFL` 首都（`790 -> 635 -> 320`）并直派 `DHGE_col.10`；补齐 `FRA_Henri_Mordacq_CoStaff` `has_character` 守卫。
  - **Patch 59（`common/decisions/GER_decisions.txt`）**：`GER_Fall_Anton` 接壤条件兼容 `is_neighbor_of = MBF`（排在 Patch 51 之后）。
  - **Patch 60（`common/decisions/_Occupation_GER_decisions.txt`）**：合并双重作用域 `<RK> = { set_occupation_law = secret_police_oversight }`（`RNR/RND/RBF/RKS/ROS/RUK`）+ `RBF` `1944.7.18` 前启用 `DHGE_RBF_MIL_ADMIN` 外观标签 + 为其余 9 个总督区（`RNR/RND/RKS/GGP/RMO/RKA/RTU/RUR/RSB`）补齐 `DHGE_nonbelligerent_occ_admin` 与 `DHGE_RK_CREATED` 遥测（排在 Patch 53 之后）。
  - **Patch 61（`common/on_actions/00_on_actions.txt` & `_War_Room_Operations_scripted_effects.txt`）**：巴巴罗萨与雷暴 `add_to_war` 循环排除 `MBF` 并完整保留 `NOT = { tag = RBF }`（排在 Patch 50 之后）。
  - **Patch 62（`events/FIN_events.txt`）**：`FIN_Winter_War.12` 新增 `DHGE_FIN_WINTER_WAR_PEACE` 日志；`FIN_Continuation_War.1` 先宣称后宣战、改用 `type = take_state`（`146/216/215`）并记录 `DHGE_FIN_CONTINUATION_WAR`（保留 Patch 52 校验令牌）。
  - **Patch 63（`events/GER_events.txt`）**：`PBM`/`SLO` 建立路径 A/B 补齐 `DHGE_nonbelligerent_occ_admin` 与 `can_decline_call_to_war = yes` 规则（排在 Patch 48 之后）。
  - **Patch 64（`events/PRU_events.txt`）**：`PRU_Ecuador_War.1/.4/.7` 锁定双边局部战争（`DHGE_ecu_pru_local_war` + `can_join_factions = no` 并在停火后恢复）。
  - **Patch 65（`events/JAP_events.txt`）**：`JAP_Indochina.2` 在 `set_autonomy` 前对 `VIN`/`FRI` 执行 `leave_faction = yes` + 对德/意/轴心/非日敌国白和 + `end_wars = yes end_civil_wars = no`（根治 P0 日德互战，排在 Patch 19e 之后）。
  - **Patch 66（`events/CHI_events.txt`）**：`CHI_Fujian.2` 为史实 AI 附加 `DHGE_v303_FUJ_isolated_revolt` 与 `DHGE_v303_CHI_fujian_suppression`。
  - **Patch 67（`events/SOV_events.txt` & `common/decisions/ITA_decisions.txt`）**：`SOV_Molotov_Ribbentrop.1` 增加 `date > 1939.9.16` 门控（保留非史实 `>0.3` 与 `>0.85` 保险阀）；`ITA_Demand_Islands_from_Greece` 适配统一意树并将 AI 门控提前至 `date > 1940.10.8`（**严格跳过 `GER_focus.txt` 冻结文件**）。
  - **Patch 68（`common/ai_strategy/_DH_Production_Air.txt`）**：移除 `GENERIC_Factory_Balance_1` 多余重复的 `enable = { always = yes }`（压制 `strategic_air_enable_mission_command` `519×` 刷屏）。
  - **Patch 69（运行时 `error.log` 文本/脚本守卫）**：`_DH_Cabinet_and_Laws_l_{english,simp_chinese}.yml` 补齐 `£political_advisor_cost_texticon` 后空格（保留 UTF-8 BOM 与 EN CRLF / ZH LF）；`_Misc_Flavor_events.txt` 守卫 `SHD_Han_Fuju`；`_Reserves_And_Militias_scripted_effects.txt` 守卫 `217/219` `has_resistance = yes`；`SOV_decisions.txt` 全部 `32` 处疏散 `remove_building` 补齐 `{btype} > {lvl - 1}` 守卫。
  - **Patch 70（14 处重复 `add_country_leader_role` 守卫）**：在 9 份基础事件文件（`USA/SIA/FRA/JAP/NOR/ENG/PRC/FIN/AST`）包裹 `has_ideology -> promote_character`，并剥离 `AST_events.txt` UTF-8 BOM。
- **协同 `mod/` 收口、AI 计划回执与工具更新**：
  - `tools/ai_plan_patches.json`（维持 `30` 补丁）经 `build_ai_plan_override.py` 基于 SHA-256 精确验证上游 `GER.txt`（`bc12b83b...`）重生成 `mod/common/ai_strategy_plans/GER.txt`（`ec226559...`）与 `baseline/ai_plan_build_receipt.json`，将 `DHGE_hist_condor_legion` / `DHGE_hist_lessons_of_spain` 后移至 `GER_Around_the_Maginot` 之后。
  - `mod/`：`DHGE_spa_focus.txt:1318` 与 `DHGE_fra_focus.txt:150,174,422` 顾问守卫；`Sino_Japanese_Conflict_events.txt:759` `divisions_in_border_state` 守卫及 `L1505` `DHGE_COLLAB_CREATED tag=WJW` 严格格式；`DHGE_bul_events.txt` `.17/.26` 史实三国同盟延迟门控；`DHGE_v250_mtth_dispatch_on_actions.txt` 南进 `.17/.18/.19` 对齐及 `.20` 分发；`DHGE_v220_colonial_autonomies.txt:137` `NYO` `can_decline_call_to_war = yes`；`DHGE_v301_europe_events.txt` `DHGE_v301_eu.5` 安东行动即时移交 `MBF`；`DHGE_v280_perf_div_caps.txt` / `DHGE_v301_cmd_hygiene.txt` 显式纳入 `MBF/PHC/BRC` 及 `N4A` `<= 12` 编制上限。
  - `tools/parse_live_telemetry.py`：新增 14 项 `v3.0.3` 遥测前缀（`DHGE_NONBELLIG`、`DHGE_AI_TPL_ERA`、`DHGE_PMC_ESTABLISHED`、`DHGE_JAP_GER_FRATRICIDE_FIXED`、`DHGE_FIN_CONTINUATION_WAR`、`DHGE_TRIPARTITE_WAR_USA`、`DHGE_FFL_AEF_RALLIED`、`DHGE_VICHY_DAKAR`、`DHGE_FFL_GABON`、`DHGE_FFL_LEVANT`、`DHGE_ALLIES_MADAGASCAR`、`DHGE_ALLIES_TORCH_RALLY`、`DHGE_RK_UPGRADED`、`DHGE_GER_HIST_LAW`）。
  - `tools/check_mod.py`：`[loc-stale-guard]` 更新放行 `v3.0.3`；`[act2-no-ger-singleton]` 扩展覆盖 `DHGE_v303_*.txt`。

## v3.0.4 实测平衡回调、五大新设计方向与独立包补丁 Patch 71

- **新增独立包底座补丁 Patch 71（`tools/dh_base_patch_specs.py`，100% 幂等；冻结基线 `GER_focus.txt` 严格零改动）**：
  - `common/characters/FLA.txt:6`：`GFX_P_FLA_Staf_De_Clercq_0` → `GFX_P_FLA_Staf_de_Clercq_0`（零字节复用底包肖像）。
  - `common/decisions/GER_decisions.txt`：`GER_Fall_Anton` 增加 `NOT = { has_global_flag = DHGE_case_anton_triggered }` 互斥守卫与 `DHGE_CASE_ANTON_BASE_TRIGGERED` 遥测日志（移除 `OR` 内误置的反向解锁项）。
  - 6 处剩余底包重复 `add_country_leader_role` 守卫（`JAP_events.txt:869`、`FRA_events.txt:3529`、`ITA_events.txt:5548`、`AST_events.txt:286` [双处]、`AST_events.txt:447`、`RAJ_events.txt:54`）与 `PHI_events.txt:24` `retire_character` 守卫。
- **核心 `mod/` 变更**：
  - 东线过冲回调（`barbarossa_blitz` 与 `typhoon_surge` 改为互斥，下调德军一期增益与苏军一期震荡，提前莫斯科紧急坚守至 `sp > 0.35`）、北非与中东平衡回调（新增 `DHGE_v304_allies_el_alamein_hold_ai` / `DHGE_v304_allies_torch_foothold_ai` / `DHGE_v304_aoi_mountain_hold_ai`）、意大利空军修复（移除 `DHGE_v303_ITA_Ground_Rebalance` `-35` 空军平衡值并将军工硬锁从 `50` 降至 `29`）。
  - 移除对傀儡/附庸的强制 `white_peace`（删除 `PBM`、`DEN` 附庸、`NYO` 月度/开战强制白和及 `DHGE_v301_no_autowar.txt` 附庸拒参战锁；保留 `garrison`/海外战线性能抑制与主权国 `BUL-SOV`/`FIN-USA`/独立维希规则）。
  - 日军外蒙集结修复（`QIH/NXA/XIJ/XIK` 改为条件入盟、`DHGE_v304_JAP_Outer_Mongolia_No_Stack`、`Stance_Strike_North` 绑定 `DHGE_JAP_kantokuen_siberia`）与 1938 武汉优先策略（`DHGE_v304_JAP_Wuhan_1938_Campaign`）；`BRC`/`PHC` 支持 `is_in_faction_with = JAP`；`NAC` 成立需后方稳固并附带守备师。
  - 新增德国胜苏海军与海狮转型（`DHGE_v304_strat.1` + AI 策略 + 决议）、中东突破英伊土连锁反应（`DHGE_v304_strat.2..6`）、第二幕 **红色欧洲（`DHGE_act2.9`）** 与 **全面僵局（`DHGE_act2.8`）** 互斥剧本，以及 `MBF/PHC/BRC/N4A` 战后孤儿标签收尾（`DHGE_v304_on_actions.txt`）。
  - 修复 `AOF` 政治面板 `[This.DHGE_GetHogBadgeLine]`、1080p 顶栏 `DHGE_topbar_resources_window`（`y = 74`）、`unit_rifle_detachment_icon_small`、`war_room_event_ai_factor_event_42_option_{1,2,3}`、`DHGE_fra_focus`/`DHGE_spa_focus` 顾问守卫、`DHGE_jap_focus:1570`、以及 `NAJ` 杨靖宇 / `SDG` 苏锡文 / `BEL` De Clercq 零字节肖像复用。
  - `tools/check_mod.py`：`[loc-stale-guard]` 放行 `v3.0.4`（忽略 `#` 注释行）；`[act2-no-ger-singleton]` 覆盖 `DHGE_v304_*.txt`。

## 已实测的引擎与 DH/UI 边界约束（供后续阶段复用）

- **右上角点击死区（M1A rc4 Run A/B/C 实测，v3.0.1 AST 硬拦截）**：纯 DH+CN 在 2560×1440 分辨率下，屏幕右侧约 550px、上半屏存在原生 HUD 拦截死区。顶栏第一行入口 `DHGE_auto_topbar_entry` 固定位于 `position = { x = -760 y = 8 }`（Run C 10/10 必中），`DHGE_almanac_topbar_entry` 位于 `x = -660 y = 9`；v3.0.1 将曾误入死区的 `DHGE_twr_topbar_entry`（`-1038, 43`）与 `DHGE_ach_topbar_entry`（`-949, 43`）迁至第二行并由 `[topbar-deadzone-guard]` 永久拦截；M2–M4 新增国策优先排在 `x <= 42` 安全区（`DHGE_GER_brown_revolution` 全部 86 国策位于 `x ∈ [0, 40]`）。
- **有效 scope 迭代器（M1B v0.2 实测）**：`any_owned_controlled_state` 不是 HOI4 有效触发器（已由 `tools/check_mod.py` `[scope]` 规则硬拦），条件检查改用 `any_owned_state = { is_controlled_by = ROOT ... }`；效果侧 `random_owned_controlled_state` 合法。
- **州变量与运算符（M1A rc1–rc3 实测）**：HOI4 州 ID 存为负定点数，非空判断用 `NOT = { check_variable = { <var> = 0 } }`；禁止 `>=`/`<=` 简写；禁止在 `scripted_guis` 的 `effects` 中写 `log`；`.yml` 非国家 TAG 前禁写裸 `@`。
- **独立国策树切换与跨模块依赖（M2+ v0.4 核实）**：`load_focus_tree = { tree = DHGE_GER_brown_revolution keep_completed = yes }` 只保留新树中也存在的国策 ID，因此 M1A `DHGE_at_unlocked_trigger` 同时放行 `has_country_flag = DHGE_sa_coup_active`，确保切树后自动编制不回锁。
- **DH 自定义 UI 文本规范（M2 v0.3/v0.3b 实测）**：所有 `news_event` 正文必须以 `[GER.GetNewsIcon]`（或对应国家）开头避免压图；所有决议分类 `_desc` 必须以 `\n\n` 开头避免压标题；自定义 `autonomy_state` 须配套 `GFX_<ID>_icon` 图标定义（`interface/DHGE_sa_autonomy.gfx`）；国家路线游戏规则须带 `£texticon_german_flag£ ` 图标前缀。

## v3.1.0 Wave-0 地基重构、底包模块化与解冻契约（Patches 72–78）

- **方案 C 混合底包架构**：原单体 `tools/dh_base_patch_specs.py`（`12,339` 行）已按领域拆分为 `tools/base_patches/` 包（`_common.py`、`core_engine.py`、`characters_loc.py`、`germany_europe.py`、`allies_west.py`、`soviet_med.py`、`east_asia.py`、`v310_wave0.py`、`__init__.py`），原 `tools/dh_base_patch_specs.py` 保留为全符号向后兼容门面。
- **`GER_focus.txt` 正式解冻契约**：经用户 `2026-12-07 19:39` 授权解冻，登记于 `baseline/override_receipts.json`（`status = unfrozen_contract_guarded`），保留解冻前基线 SHA-256 `8992827f8b48219207c1b9c5048ee4e100aa2fbe6be055d87741618d8b14a8f1`，由 `check_mod.py` `[focus-id-xref-guard]` 强制守护树 ID `GER_fascist` 及全部 `53` 个外部引用契约国策 ID。
- **Patch 72**：`common/on_actions/DH_on_daily.txt` — 为 `update_unemployment_modifier` 增加 `DHGE_last_unemp_val` / `DHGE_last_unemp_mod` 脏标节流，保留 `DH_Country_Optimised` 跳过守卫。
- **Patch 73**：`common/characters/JAP.txt` — 5 处 `on_add` 派系声望效果包裹入 `OWNER = { ... }`（修复 HOI4 1.20 角色作用域错误）。
- **Patch 74**：`common/occupation_laws/occupation_laws.txt` — 为 7 项占领法补齐写实非核心 `local_manpower` 惩罚（配合 `DHGE_economy_defines.lua` `LOCAL_MANPOWER_ACCESSIBLE_NON_CORE_FACTOR = 0.01`、`MAX_NON_CORE_MANPOWER_FACTOR = 0.25`、`INITIAL_HISTORY_COMPLIANCE = 70.0`）。
- **Patch 75**：`common/national_focus/united_nations_shared.txt` — 增加 `allow_branch` 后期显现门及 `DHGE_USA_act1_new_deal` / `DHGE_ENG_act1_national_gov` / `DHGE_FRA_act1_valse` 无碰撞 `offset`（`x=1..21`，与 `FORMEPI` `x=22..32` 隔离）。
- **Patch 76**：将 `common/scripted_triggers/BUL_scripted_triggers.txt.txt` 规范化为 `BUL_scripted_triggers.txt`。
- **Patch 77**：依据 `tools/base_patches/v310_focus_bridge_map.json` 桥接 61 项经核实的失效底包大国 `has_completed_focus` 与 33 项 `complete_national_focus` / `unlock_national_focus` 事件点（`DHGE_bf_<ID>`，跳过 `hash_baseline.py` 未覆写基线文件）。
- **Patch 78**：`common/characters/HUN.txt` 与 `SPA.txt` — `Deputy_Leader` 的 `OWNER` `on_add`/`on_remove` 增加 `mark_focus_tree_layout_dirty = yes`，支撑 `DHGE_v310_term_focus_pilot.txt`（32 项 `HUN + SPA` 任期动态国策试点）。
- **新增门禁**：`[focus-id-xref-guard]`、`[advisor-slot-guard]`（验证 `mod/` 全部 `Deputy_Leader` `incumbent_deputy_var` 与零裸 `deactivate_advisor`）。

## v3.2.0 经济 2.0、内阁 2.0、轴心/亚洲傀儡、奇袭与条约会议（Patches 79–80）
- **Patch 79**：`history/countries/POL - Poland.txt` — 招募 3 名波兰 `slot = Minister` 历史部长。
- **Patch 80**：`common/characters/{FRA,ENG,JAP,USA}.txt` — `Deputy_Leader` 的 `OWNER` `on_add`/`on_remove` 增加 `mark_focus_tree_layout_dirty = yes`。
