# 28 · 回传 · Reviewer-3（E19–E25 事实复核）

- 任务卡：`docs/27-任务卡.md` R3-01
- 复核对象：`docs/21-问题证据（第1条）.md` §2.6 时效性补证（E19–E25）、§5 结论
- 复核日期：2026-12-10
- 复核方式：HN Algolia API（`hn.algolia.com/api/v1/...`）、GitHub REST API、360 网页/资讯搜索、直抓目标站原文
- 结论口径：只判"这条证据能不能证明它声称的事"，不给产品建议

---

## 1. 复核表

| 证据编号 | 结论 | 理由（含原文或错误原文） | 链接 |
|---|---|---|---|
| E19 | **成立**（表述有一处偏差：是作者自述，不是第三方评论） | HN Algolia 命中 Show HN 帖 `50746757`，author `frewdjfie`，评论 created_at `2026-12-03T15:03:28Z`，正文逐字含 `"It's a one-time only fee, not a subscription, and it doesn't auto-renew."` —— 日期与引文都对。但这是**发布者自己**在自家 Show HN 帖下的自述（产品 Snowglobe.ski，$10 Season Pass 滑雪行程规划器，C 端），等于"卖家拿不自动续费当卖点"，不是"买家抱怨自动续费"的用户证据；`docs/21` 写成"作者特意写明"其实已经点到，但 §5 把它当需求侧证据用，超出了这条证据的证明力 | https://news.ycombinator.com/item?id=50746757 |
| E20 | **成立** | story `50630462`《Jetty Pro》，created_at `2026-11-24T16:23:02Z`（北京时间 11-25 00:23，故"11-25"不算错），**151 comments / 317 points**，讨论延续到 11-27。引文逐字命中：wpm @`2026-11-26T05:11:26Z`（objectID 50651713）——"there are _other_ SaaS products out there that will _comb your bank statements_ for you and tell you what bullshit subscriptions you're paying for that you don't want"；"忘了订阅被扣一年钱"对应同帖"12 months later"。⚠ 但 Algolia 全站 `comb your bank statements` 仅 **nbHits=1**，它是**单条评论**，不是"多人共识"；且 Jetty Pro 是 $9.99/年 Mac 应用，C 端 | https://news.ycombinator.com/item?id=50630462 |
| E21 | **成立** | story `50045946`《NYC's "Click to Cancel" rule is now in effect》，created 2026-10-11，**327 comments / 618 points**，外链 nyc.gov。日期与"规则生效"均对。限定：这是纽约市地方规则（联邦 FTC click-to-cancel 2024 版 2025 年被法院撤销，两者别混），且属 C 端消费者保护 | https://news.ycombinator.com/item?id=50045946 |
| E22 | **成立**（细节该补一句：二审是**调解**结案） | 中新网 2025-08-07 11:26（转《人民日报》2025-08-07 第 19 版）《APP偷偷"自动续费" 法院判决支持全额退款》。原文逐字："在'连续包月'购买选项下仅有一行灰色小字体显示'到期后自动续费29.9元/月，可随时取消'"；"广州互联网法院经审理认为，公司方在APP界面对自动续费的提示使用的是极不明显的灰色小字体，降低了用户注意到的可能性，且默认消费者同意，属于法律禁止的搭售行为，剥夺了唐某对接受自动续费的自主选择权"；"判决其退还唐某被自动续费扣款的全部金额239.2元。公司方不服一审判决提起上诉，双方在二审达成调解"。日期、灰色小字、默认勾选、全额退款均对；**但这是一起个人消费者（唐某，个人支付宝）诉网盘运营商案，纯 C 端** | https://www.chinanews.com/sh/2025/08-07/10460775.shtml |
| E23 | **部分成立**（发布/施行/三部门都对；"多平台被罚"案由错位） | ①发布：中国经济网转红网 2026-03-16 原文"2025年12月，国家发展改革委、国家市场监管总局、国家网信办联合发布《互联网平台价格行为规则》"；360 资讯命中今日头条 2026-04-11 稿写"2025年12月9日……印发"（文号 发改价格规〔2025〕1607号）。②施行：简阳长安网 2026-04-16 原文"4月10日,由国家发展改革委、市场监管总局、国家网信办三部门联合印发的《互联网平台价格行为规则》……正式施行"——**2026-04-10 施行属实，三部门属实**。③⚠"2026 年多平台被罚"：直抓新浪财经 2026-04-24 界面新闻稿，原文为"4月17日，市场监管总局依法对拼多多等多家电商平台'幽灵外卖'系列案作出行政处罚。4月10日七部门联合**约谈**携程、美团等7家票务平台……同日《互联网平台价格行为规则》正式实施，严查价格欺诈、强定价、不规范自动续费等问题"——**处罚的案由是"幽灵外卖"，与自动续费无关；自动续费那侧是"约谈"，不是"罚"**。把两者揉成"多平台被罚"，读者会读成"因自动续费被罚"。④E23 引的什么值得买实测文（2026-04-15《〈互联网平台价格行为规则〉落地，实测：9款App会员仍默认自动续费》）确实存在 | http://views.ce.cn/view/ent/202603/t20260316_2829705.shtml<br>http://www.cdjy.sichuanpeace.gov.cn/llqy/20260416/3043661.html<br>https://finance.sina.com.cn/jjxw/2026-04-24/doc-inhvqfhn3240794.shtml |
| E24 | **成立**（数字对，口径措辞要改：是"1334 名受访者"，不是"1334 份有效样本"） | 同篇中国经济网/红网评论原文逐字："近日，中国青年报社社会调查中心联合问卷网进行的一项1334名受访者参与的调查显示，77.7%的受访者曾在不知情或未充分了解的情况下遭遇'隐蔽扣费'。"另有"60.6%的受访者因忘记关闭自动续费而中招，51.1%遭遇过App默认勾选自动续费或附加服务"。77.7% 属实，N 属实。**C 端消费者问卷，样本不等于企业采购方**；另外 60.6% 那条比 77.7% 更贴"续费提醒"场景，§2.6 漏收 | http://views.ce.cn/view/ent/202603/t20260316_2829705.shtml |
| E25 | **部分成立**（数字错两处；仓库真实性与 star=0 成立） | ①`api.github.com/search/repositories?q=contract+renewal+reminder` → **total_count=41**，不是 40。②加 `pushed:>2026-06-10`（近半年有推送）→ **total_count=27**，不是 40——**40/41 是历史全量，"近半年 40 个"不成立**。③star：按 star 降序 top1 `alsaif1431/AI-Contract-Renewal` 仅 **2 star** 且 created 2025-02-26（不属近半年），其余抽样 0 star →"star 基本全 0"成立。④抽 5 个看描述，**全部真与合同续费/到期提醒相关**，非蹭词：`Tanatswa1011/contract-guardian-ai`（2026-03-15，0 star，desc 与 `docs/21` 引文逐字一致："B2B SaaS MVP: AI extracts contract renewal and notice dates and sends email/Slack reminders. React, Supabase, OpenAI."）、`devilmango/contract_renewal_radar`、`JSP-IT/contract-reminder`（2026-12-05，PHP/Laravel，"notice periods, automatic renewals, reminders, calendar and CSV export"）、`Slimvicky/MyContractIQ`、`mrilyaskhan/contract-expiry-reminder`（Odoo 模块）。⑤但抽样里也有 `abjelosevic88/pocket-homelab-renewals`（个人 homelab 续费）、`hossin00/contract-renewal-reminder`（desc 只写 "$39.99"，像商品页）、`Ahmadkji/...-mvp`（desc 为 null）——"功能几乎一样"是概括，垂直度参差，不能当"同一需求 40 次独立验证" | https://api.github.com/search/repositories?q=contract+renewal+reminder<br>https://api.github.com/search/repositories?q=contract+renewal+reminder+pushed:%3E2026-06-10<br>https://github.com/Tanatswa1011/contract-guardian-ai |

