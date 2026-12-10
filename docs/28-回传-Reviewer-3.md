# 28 - 回传 - Reviewer-3（E19–E25 事实复核）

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
