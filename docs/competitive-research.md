# 竞品调研：合同审查产品的交互与功能共识

> 调研时间：2026-12。方法：逐一试用/阅读公开材料，交叉核实。结论服务于 ClauseGuard 的产品改进方向。

## 一、逐家记录

### goHeather（美国，Word 内嵌 redline 方向）

配置四件套先行：**立场（我方/对方）→ 管辖地 → 审查深度（4 级）→ 全审或只审改动**。这一步决定了后面所有判断的视角，是"谁在读这份合同"的显式声明。

结果页范式：Findings 按高/中/低排序编号（R-01…），每条固定四段式：
1. 条款号 + 页码 + 原文引用
2. 大白话解释（这条实际意味着什么）
3. **市场基准**（如 "Market standard is 12 months"，让"高风险"有外部参照）
4. 建议改法（可直接采纳的替换文本）

交互：逐条 Flag / Dismiss / Apply redline，或开自动模式一键处理全部；处理后生成 Word 内嵌 tracked changes；最后 **Finalize 出谈判信**——"Today 原文 vs We propose 对照"邮件体，直接发给供应商。

Playbook 闭环：上传旧合同自动提炼规则 → 人工 Approve → 后续 finding 一键沉淀为自定义规则。对方回稿后做 **Round diff**，标出 "Shifts risk" 的条款。

### PDFnoted（轻量免费方向）

拖拽 ≤8MB 免注册即审 → 结果条目**点击跳回原文页定位** → 三栏布局：左原文 + 中批注 + 右风险列表。SaaS 采购审查固定 7 维度（服务范围 / SLA / 责任上限 / 费用与续费 / 数据权属 / 安全合规 / 退出）。带法条依据。免费 3 次/天，Pro ¥29/月。

### Spendflo（采购视角最贴近）

AI 先索引全文（vendor / 金额 / 日期 / owner 均可搜索）→ deviation 按严重度分级，风险分直观（82 → 谈判后 24）→ **我方立场 vs 供应商立场并排对照**（term / liability / renewal 置顶）→ one-click apply → Ask Flo 对话式改条款（给 exact change + why）→ 续约前 60-90 天自动开工单。

### LegalOn

135+ 律师预制 playbook；one-click redline；区分 first-party paper（我方文本）与 third-party paper（对方文本，风险更高）；支持 28+ 语言；**可溯源核验**（每个结论可点开验证）。

### LawGeex

三级输出：Level I 报告卡 → Level II 建议替换语言 → Level III 自动 redline。先建 digital playbook（standard + fallback 两档），审查时按 playbook 判定。

### Ironclad

编辑器内右键 Rewrite with Input / Accept / Reject / Comment；Prompt library；Word add-in 内闭环；playbook + precedent（先例选择器）。

### Spellbook（Word 插件）

Comprehensive Review 全文审；surgical redlines（外科手术式精准修订）；学习用户偏好；Compare to Market（与市场基准对比）。

### CoCounsel（Casetext/Thomson Reuters）

对话式 → 逐步规划展示工作路径（可介入）→ 输出附引证（可点开核验）。

### 国内产品

- 幂律智能 MeCheck：官网访问超时，未能核实，不展开。横评文章称其"企业内控批量初审/黑白名单规则扫描"方向。
- 智律云（gaval.autopilot.law）：通用法律 AI Agent，首页即"你想完成什么"任务框 + 8 个场景 chips（公司商事/知产/不良资产/合规审查/诉讼支持/合同生成/法律演示/数据分析），子模块是 Slides/Data/Docs/Research/Images——**本质是通用 AI Worker 换了法律皮肤**，合同审查只是其中一个 prompt 场景，无垂直 playbook、无采购视角配置。授权/定价未公开核实（一说 ¥1,980/年）。
- 得理法搜：检索基因（法条+案例强关联）延伸出合同审查，横评文章自评"以搜代审"、缺工作流交互。可借鉴点：**条款背后的法条与判例引用**（溯源方向），对应我们的"结论可核验"。
- 横评信源注意：头条那篇《2026合同审查AI工具5款产品评测，AlphaGPT各个维度夺冠》（陕西法制网）**是 AlphaGPT 的软文**——第一名永远是发稿方。横评可用的是"各家被承认的定位"（MeCheck=批量初审、法天使=模板补漏、得理=检索延伸），不可用的是其排名结论。

## 二、跨产品共识（7 条）

1. **审查前配置四件套**：立场 / 管辖地 / 深度 / playbook。没有这一步，"审查"是没锚点的。
2. **结果页范式**：风险总览 + H/M/L 排序 Findings + 每条四段式（原文引用 → 解释 → 市场基准 → 建议改法）。
3. **逐条三态**：Accept / Reject / Flag + 一键 auto-apply。
4. **输出进 Word tracked changes**，不是另开一个网页。
5. **Market data 背书**：风险判断要给外部参照，不只是内部打分。
6. **对方回稿 Round diff**：谈判是回合制的，工具要能比对两轮文本。
7. **谈判信/邮件直出**：审查的终点是"发出去的东西"，不是一份内部报告。