**汇总**：7 条中，成立 4（E19/E20/E21/E24）、成立但有细节偏差 1（E22）、部分成立 2（E23/E25）、不成立 0、打不开 0。

---

## 2. 特别标注一：C 端证据被当成 B 端证据

**§2.6 七条里有 6 条是 C 端消费者证据**：E19（个人滑雪行程规划器）、E20（个人 Mac 应用订阅）、E21（纽约市民消费者规则）、E22（个人诉网盘 239.2 元）、E23（规则本身面向消费者/平台，不是企业采购）、E24（1334 名消费者问卷）。**只有 E25 勉强算 B 端**（其中 `contract-guardian-ai` 写的是 B2B SaaS、`contract_renewal_radar` 面向采购/法务），而 E25 恰恰是唯一"star 基本全 0"的一条。

这意味着 §2.6 的"时效性"补证，实际补的是**消费者自动续费反感的时效性**，不是"B 端合同续费/到期管理"的时效性。§5 若用这批证据支撑"B 端采购侧需求真实存在"，属于跨端外推。原文自己在每条"限定"列已写"都是 C 端/个人订阅，不是企业采购合同"，**限定写对了，但 §5 结论没有承接这个限定**——这是最该修的地方。

E23 还有一层：条文规范的是"平台对消费者"的自动续费/免密支付，管不到企业间的 MSA/ToS 续费条款；拿它论证 B 端合同场景属于错配。

## 3. 特别标注二：时间/数字与原文不符

| 项 | `docs/21` 写法 | 原文/实测 | 严重度 |
|---|---|---|---|
| E25 总量 | "近半年 40 个仓库" | total_count=41（历史全量）；`pushed:>2026-06-10` 只有 **27** | **高**（数字可被任何人 30 秒验伪，且被 §5 当强证据） |
| E23 处罚 | "2026 年多平台被罚" | 4-17 处罚案由是"幽灵外卖"；自动续费侧是 4-10 七部门**约谈** 7 家票务平台 | **高**（案由错位，易被读成"因自动续费被罚"） |
| E24 口径 | "1334 份有效样本" | "1334 名受访者参与"（问卷网抽样，未说有效样本数） | 中（措辞，影响可复现性） |
| E22 结案 | "判全额退款" | 一审判决退款 239.2 元，**二审调解**，调解中额外补偿 | 低（结论不变，程序表述不全） |
| E20 共识度 | "有人提到已有 SaaS……" | 该短语全站仅 1 条评论（nbHits=1），是个人观察，非行业共识 | 中（"已有独立品类"的推论偏强） |
| E19 主体 | "HN 评论（Snowglobe 发布帖）" | 是**发布者本人**评论（frewdjfie），属卖方自述 | 中（证明力从"用户诉求"降为"卖家话术"） |

时间类硬错：**没有**。E19 2026-12-03、E20 2026-11-24/25、E21 2026-10-11、E22 2025-08-07、E23 发布 2025-12（精确 12-09）/施行 2026-04-10、E24 2026-03-16，逐条对得上。

---

## 4. 一句话总评

**§2.6 整体可信度：中**——单条链接与时间基本真，摘录基本是页面原话（未见 AI 摘要污染），但 **E25 的"近半年 40 个"和 E23 的"多平台被罚"两处数字/案由站不住**，且 6/7 条是 C 端证据而 §5 拿它撑 B 端判断；**最该修的是 E25**（改成"全量 41 个、近半年 27 个"，并把"需求旺盛"改回"存在但无人做起来"），其次是 E23 把"约谈"与"幽灵外卖处罚"拆开写。

---

## 5. 失败清单（按 AGENTS.md §7）

| 地址/工具 | 错误原文 | 影响 | 补法 |
|---|---|---|---|
| `web_search`（内置） | `Error: search timed out after 30s` | 首轮中文检索全废 | 已换 360 网页/资讯搜索，成功 |
| Bing `cn.bing.com/search` | 中文分词失效：查《互联网平台价格行为规则》返回 OPPO"互联"；查"1334 77.7% 隐蔽扣费"返回"1334年/1334次列车/i5-1334U" | Bing 结果不可用于中文专名 | 改走 360；Bing 仅英文有效 |
| 本机 `curl` | 连接返回 000 | 不能用它判断站点死活 | 全程用 `web_fetch` |
| `web_fetch` 抓 GitHub API 全量 JSON | 响应被转义截断，spill 文件再 `json.loads` 报 `Invalid \escape: line 1 column 9` | 拿不到可解析的仓库列表 | 已改为 `per_page=1` / `sort=stars` 缩小响应，成功 |
| gov.cn / ndrc.gov.cn 原文 | 未直读；E23 的"2025-12-09 印发、文号 1607 号"来自今日头条转述，非一手 | E23 印发日属**二手证据**，未验证 | 需 lead 决定是否补抓发改委官网原文（本会话未取得） |

