# 05 · Web 产品实现（v1.0）

> 这份文档回答三个问题：产品有哪些页面、每个页面为什么这样设计、代码是怎么接起来的。
> 想看「怎么演示」翻 [08 五分钟演示脚本](08-五分钟演示脚本.md)；想看「产品怎么定义」翻
> [07 产品说明书](07-产品说明书.md)。

---

## 1. 技术选型（以及为什么不选另一条路）

| 选择 | 备选 | 为什么选它 |
|---|---|---|
| FastAPI + Jinja-free 静态页 | Next.js / Vue SPA | 零构建、单命令启动、可离线、可私有化；面试时能在一台陌生电脑上跑起来 |
| 原生 SQLite | PostgreSQL | 单文件、无服务依赖，`data/clauseguard.db` 直接拷走就是完整数据 |
| 手写 CSS（约 500 行变量 + 组件） | Tailwind / 组件库 | 演示时不会因为 CDN 挂了变白屏；样式即设计说明 |
| 原生 JS（hash 路由，约 750 行） | React | 应用内只有 6 个页面（清单/新建/报告/规则库/评测/设置，另有落地页与登录页），路由和渲染逻辑一眼能读完 |
| 模型只做复核 | 模型直接给结论 | 结论必须可回溯到规则与原文（见 docs/07 第 4.3 节） |

一条硬约束：**任何页面在断网、无模型 Key 的情况下都要能打开**，最差退回关键词模式。
这是「可演示」的底线。

## 2. 页面结构与信息层级

```
/                     落地页：定位 → 一句话价值 → 指标条 → 能力 → 四步 → 旅程边界 → 对比表 → 定价
/login                登录 / 注册（右侧表单，左侧品牌；演示账号一键进入）
/app                  应用外壳：侧边栏 + topbar + 视图容器
/share/:token         只读分享页：无侧栏、无写操作，只留报告与「导出 PDF」
  #/dashboard         工作台：4 个统计卡 + 最近审查表 + 样例快试
  #/new               新建审查：拖拽区 + 样例 chip + 精修开关
  #/review/:id        审查报告：结论卡 / 分层条 / 必谈清单 / 三 tab
  #/rules             规则库：4 层 × 18 条，判断问题 + 理想条款
  #/eval              评测与 Badcase：指标卡 + 逐份结果 + 错例表
  #/settings          设置：账号、引擎状态
```

### 2.1 为什么先做报告页、后做工作台

报告页是产品的全部价值所在；工作台只是「让用户第二次回来」。所以开发顺序是：
报告页 → 新建页 → 工作台 → 规则库 → 评测页。落地页最后做，因为它的卖点全部来自前几页。

### 2.2 报告页的信息顺序（从「结论」到「证据」）

1. **结论卡**（黑底大字号）：四档结论 + 风险分；一眼能拍板
2. **上一版对比**（同 title 有旧审查时才出现）：风险分与高/中/低变化，以及这一版不再命中的条款
3. **分层条**：L1–L4 各自的高/中/低分布，看到风险结构而不是一个数字
4. **必谈清单**：8 条与钱/数据直接相关的规则，按严重度排序，可直接当谈判议程
5. **条款明细**：按严重度分组，每条带原文片段、信号词、建议
6. **精修对比**：关键词初筛 / 模型删除 / 模型保留 三列，解释模型做了什么
7. **原文**：全文可检索，用于核对

这个顺序对应采购负责人的真实阅读习惯：先看能不能签，再看谈什么，最后才看细节。

### 2.3 关键状态设计

| 状态 | 表现 | 为什么 |
|---|---|---|
| 合同状态机 | 待处理 → 谈判中 → 已签署；已签署后按钮消失 | 让合同有终点，而不是永远停在半路 |
| 只读分享 | `/share/:token` 可看可打印，但不能改状态、不能导出 Word | 发给供应商/老板时不能把内部工作台一起交出去 |
| 模型不可用 | 顶部「关键词模式」+ 报告标注未精修 | 降级要显性，不能让用户以为模型看过了 |
| 文档类型不匹配 | 结论直接变成「无法给出签署结论」 | 拿 ToS 谈「能不能签」是产品级错误 |
| 审查中 | 分阶段进度：规则层 1 秒 / 精修约 20 秒 | 20 秒的等待需要一个解释 |
| 空状态 | 工作台引导「用样例快速试一下」 | 新用户没有合同，样例是唯一入口 |

## 3. 代码结构

```
web/
  app.py                 FastAPI：页面路由 + JSON API + 落库（约 550 行）
  static/landing.html    落地页
  static/login.html      登录/注册
  static/app.html        应用外壳
  static/js/app.js       hash 路由 + 各页渲染 + API 封装
  static/css/app.css     设计系统（变量 / 组件 / 响应式）
src/
  store.py               SQLite：users / sessions / reviews / review_items / badcases
  auth.py                PBKDF2 口令 + Cookie 会话
  exportdoc.py           python-docx 报告导出
  rules.py + rule_text.py 18 条规则与判断问题/理想条款
  detector.py            关键词候选召回
  llm.py                 DeepSeek 精修（保留/删除/定位）
  verdict.py             结论与风险分
  doc_type.py            文档类型闸门
```