## 三、对 ClauseGuard 的 Top 5 改进建议

| # | 建议 | 现状差距 | 优先级 |
|---|------|----------|--------|
| 1 | 采购方立场预配置向导 | ✅ 已实现三步向导：立场卡（固定买方立场并说明原因）+ 三档审查深度；**缺"管辖地"配置** | 中（剩管辖地） |
| 2 | Findings 四段式卡片（条款锚点+原文+解释+市场基准+redline 建议） | 有原文+改法建议，**缺"市场基准"与可直接采纳的替换文本** | 高 |
| 3 | 逐条三态（接受改法 / 标为误报 / 挂起待法务） | ✅ 已实现 `open/accepted/flagged/dismissed`，误报自动写 badcase | 已完成 |
| 4 | Playbook 闭环（沉淀谈判结论为规则偏好） | 无 | 中 |
| 5 | 导出闭环（Word 报告已有 + 谈判邮件 + 回稿 diff） | ✅ 有 Word 报告与谈判邮件初稿；**无回稿 diff** | 中（剩 diff） |

## 四、ClauseGuard 与竞品的定位差异

竞品普遍是"法律科技大厂服务企业法务部"或"Word 插件服务律师"。ClauseGuard 卡的位是**采购/业务人员自己动手**：
- 规则库公开可读（每条带判断问题与理想条款），产品逻辑透明；
- 文档不全时明说"材料不足"，不硬判——**这条是根据我们自己的闸门设计做的推断，未逐家验证"竞品会不会硬判"** [推断]；
- 规则层零成本确定性输出 + 模型只做复核，成本结构与"全量推理"竞品不同；
- 金标评测与 Badcase 记录公开在产品里，"说自己准不算数"。

> **2026-12-09 补正**：上述"卡位"在核验后有变化，见文末「五、核验补正」。
> 结论是"采购方视角"并非空白，e签宝 / 契约锁 / 泛微 / WPS 均已覆盖部分场景。

## 五、核验补正（2026-12-09）

> 起因：另一份《链路验证报告》主张"审完自动建台账"是差异化。我逐条复核后重做了这一节。

### 5.1 国内三家的台账能力（[原文]，均可在官网/帮助页核实）

| 产品 | 能力 | 链接 |
|---|---|---|
| e签宝 | 智能台账：模板控件 + AI 要素提取（含纸质件），提醒天数可配（站内信/短信/邮件），进审批流 | https://help.esign.cn/h5/detail?id=si03iqzsd4rcsl14&nameSpace=cs3-dept%2Fexboae |
| 契约锁 | OCR + NLP 结构化台账 | https://www.qiyuesuo.com/znht/detail/3456980570494738510 |
| 泛微·今承达 | 上传合同一键生成台账 | https://www.jincenda.com/ai.html |
| WPS 365 | 采购/销售/HR 非法律人员合同审查 | https://365.wps.cn/content/9b239480d50045ac804daa13f314bbe9.html |

### 5.2 海外

- **Ironclad 已有 `Renewal Opt-Out Notice Date` / `Days to Opt Out`**，默认提前 7/30 天提醒、逾期可自定义：
  https://support.ironcladapp.com/en-us/articles/18171060-vendor-renewals-view-on-the-dashboard
- LinkSquares 追踪关键日期与通知期，但页面未写算法：https://linksquares.com/contract-intelligence/contract-renewal-management-software/
- Sirion 1200+ 元数据字段 + 抽取 Agent + 人工复核：https://www.sirion.ai/platform/store/contract-data-extraction/
- Zylo 是续约日历/资产盘点，无义务模块：https://zylo.com/solutions/renewal-savings

### 5.3 由此推翻的三个旧判断

1. **"竞品只有法务端"** → 错。国内三家与 WPS 都在往采购/业务侧走。
2. **"没人做提醒/台账"** → 错。三家都做了，提醒天数都可配。
3. **"通知期截止日（到期日 − 通知期）是空白"** → 部分错。Ironclad 已经有这个字段；
   国内三家没有，但实测 9 份合同只有 1 份存在真正的续约通知期，"没必要做"多于"没人想到"。
   详见 `docs/11` 第 11.1 节（含样本偏差说明）。

### 5.4 剩下的真差异（三条，均未验证价值）

1. 规则库公开可读：每条给判断问题 + 理想条款，用户能看懂"为什么报你"。
2. 材料不全时明说 insufficient，不硬出结论。
3. 两段式成本：规则 约 25–35 ms 兜召回 + 模型只删误报，单份约 ¥0.01。