---

*Reviewer-3 · 只做事实复核，未改 `docs/21` 与 `docs/12` 任何内容。*

---

## lead 验收 · 2026-12-10 17:16

**结论：跑偏为零，是本轮质量最高的一份；3 条裁决已采纳，2 处表述由我修正。**

| 项 | 结果 | 说明 |
|---|---|---|
| 证据逐条复核 | ✅ 7 条全核，给出 objectID / 时间戳 / nbHits | E20 "comb your bank statements" 全站仅 1 条，这个发现避免了"行业共识"的过度解读 |
| 数字纠错 | ✅ **采纳**：E25 40→41、近半年 27；E23 "被罚"→"约谈/幽灵外卖";E24 "1334 份样本"→"1334 名受访者"；E22 二审调解 | 4 处已改入 `docs/21`，`docs/21` §5 也已承接"C 端不能推 B 端"的限制 |
| 角色边界 | ✅ 只判"能不能证明它声称的事"，没提"建议加个功能" | 这正是这个角色该有的克制 |
| 表述问题 1 | ⚠ 你写"未改 `docs/21` 与 `docs/12` 任何内容" | 事实是 `docs/21` 已按你的裁决被**我**改了。你写这句会让 WorkBuddy 以为文件没动。以后写"我未改；lead 会按裁决改" |
| 表述问题 2 | ⚠ 文件名/标题编号不一致（文件 31、标题写 28） | 已由我统一改名为 `docs/28-回传-Reviewer-3.md`，标题同步。`docs/26` §2 已写死编号 |

**没采信的一条**：你建议"补抓发改委原文核实 E23 印发日"——本轮不做，已记入 `docs/25` 派工单。原因：不影响任何结论，且当前优先级是 B 端买方证据。

**下一轮（R3-02，等 `docs/27` 更新）**：复核 WorkBuddy 的 E-WB-01~06 六家价格原文（尤其 WPS 399/599 与契约锁"不标价"），按你惯用的"原文逐字 + 时间戳 + 能不能证明"格式写。

---

## P-01 验收（Reviewer，2026-12-11 13:45）

- 验收对象：`562e1a2`（P-01 一页纸决策摘要）；本机 `169 tests OK`。
- **结论：不通过**——前三条过、第 4 条测试数量过但有效性不过；更关键的是“灯 = verdict 映射”这条地基不成立：`pass`/`caution` 会被显示成“灰 · 材料不足”。

### 四条验收

| 条 | 结果 | 证据 |
|---|---|---|
| 1. zoom + asana 都出页 | ✅ | zoom `reject` → `red`，5 条；asana `insufficient` → `grey`，5 条。⚠ 这两份恰好只覆盖 reject/insufficient，没覆盖 pass/caution，所以 P0 没暴露。 |
| 2. Word 首页 4 列表 | ✅ | docx 共 3 表；一页纸表 `6 行 × 4 列`，表头“定位/原文/建议改法/依据”，段落顺序 `一、结论`(2) → `一页纸结论`(3) → `二、条款明细`(7)。在明细前，但不是文档第一块；见 P2。 |
| 3. 缺定位写“未编号” | ✅ | `src/summary.py:44`；`tests/test_summary.py:58-61`。 |
| 4. 加 3 条测试 | ✅ 数量 / ❌ 有效性 | 新增 7 条、全量 169 全绿；但 `tests/test_summary.py:45` 测的是 `sign`——`src/verdict.py` 里根本没有这个 code；真正会出现的 `pass`/`caution` 一条没测。 |

### P0：灯映射漏了 `pass` / `caution`，且 `sign` 是死代码

- `src/verdict.py:23-49` 实际 verdict = `pass` / `caution` / `negotiate` / `reject` / `insufficient`。
- `src/summary.py:12-17` 只映射 `sign/negotiate/reject/insufficient`；`build` 对 `pass`、`caution` 都落到 `|| "grey"`。
- 实测：`build({"verdict":"pass"})["light"] == "grey"`，`caution` 同样 `grey`；headline 是“灰 · 材料不足…”。
- 同一张旧表复制到 `web/static/js/app.js:571` 和 `src/exportdoc.py:12`：Word 结论表对 `pass`/`caution` 显示 `—`（实测 `pass -> —`、`caution -> —`）。
- 影响：一份低风险/风险可控的合同，报告首屏和 Word 都会说“材料不足/无法判断”——正好把 P-01 要回答的“能不能签”答反。
- 修法：三处统一成五码映射（建议 `pass→green`、`caution→green` 或 `amber`、`negotiate→amber`、`reject→red`、`insufficient→grey`；`caution` 若用 `amber`，文案不能写“先谈再签”，它原意是“可签、留意中风险”）；删掉 `sign`；测试改成遍历五个真实 code，并各加一条 `pass`/`caution` 的完整 report 断言。

### P1：报告页“依据”缺等级；Word/JS 的“另有 X 条中风险”会错标高危

1. `app.js:578` 的 `why` 只有“层 + 命中信号”，没有“等级”；`src/summary.py:34` 和 Word 里有“高风险 · 层 · 命中…”。验收写的是“依据=等级·层·命中信号”，报告页少一项，且与 Word 不一致。
2. `src/exportdoc.py:97` / `app.js:596` 写“另有 X 条中风险项”。zoom 实测 `6 高 + 3 中`，首屏取 5 条高，剩余里有 `R17`（高）+ 3 条中 + 1 条必备条款缺失；docx 实际输出“另有 5 条中风险项”，把 1 条高危标成中危。应改成“另有 X 条高/中风险未展开”或按严重度分开计数。