### 3.1 数据模型

| 表 | 关键字段 | 说明 |
|---|---|---|
| `users` | id, email, password_hash, name, company, role | PBKDF2 存储，不存明文 |
| `sessions` | token, user_id, expires_at | 服务端会话，Cookie 只存 token |
| `reviews` | id, user_id, title, doc_type, verdict, risk_score, high/mid/low, mode, elapsed_ms, report(JSON) | 报告整份存 JSON，便于回溯 |
| `review_items` | review_id, rule_id, severity, quote, kept | 条款级明细，支持后续统计 |
| `badcases` | review_id, rule_id, kind(miss/fp), note | 用户标注的错例 |

### 3.2 API 一览

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/reviews` | 提交审查（sample_id / text / file） |
| GET | `/api/reviews` `/{id}` | 列表 / 详情 |
| DELETE | `/api/reviews/{id}` | 删除 |
| GET | `/api/reviews/{id}/export.docx` | Word 报告 |
| PUT | `/api/reviews/{id}/status` | 合同状态推进（open → negotiating → signed） |
| POST | `/api/reviews/{id}/share` | 签发只读分享 token（`secrets.token_urlsafe(24)`） |
| GET | `/api/share/{token}` | 公开只读报告数据 |
| GET | `/api/reviews/{id}/compare` | 同 title 上一版对比（无上一版时 available=False） |
| POST/GET | `/api/badcases` | 错例回写 / 列表 |
| GET | `/api/rules` | 规则库（含判断问题与理想条款） |
| GET | `/api/eval` | 评测指标（兼容两种报告格式） |
| GET | `/api/me` `/api/health` | 账号与引擎状态 |

## 4. 设计系统

| Token | 值 | 用途 |
|---|---|---|
| `--ink` | `#12171C` | 主文字、结论卡底 |
| `--paper` | `#F4F5F3` | 页面底色（暖白，不像 SaaS 模板那样冷） |
| `--brand` | `#0E2A3F` | 主品牌色（深海军蓝，采购/合规语境） |
| `--accent` | `#A96B2C` | 强调色（赭石，用于"建议/注意"） |
| `--high / --mid / --low` | `#A32B21 / #9A6516 / #3F6B4A` | 三级风险，色相区分且都压暗，避免报警器观感 |
| 标题字体 | Songti SC / Noto Serif | 衬线标题制造"文件感"，与正文形成层级 |

组件：`btn`（primary/ghost/lg）、`tag`（high/mid/low/brand/ok）、`card`、`panel`、
`stat`、`table`、`chip`、`item`、`modal`、`toast`、`spinner`、`empty`、`layerbar`。

响应式断点 960px：侧边栏收起为顶栏菜单，表格横向滚动。

## 5. 与引擎的接法

```
POST /api/reviews
  → extract_text（docx/pdf/txt）或直接 text
  → classify()  文档类型
  → detect()    关键词候选
  → refine_detailed()  模型复核（可选；失败自动降级）
  → summarize() 结论 + 风险分 + 必谈 + 分层
  → render_json 报告
  → save_review 落库（整份 JSON + 条款明细）
  → 返回 review_id，前端跳 #/review/:id
```

耗时构成（样例合同 8 万字符）：解析 <100 ms、规则约 25–35 ms、模型精修 18–25 s。
这也是为什么新建页把「精修」做成了可关闭的开关：赶时间时 1 秒出结果，重要合同再等 20 秒。

## 6. 演示路径（与 docs/08 对应）

1. 落地页 → 点「用演示账号看看」→ 自动登录进工作台
2. 工作台 → 最近审查里点「Microsoft 服务协议」→ 报告页
3. 报告页 → 讲结论卡 → 分层条 → 必谈清单 → 点一条看原文 → 切「精修对比」
4. 导出 Word → 打开给面试官看报告长什么样
5. 规则库 → 讲 18 条规则怎么来的、判断问题与理想条款
6. 评测页 → 讲精确率/召回率权衡与 Badcase 闭环

## 7. 上线形态

- **本机演示**：`python -m uvicorn web.app:app --port 8011`，浏览器打开 `127.0.0.1:8011`
- **公网演示**：部署脚本 `scripts/deploy_aliyun.py`（阿里云 + systemd + Nginx），
  开启 `CLAUSEGUARD_PUBLIC=1` 后有每日调用上限与只读保护
- **私有化**：无外网依赖即可运行，模型可换成本地推理服务（改 `src/llm.py` 的 base_url）

## 8. 已知取舍

- 单进程 + SQLite：够用且好部署，但并发写会锁库；真上量要换 Postgres。
- 无团队协作/审批流：个人作品不铺企业功能，但在 07 里写清了企业版需要什么。
- 精修 20 秒：可以流式返回，但实现复杂度高，当前用「分阶段进度」缓解等待焦虑。