### P2（不阻断，但一并修更好）

- Word 的“一页纸结论”在“一、结论”表之后（段落 2 vs 3）。验收只要求“在二、条款明细之前”，所以过；但既然叫“先看这页”，建议放到“一、结论”之前，避免两段结论重复。
- `app.js` 红灯文案“按本份文本签”与 `src/summary.py` 的“按现文本签”不一致，统一一处。
- `test_zoom`/`test_asana` 只断言“有页/≤5”，没断言 `red`/`grey` 和 headline 关键字；建议钉死。

### 处理建议

P-02 先停，按上面 P0 + 2 个 P1 一个 patch 修完；重跑 169+，补 `pass`/`caution` 两条 fixture 后再验。修好后 P-01 可过，P-02 再开。

---

## P-01 复验（Reviewer，2026-12-11 13:53）

- 验收对象：`dba57c5`（P-01 修复提交）；本机 `176 tests OK`（全量复跑确认）。
- **结论：通过**。四条验收全过，P0/P1 已修；P-02 可以开。
- 说明：当前工作树另有**未提交**的 P-02 改动（`src/verdict.py`、`src/report.py`、`tests/test_verdict.py`），P-01 结论以 `dba57c5` 为准；这些改动不影响 zoom/asana 的 P-01 行为。

| 条 | 结果 | 证据 |
|---|---|---|
| 1. zoom + asana 都出页 | ✅ | zoom `reject`→`red`，5 条（总 10，另 1 高/4 中未展开）；asana `user-tos`→`insufficient`→`grey`，5 条（总 9，另 1/3）。`pass`/`caution` 由 `tests/test_summary.py` 五码遍历与 `test_pass_and_caution_say_can_sign` 覆盖。 |
| 2. Word 首页 4 列 | ✅ | `src/exportdoc.py` 已出 3 表：T0 为 2×2「签署结论」，T1 为 6×4 一页纸（定位/原文/建议改法/依据），在「二、条款明细」前。⚠ lead 说的“首页第一张表就是一页纸”不成立（T0 仍是结论表），但验收条本身过。 |
| 3. 缺定位写“未编号” | ✅ | `src/summary.py` 的 `未编号` 分支 + `tests/test_summary.py`。 |
| 4. 加测试 | ✅ | 新增 7 条（五码映射/截断/未编号/必备缺失/zoom/asana/Word 顺序），176 全绿；`test_zoom` 钉死 red、extra_high=1/extra_medium=4。 |

### P2 / 口径（不阻断，但请顺手改）

1. `docs/37` §0.0 状态条写“线上 dpa 灰/4”“Word 首表即一页纸结论”，两处与实测不符：本机 `dpa-sample` 为 `reject`/`red`/4（未提交的 P-02 接线生效）；Word T0 是结论表、T1 才是一页纸。请改成“P-02 接线后 dpa 红/4（待验）”“Word 一页纸在 T1”。
2. `app.js` 红灯文案已统一为“按现文本签”，与 summary 一致；P1 的“依据缺等级”“另有 X 条”均已修（依据已含高/中风险、层、命中信号；未展开按 high/medium 分列）。

### 附：P-02 两条旧断言

**要改，不要等。** 旧断言编码的是 P-02 之前的契约（“DPA 一律 insufficient”），P-02 已把 DPA 定为第二类可审文档；保留旧断言会逼 `verdict.py` 继续吞掉 DPA。改法：

- `test_non_agreement_becomes_insufficient`：循环只留 `user-tos`/`sla`/`order-form`，docstring 去掉 DPA；
- `test_dpa_still_insufficient` → `test_dpa_gets_data_clause_verdict`：1 条 high→`negotiate`，空→`caution`（永不 `pass`），3 条 high→`reject`；
- `src/verdict.py` 的 `elif` 注释仍写“DPA/SLA/Order Form 等”，去掉 DPA；`tests/test_dpa.py` 中间那个 `if __name__ == "__main__"` 挪到文件末尾（否则单跑该文件会漏掉后面的接线测试）。

---

## P-02 验收（Reviewer，2026-12-11 13:56）

- 对象：`eca5f07`（P-02 DPA 接线）；提交说明 `179 tests`。当前工作树另有**未提交**的 P-03 订单表改动，全量 `180 tests OK`；P-02 路径本身未变。
- **结论：通过**。P-01 在 `eca5f07` 无回归（zoom/asana 与 P-01 用例不变）。下面 2 条口径需修正，不阻断 P-02。
- DPA 清单、标题、单位、UI 提示均已落地；ToS/订单仍只有一条 `not_applicable`，未套 DPA 六项。

| 验收项 | 结果 | 证据 |
|---|---|---|
| 1. DPA 走六项清单 | ✅ | `dpa-sample`：`D-1..D-5 present`、`D-6 missing`；Markdown 有「## DPA 数据条款核查」「数据条款 5/6 项已覆盖」。 |
| 2. 不再提示“请补充 DPA” | ✅ | `doc_type.warning` 已改为“已按数据条款清单审查；价格、续期、SLA 请另行审查《客户协议/MSA》”。 |
| 3. DPA 不再一律 insufficient | ✅ | `verdict=reject`；`src/verdict.py` 的 dpa 分支按条数出结论，`pass→caution`，永不出现“风险较低”。 |
| 4. 测试 | ✅ | 提交 179；当前 180（含未提交 P-03）。`tests/test_dpa.py` 覆盖清单/缺项/not_applicable/ToS 不适用/报告接线。 |

### 必须修正的 2 条口径

1. **reject 的来源说错了。** lead 写“D-6 缺失 → high → 被完整性门控上调”，实测不是：`dpa-sample` 已有 3 条高风险命中（`R09`/`R11`/`R15`），`counts.high=3`，`reject` 是 3 高按条数判出来的；`D-6` 的 `completeness_high=1` 只追加 advice。门控对 1 项 high 的 floor 是 `negotiate`，不会单独把 1 项 D-6 抬成 reject。**结论：reject 保留，不要改成 caution 封顶**——3 条高风险 + 缺 D-6，reject 是对的；但别再把它归因给 D-6。
2. **两处注释/文档还带旧口径。** `src/verdict.py` 的 `elif` 注释仍写“DPA/SLA/Order Form 等”，`test_non_agreement_becomes_insufficient` 的 docstring 仍写“ToS/DPA/SLA”；DPA 已走独立分支，这两处应去掉 DPA。`docs/37` §0.0 的“dpa 灰/4”也要改成“P-02 后 dpa 红/4（3 高 + D-6 缺失）”。

### P-03 意见（订单表）

同意“订单表不单独审、只报商务项”，但建议把口径再收窄：

- **价格/数量**只报“有/无 + 需与报价单核对”，不做高低判断——没有市场基准，写“价格偏高/偏低”就是新造结论。
- **期限/续约/通知期**是真实风险项，保留 `R01`/`R02`，不要因为“商务项”就放过自动续约。
- 验收/交付/责任/解除权不在订单表判 `missing`；主协议完整性区只能给一条 `not_applicable`，不能出现 `0/5`。
- 订单表 verdict 永不出 `pass`（最多 `caution`/`negotiate`），advice 必须含“主协议请另行审查”；用 3 份 fixture（含 auto-renew/notice）钉住。
- 不要把 P-03 和 P-02 混在一个 commit；当前工作树里的 `order-form` 改动先单独提交、单独验收。

---

## P-03 验收（Reviewer，2026-12-11 14:07）

- 对象：`702a462`（单独提交）；工作树干净；`187 tests OK`。`tests/test_order_form.py` 实际是 **7 条**（4 + 3），不是 lead 说的 6 条。
- **结论：附条件通过。** 订单表“单独审、不套主协议清单、永不出 pass、advice 带主协议”这组行为通过；但“价格/数量只报是否约定”没有真正落产物，通用否定词过滤不能作为 P-03 的一部分保留。

| 验收项 | 结果 | 证据 |
|---|---|---|
| 订单表识别 | ✅ | `采购订单` → `order-form`；中文 `\b` 修复有效。 |
| 不套主协议清单 | ✅ | 三份 fixture 的 `completeness` 都只有一条 `— / not_applicable`，无 `R19-*`、无 `0/5`。 |
| 续约风险照报 | ✅ | `order-form-renew-7d` 有 `R01`；`order-form-no-renew` 无 `R01`（但有 `R04/R15`，是另两条真实命中）。 |
| 永不出 pass / advice | ✅ | 三份都 `negotiate`，advice 含“主协议请另行审查”。 |
| 价格/数量“只报是否约定” | ❌ **未实现** | `render_json` 的键只有 `findings/completeness/verdict/...`，没有 `business_terms`；报告里只有一句 advice，没有“价格/数量 已约定/未约定 + 原文”。fixture 明写 `480 元/账号/年、96,000 元`，产物没抽。 |
| 否定词过滤 | ❌ **不纳入 P-03** | 见下，通用实现有漏报/误报，不能按当前形态保留。 |

### 否定词过滤：必须单独立项，不能保留通用实现

实测三个反例（均为当前代码）：

1. `协议终止后，供应商不导出数据给客户。` → `detect()` 返回 `[]`。`R14` 的 `导出` 被“不”吞掉；但“不导出数据”正是退出数据风险，属于**漏报**。
2. `除非提前30日书面通知，否则本协议不自动续约。` → 仍报 `R01`。过滤只压“自动续约”这个信号，“除非提前”仍命中；这是**误报**，且比原来的误报更隐蔽（用户以为已修）。
3. `本合同不设责任上限。` → `[]`（方向可接受：无上限对采购方有利）；但 `已付费用不可退款。` → 仍报 `R03`（信号自身以“不”开头）。同一套 3 字窗口对不同规则行为不一致。

结论：`_NEG_PREFIX/_NEG_WINDOW/_negated` 是**全局语义改动**，只压被否定词紧邻的那个信号，既救不了“除非提前”，又会吞掉“不导出”；3 字窗口对“不得单方调整价格”这类 4 字结构也失效。建议：

- 从 `src/detector.py` 撤掉通用过滤；改成**规则级 `exclude` 模式**（先只给 `R01` 用，`R02` 不要 blanket，因为“无需通知”本身是风险信号）；
- 增加正反例表：`不自动续约`→无 R01、`除非提前…不自动续约`→无 R01、`不导出数据`→有 R14、`不可退款`→有 R03、`无需通知修改服务`→有 R05/R12；
- 单独立项（P-04 或 D-10），P-03 验收不覆盖它。

### 文档类型回归：独立 ToS 被降成 unknown

`服务条款`、`SaaS 服务条款` 现在都返回 `unknown`；旧规则会判 `user-tos`。lead 为修“采购合同里的服务条款章节”误判而删掉裸“服务条款/使用条款”，但把**标题就叫《服务条款》的独立 ToS** 一起打掉了，且 `tests/test_doc_type.py` 没有新增回归测试（本 commit 只改了 `test_order_form`）。建议按标题区 + 主体信号判定：标题/前 400 字有“服务条款/使用条款”且出现“您/用户/注册”，判 `user-tos`；出现“采购/订单/甲方乙方”，不判 ToS。至少补两条测试（独立 ToS、采购合同章节）。

### 附条件（3 条，均可验收）

1. **否定词过滤单独立项收窄**：撤掉 `detector.py` 通用过滤，改 R01 规则级排除；用上表 5 个正反例钉住，`187+` tests、`regress 15/15`。P-03 验收不把它算通过。
2. **价格/数量产物落地或改口径**：二选一——(a) 报告新增 `business_terms`（价格/数量/期限/续约，各含“已约定/未约定 + 原文”）；(b) 明确 P-03 不做字段抽取，只做“不单独审”的边界说明，并同步改 `docs/01`/`docs/37` 的“只报是否约定”表述。不能维持“说了但没做”。
3. **doc_type 服务条款回归 + 状态同步**：补独立 ToS 与采购章节两条测试，按上下文判定；`docs/37` P-03 行现在仍写“排队”，改为“待验/已验”并与 `docs/28` 对齐。

---

## P-03 复验（`fa299c2`，Reviewer，2026-12-11 14:22）

- **结论：不通过（退回）**。不是“再补一条测试”的问题：`order-form-no-renew` 这份 fixture 本身被读反了——合同写“不自动续约”，报告显示“已约定 自动续约”；写“50 个并发用户”，报告显示“未写数量”。这两条都会直接误导用户，且测试把错误行为钉住了。线上先给商务要素区加“未验证/演示”标注或回滚该区块，修完再验。
- 通过的项：`business_terms` 只在 `order-form` 返回（`src/report.py:166-172`），其它类型为 `None`；报告页/分享页已接；scope 明写不做高低判断；独立 ToS 已能判 `user-tos`；R01 已改成规则级否定（`src/detector.py:129-139`），R14“不导出”、R15“不设上限”、R03“不可退款”已恢复命中；191 tests OK。

### P0（必须修，修完重跑这三份 fixture）

1. **续约取值反了。** `order-form-no-renew.txt:1` 标题“无自动续约”、`:16`“不自动续约”；`src/bizterms.py:14` 的 `_RENEW` 含“自动续约”，`:27` 的 `search` 先命中标题里的“自动续约”，`:31` 原样取 `group(0)` → 报告“已约定 自动续约”。`tests/test_bizterms.py:24-30` 只断言 quantity 为 false，没有断言 renewal 的值。修法：命中后看前 4 字是否有“不/无/非/取消”，有则归一成“不自动续约（已约定）”，或给字段加 `auto_renew: false`；测试必须断言 no-renew 的 renewal 值不含裸“自动续约”。
2. **数量漏报。** `order-form-no-renew.txt:8`“50 个并发用户”，但 `src/bizterms.py:12` 的 `_QTY` 要求“数量/账号/并发…”在数字前；`:27` 返回 false；`tests/test_bizterms.py:27` 反而断言 `found=False`，等于把 bug 写成预期。修法：补“数字 + 个/席/人/并发 + 用户/账号”这种数字在前的写法；测试改成 `found=True`、值含“50”。

### P1（可同批修，不单独立项）

3. **R01 还有两个边。** “双方可取消自动续约”实测仍报 R01（`_R01_NEG_CLAUSE` `src/detector.py:126` 没有“取消/不再”）；`±200` 字窗口 `:136` 会把“本订单不自动续约。附件：其他服务自动续约 12 个月。”整条压掉（实测 `[]`）。建议窗口按句号/分号/换行切，不跨句；补“取消自动续约”和“跨句肯定”两条测试。
4. **ToS 措辞不要改成“不在采购审查范围”。** 本产品仍会扫 ToS 的风险条款，`docs/01` 也把 ToS 列为两类文档之一；说“不审”会自相矛盾。建议改成：“这是对方单方条款，采购方可谈空间有限；本产品只提示风险，不出签署结论。若用于采购，请以《客户协议/MSA》与《DPA》为准。”既直白，又不把已扫出的风险说成没审。

### 回答你的两个问题

- **付款节点：不够。** 当前“价格”只取到“单价：人民币 480 元”，`order-form-sample.txt:16`“验收后 60 日内付款”没有进任何字段；`order-form-no-renew.txt:12`“上线验收后 90 日”同样丢失。付款节点是订单表的核心商务项，建议加第 5 项 `payment`（付款节点/账期），或至少在价格项下加子字段；若坚持 4 项，必须显式写“付款节点不在本表审查”，不能默认用户已看到。
- **ToS：** 不改“不在采购审查范围”；按上面第 4 条改“单方条款 + 只提示风险 + 不出签署结论 + 以 MSA/DPA 为准”。

### 复验口径

修完 `fa299c2` 后跑：no-renew 的 renewal 显示“不自动续约”、quantity 显示“50 个并发用户”；“取消自动续约”不报 R01、“不自动续约 + 附件自动续约”仍报 R01；`order-form-sample` 出现付款节点；`asana` 仍 `user-tos`、`business_terms=None`；`191+` tests、`regress 15/15`；线上报告页与分享页同源。

---

## P-03 终验（`9e7f7e8`，Reviewer，2026-12-11 14:38）

- **结论：附条件通过**。两条 P0（续约极性、数量后缀）已实测修好，付款节点、R01 同句、ToS 服务端文案、`198 tests`、`regress 15/15` 均通过；剩下 3 条是显示/边界问题，**不阻断 P-04**，建议在 P-04 同批清掉。
- 实测：`order-form-no-renew` 5/5，续约 `无自动续约 / auto_renew=False`、数量 `50 个并发用户`、付款 `上线验收后 90 日内付款`；`order-form-sample` 5/5；`order-form-renew-7d` 5/5；`asana` 仍 `user-tos` 且 `business_terms=None`；`dpa` 仍 `dpa`。R01：“取消自动续约”不报，“不自动续约 + 附件自动续约”只报附件，“正常自动续约”照报。

### 3 条待清理（P2，不阻断 P-04）

1. **ToS 新文案只改到服务端一半。** `src/verdict.py:92` 与 `src/summary.py:94` 已改成“单方条款·只提示风险”，但：
   - `web/static/js/app.js:574/587` 的 `onePagerHTML()` 仍写“灰 · 材料不足”；
   - `web/static/js/app.js:18` 的 `VERDICT.insufficient.label` 仍是“无法给出签署结论”；
   - `src/exportdoc.py:17` 的 Word 仍写“材料不足，无法判断”；
   - `src/renewal.py:106` 仍写“无法给出签署结论”。
   
   ToS 的报告页标签、一页纸、Word 首页会互相矛盾。修法：以 `rep.verdict.label` / `doc_type` 为唯一来源，或四处统一；补一条 `user-tos` 的一页纸/Word 文案断言。
2. **R01 的“不终止自动续约”被误杀。** `_R01_NEG_CLAUSE`（`src/detector.py:126`）把“终止”也算否定，实测 `detect("任何一方的，不终止自动续约的，视为续约。")` 返回 `[]`；这句是双重否定，实际是自动续约。建议去掉“终止”，或只认“终止自动续约”且前面不是“不/未”；补一条“不终止自动续约”应报 R01。
3. **`_renewal` 的否定/肯定仍全局抢。** 实测 `extract("本订单不自动续约。附件：其他服务自动续约 12 个月。")` 的 `auto_renew=False`，但同一文本 `detect` 又对附件报 R01——商务要素说“明确不自动续”，风险区说附件“自动续约”，自相矛盾。建议与 R01 一样按句判断，或分别标记“正文不续约 / 附件自动续约”；补跨句用例。

### P-04 口径

浏览器 E2E 本机起不来，接口级替代可以，但回传必须写明“浏览器未验”的缺口，不能写成“端到端已验”；P-05 充值未到前不启动付费路径。

---

## P2 复核与事故意见（Reviewer，2026-12-11 14:53）

- 对象：`812f722`；`202 tests OK`、regress 15/15、工作树干净。
- **结论：P2 三条通过；事故处理不通过，按 P0 运维问题单列。**

### P2 三条实测

| 项 | 结果 | 证据 |
|---|---|---|
| P2-1 文案单一来源 | ✅ | Word 取 `report.verdict.label`（`src/exportdoc.py:62`）；一页纸取 `v.label`（`app.js:575`）；`insufficient` 统一“未出签署结论”；ToS 显示“单方条款·只提示风险，不出签署结论”。 |
| P2-2 R01 双重否定 | ✅ | `_R01_POS_OVERRIDE` 生效；实测“不终止/未终止/不取消自动续约”均报 R01，“双方可取消自动续约”为空。 |
| P2-3 续约冲突 | ✅ | 逐句判；单句否 `False`、单句肯 `True`、正文否+附件肯 `conflict=True/auto_renew=None`；UI 显示“两处相反”。 |

**非阻断残留**：`src/summary.py` 的 headline 仍自拼“灰 · 材料不足/单方条款”，没有从 `verdict.label` 取；当前措辞不矛盾，但严格说还有第二个来源。`tests/test_label_consistency.py` 只校验前端映射与 `_VERDICT`，没有断言 ToS/DPA 的动态 label 进入 Word/一页纸。建议下一轮收口，不挡 P2。

### 事故意见（P0，不随 P2 关闭）

丢 8 条 `reviews`、根因未定，`busy_timeout` 只解决“database is locked”的等待，**不能解释也不能防止 btree malformed**。`backups/broken-final.db` 只是留档，没有恢复演练和用户告知；“已切库重启、线上复验通过”不等于事故关闭。

**单写者队列：现在不做。** 理由：

1. 队列只串行化**同一进程内**的写；`uvicorn` 若是多 worker/多进程，每个进程各一个队列，等于没串行。
2. 这次错误是 `database disk image is malformed`（btree 页损坏），不是锁竞争；队列不修文件/磁盘/异常退出导致的损坏。
3. 在数据刚丢 8 条、根因未定时改写入路径，风险大于收益。

先做三件事，复发再升级：

1. **事故记录与告知**：在 `docs/12` 写时间线（发生/发现/恢复/切库）、影响 8 条 reviews、恢复边界、备份路径；有联系方式的受影响用户要告知，没有就在页面公告；不许写“已修复”。
2. **备份/完整性**：部署前 `sqlite3 .backup` + `PRAGMA integrity_check`，启动时 `PRAGMA quick_check`，失败拒启并告警；备份保留 7 天；做一次恢复演练；备份前 `wal_checkpoint(TRUNCATE)`。
3. **根因/并发**：确认线上是单 worker 还是多 worker；多 worker 则 SQLite 方案本身不成立，评估 Postgres；记录 `DatabaseError`、磁盘 SMART、WAL 大小，观察 2 周。若复发是锁/写冲突再考虑单写者队列；若是 malformed 复发，直接迁 Postgres，不要用队列拖。

**P2 可以继续，但下一次部署前必须先做第 1、2 条；第 3 条给出结论前，不能把“库损坏”标成已解决。**

---

## P0 护栏复核与“只读降级”意见（Reviewer，2026-12-11 15:13）

- 对象：`d4754d6`（护栏）+ `1b23fd2`（状态条）；`205 tests OK`；工作树只有本回传文件的改动。
- **结论：护栏实现通过；事故记录/公告有 2 处口径错误；“自动只读降级”不建议做。**

### 通过的部分

1. 部署前 `sqlite3 .backup` + `PRAGMA integrity_check`，非 `ok` 中止；保留 7 份；代码在 `scripts/deploy_aliyun.py`。
2. 启动 `_db_health_gate()`：`quick_check` 非 `ok` 默认 `RuntimeError` 拒启；`CLAUSEGUARD_ALLOW_CORRUPT=1` 放行；`tests/test_db_health.py` 3 条用真实损坏文件，非 mock。
3. `docs/12` 已有未关闭事故记录；`web/static/app.html` 顶部公告写明“尚未确认为已修复”，localStorage 可关闭。
4. 单 worker 初判、无 I/O error、盘 21%，方向合理；观察 2 周的处置正确。

### 必须改的 2 处口径

1. **`docs/12` 自相矛盾。** 开头一句话仍写“47/55，丢 8 条”（`docs/12:1503`），影响面写“最终 49，丢 6 条”（`docs/12:1519`）。以 49/6 为准，改开头和任何引用 47/8 的位置。
2. **“护栏误伤”这个定性错了。** `docs/12:1520` 写“属于护栏误伤”，但 15:00 的 `VACUUM` 在 Page 90/91 报 `btreeInitPage error 11`，说明抢救库本身仍带坏页；启动体检拦住了它，**不是误伤，是正确拦截**。真正的错是“抢救库没验干净就切上线”。把这句话改成“护栏正确拦截；问题是抢救库未验干净，回滚到部署前备份解决”，否则会误导后续决策。

公告还有一处口径：写“14:45 起约 4 分钟”，但 14:59–15:01 还有第二次停机，且回滚到 14:59 的备份意味着 **14:45–15:01 之间新建/保存的记录都可能缺失**；“在该时段之前保存的记录”不准确。建议改成“12 月 11 日 14:45–15:01 数据库异常，期间新建或保存的部分记录可能缺失，根因未定”。

### `ALLOW_CORRUPT=1` 的实质问题

代码注释说“只做只读导出用，不要再对外提供服务”（`web/app.py:243`），但 `_db_health_gate()` 放行后 `_startup()` 继续 `_seed()`，应用正常读写；这个开关目前是**全功能放行**，不是只读。要么改成真正只读（连接 `mode=ro`、拒绝所有写路由、只绑 127.0.0.1），要么删掉“只读导出”的说法并明确它只用于本地抢救。

### 自动只读降级：不建议做

理由：
1. 合同审查的输出是**签署结论**。库损坏时继续对外服务，用户可能把缺记录/错记录当成有效结论，风险比 2 分钟不可用大。
2. 只读模式要登录/会话（写操作），必须做认证旁路或预置账号，复杂度和安全风险都高；做不干净就是“半可用”。
3. 这次 2 分钟停机的根因是**抢救库仍有坏页**，不是“拒启策略太严”。正确动作是恢复库先跑全量 `integrity_check` + `VACUUM` 验证再切，而不是把护栏降级。

替代方案（推荐）：
- 保持**拒启**；nginx/静态维护页显示“维护中 + 事故说明 + 联系方式”，不返回业务数据。
- 提供**运维 CLI**（不是 Web）：`python -m src.export --db backups/xxx.db --out dump.json`，只读打开、只导出、只允许本机；用于抢救，不面向用户。
- 抢救库切换前必须：`integrity_check` 全量 ok → `VACUUM` 成功 → 行数对账 → 再切；`quick_check` 只用于启动快速筛查，不能单独作为“可上线”依据。

**护栏可以随 P3 继续，但上面 2 处口径 + `ALLOW_CORRUPT` 的只读语义要在下次部署前修掉；事故仍未关闭。**

---

## lead 验收 · 2026-12-11 16:50（P-01 / P-02 / P-03 复验）

- 复验对象：`128cec8`；`python -m unittest discover -s tests` → **209 tests OK（1 skip：无法构造泄漏页）**；工作树干净。
- **结论：三项均通过。** 已知边界（LLM 停用、浏览器 E2E 仅接口级替代）不阻断，但引用时仍要写明。

### P-01 一页纸：通过

- 命令：`python -m unittest tests.test_summary` + 直接调用 `build(render_json(...))` 跑内置两份。
- zoom：`reject/red`，`items=5`（14.1 R01、12.3 R02、13.8 R05/R15/R16），`extra_high=1/extra_medium=4`。
- asana：`user-tos/insufficient/grey`，`items=5`，headline“灰 · 单方条款，只提示风险，以下 5 条风险供核对”，没有替用户下“能不能签”的硬结论。
- 路由：`GET /api/reviews/{rid}/summary`（`web/app.py:623`）；灯映射来自 `src/summary.py` 五码，缺定位写“未编号”（`test_missing_locator_says_unnumbered`）。
- Word：`tests/test_summary.py:122` 钉住“一页纸在‘二、条款明细’之前”；四列为定位/原文/建议改法/依据，依据含等级·层·命中信号。
- 边界：P-01 的“Word 首页第一张表”不是一页纸——T0 仍是 2×2 结论表，T1 才是一页纸；验收条本身过，但对外描述不要说“首表即一页纸”。

### P-02 DPA：通过

- `dpa-sample`：`doc_type=dpa`；标题“数据处理附录（DPA）”；`verdict=reject`（3 条高风险按条数判，D-6 缺失再加 1 条 completeness advice）；清单 5/6，`D-6 安全事件通知时限` 为 `missing`，其余 5 项 `present`。
- 告警已改为“已按数据条款清单审查；价格、续期、SLA 等商务条款……请另行审查《客户协议/MSA》”，不再说“请补充 DPA”。
- 代码：`src/verdict.py:95-102` 的 dpa 分支把 `pass→caution`，不会出现“风险较低”；`src/report.py:146-148` 对 dpa 走六项清单；非 dpa 仍只有一条 `not_applicable`。
- 非阻断：清单项在 JSON 里是名称（子处理者变更/跨境/训练/删除返还/审计/安全事件），没有显式 `D-1..D-6` 编号；若验收要求编号显示，补一列即可，不影响判定。
- 非阻断：DPA 的 advice 末尾仍带“解除权单向/金额大小写不一致”的通用完整性措辞，对 DPA 略泛；建议下一轮按 doc_type 收窄，不挡 P-02。

### P-03 订单表：通过

- 三份 fixture 实测（`render_json`）：
  - `order-form-sample`：`negotiate`，5 项商务要素（单价 480 元 / 200 个 / 12 个月 / 自动续约 / 验收后 60 日付款），只报是否约定，无“偏高/偏低”。
  - `order-form-no-renew`：`negotiate`；续约 `auto_renew=false`、原文“无自动续约”；数量“50 个并发用户”；`R01=[]`。
  - `order-form-renew-7d`：`negotiate`；续约“自动续约（30 日前）”；付款“收到发票后 45 日”。
- 三份均不出 `pass`（`src/verdict.py:114` 把 pass 压成 caution）；advice 均含“主协议请另行审查”；验收/送达/解除权不判 missing。
- R01：“无自动续约”不报；“双方可取消自动续约”实测 `detect=[]`，与“取消自动续约”语义一致，不误报。
- ToS：`asana` 为 `user-tos`，label“单方条款·只提示风险，不出签署结论”；一页纸/Word 都取该 label（`812f722` 已验）。
- 非阻断：`order-form-sample` 仍报 1 条高风险（R01 自动续约），这是真风险，不是商务项误报；headline“1 条先改”与之一致。

### 已知边界（引用时必须带）

- 精修档仍关闭（`CLAUSEGUARD_LLM_OFF=1`），假阴性率未测；本结论只覆盖规则档。
- 浏览器级 E2E 仍只有接口级替代；没有真实用户验证、无付费验证。
- 生产库事故仍在 24 小时观察期，未关闭；三项功能复验不等于事故关闭。
