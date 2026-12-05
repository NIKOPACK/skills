# 完整示例：给一个订阅制 SaaS 建文档树

一个真实规模的走查：Node monorepo，3 个包，约 20 个模块。
重点看**功能怎么从大到小逐级确认**，以及**单一原则怎么在写的过程中被强制**。

---

## SURVEY

**从入口点开始**，不是从目录开始：路由表（`apps/api/src/routes.ts`）、CLI 注册、
定时任务清单。每个入口 = 一个外部能感知的能力。

```
apps/web/      Next.js 前端
apps/api/      Express API
packages/core/ 领域逻辑，两端共用
```

`apps/api/src/` 下：`auth/`（session.ts, token.ts, acl.ts）、`billing/`（subscription.ts,
invoice.ts, webhook.ts）、`search/`（index.ts, query.ts）、`http/`（middleware.ts, errors.ts）。
**目录是线索，不是依据**——最终按功能切，届时 `code:` 会跨目录，正常。

`README.md` 有一节 "Auth" 写了 session 的过期策略，与代码不符（代码是绝对时间，
文档写的 TTL）。**不管它**——树只对自己负责，不去改 README（见 SKILL.md「边界」）。
树按代码写，两边重复了就重复着。

写进 `_plan.md` 的 `## Survey` 表，20 行。详细笔记落 `_notes/survey.md`。

---

## PLAN 第 1 级 —— 拆大功能，停下来问

选轴：monorepo → **服务轴**？还是 **领域轴**？

`apps/web` 和 `apps/api` 确实是两个部署单元，但 `packages/core` 被两边共用——
服务轴会让 core 无处安放。改用混合：先服务轴，core 作为一个平级分支（它是被共享的，
按 `layer-rules.md` 的"共享的东西不归给任一服务，提为独立兄弟"）。

给用户看——**注意用的是业务语言，不是包名**：

```
【第 1 级】上一级功能：一个订阅制 SaaS（用户订阅套餐、按量计费、可搜索自己的数据）

我把它分成 4 块（切分轴：service + 一个 shared 兄弟）：

| # | 功能 | 它负责什么 | 代码落点 |
|---|---|---|---|
| 1 | 网页应用 | 用户在浏览器里看到和操作的一切 | apps/web/ |
| 2 | 后端服务 | 处理请求、算钱、存数据 | apps/api/ |
| 3 | 共用领域逻辑 | 前后端都要用的规则（价格计算、校验） | packages/core/ |
| 4 | 运维 | 部署、监控、排障 | infra/ |

覆盖检查：这 4 块之和 = 整个产品？是

我拿不准的：
1. 「运维」和前 3 块不是一个维度（它是流程，不是功能块）。
   我倾向留着它作平级分支，只写流程、引用其它块，不复述细节。
   或者你也可以说这轮先不做。哪种？

确认后我拆第 2 级；这一级下面每块的子功能暂不展开。
```

用户回复："运维先不做，其它 OK。" → 记进 `## Log`，ops 标 `skipped`。

**这一轮往返值多少**：如果轴选错（比如按领域切，把 web 的表单校验和 api 的校验
混进同一个"校验"分支），下面十几个叶子全要重写。

---

## PLAN 第 2 级（后端服务）—— 再停一次

轴：**领域**。用户已经确认了第 1 级，现在只拆「后端服务」这一块。

```
【第 2 级】上一级功能：后端服务 —— 处理请求、算钱、存数据

我把它分成 4 块（切分轴：domain）：

| # | 功能 | 它负责什么 | 代码落点 |
|---|---|---|---|
| 1 | 认证 | 登录、会话、判定谁能访问什么 | apps/api/src/auth/ |
| 2 | 计费 | 订阅、发票、支付回调 | apps/api/src/billing/ |
| 3 | 搜索 | 建索引、执行查询 | apps/api/src/search/ |
| 4 | 请求管线 | 所有请求都要过的中间件与错误处理 | apps/api/src/http/ |

覆盖检查：这 4 块之和 = 后端服务？
  否 —— `apps/api/src/legacy_cookie.ts` 不属于任何一块，也找不到调用方

我拿不准的：
1. legacy_cookie.ts 看着是遗留实现、无人调用。我倾向当废弃代码，不写文档，
   在 _plan.md 记一条待清理。还是它其实还在用？

确认后我拆第 3 级（每块的具体能力）。
```

用户："是废弃的。" → 记进 `## Log`。

注意这条：**在写任何一页之前就发现了一块无主代码**。这是功能分解相对随手写文档的直接收益。

---

## PLAN 第 3 级（认证）—— 到叶子了，表格换成能力句

```
【叶子级】上一级功能：认证 —— 登录、会话、判定谁能访问什么

| # | 能力句（动词+宾语，不含"和"） | 代码落点 |
|---|---|---|
| 1 | 签发并校验用户会话 | src/auth/session.ts, src/auth/store.ts |
| 2 | 签名并验签访问令牌 | src/auth/token.ts |
| 3 | 判定资源访问权限 | src/auth/acl.ts |

逐行自查：有"和"吗？没有。相邻会总是一起改吗？
  session 与 token：换存储介质 vs 换签名算法 —— 不同理由，拆开 ✓

我拿不准的：
1. acl 目前只被 session 调用，按规则（只被一处用的不配单独一页）该并进 session。
   但如果你们打算接外部权限系统让它独立演进，它该单独成页。哪种？
```

用户："acl 以后要接 OPA，单独成页。" → 三个叶子成立，记进 `## Log`。

**这就是"拿不准就问"的价值**：规则给出的答案（并进 session）是错的，
因为规则不知道团队的演进计划。猜错的话，接 OPA 时整页要重写。

---

## WRITE —— 自底向上，一个子树一个 agent

中档项目（20 模块）按 `efficiency.md` 定档：**每个子树 1 个写 agent**，不按页数派。
`api/auth` 是一个子树（分支页 + 三片叶子），一个 agent 先读 `src/auth/` 的代码，
顺序写 `session.md`、`token.md`、`acl.md`，再写分支页 `auth/index.md`——它全程知道
兄弟页在写什么，"签名归 token"这种归属在 agent 内部就消解了，不会出现两页都展开写。

它返回一个 contract **数组**，每页一个对象：

```json
[
  {
    "id": "api/auth/session",
    "status": "done",
    "owns": ["auth.session"],
    "refs": ["api/auth/token"],
    "summary": "签发与校验会话，Redis 存储，绝对过期时间",
    "overlaps": [],
    "unverified": ["并发刷新时无锁，未确认是否为 bug"],
    "confidence": "high"
  },
  {
    "id": "api/auth/token",
    "status": "done",
    "owns": ["auth.token"],
    "refs": ["api/auth/session", "api/auth/acl"],
    "summary": "签名并验签访问令牌，RS256",
    "overlaps": [],
    "confidence": "high"
  }
]
```

（数组末尾还附一个看门狗进度对象 `{"completed_pages": [...]}`，供主 agent 排查卡死用，
这里略。）

相邻叶子同 agent 写，`overlaps` 基本归零——规则从「两页事后裁决」变成「一页内部就遵守」。

`unverified` 那条不丢：写进 `_plan.md` 的 `## Unverified`，root 完成时告诉用户
"并发刷新可能有竞态，文档里标了未确认"。

同一个 agent 接着写 `api/auth/index.md`（分支页）。它用刚写的三页的 `summary`
直接填导航表——不必自己编，也就不会编出与叶子不符的话。分支页的正文只写协作时序：

```
登录 → session.create → token.sign → 写 cookie
请求 → middleware → token.verify → session.load
```

这条链在任何一个叶子里都看不见——这就是分支层存在的理由。

trunk 由主 agent 写——它手上已有各分支返回的 `summary`，直接填导航表。

---

## VERIFY

```bash
$ python3 scripts/docs_registry.py .tree-docs --check
pages: 14   modules owned: 11
leaves: 11   verified: 9   human-accepted: 0
  WARN  shape: [api/billing/webhook] links to 'api/http/errors' but refs does not list it
  FAIL  coverage: module 'billing.invoice' in Survey has no owning page
  FAIL  links: [api/billing/index] dead link -> invoice.md
```

`invoice` 那个叶子漏派了。补写一页，重跑，通过。

再人工过一遍单一原则（脚本查不了的那条）：

```bash
$ grep -rn "绝对过期" .tree-docs/
.tree-docs/api/auth/session.md:41
.tree-docs/index.md:88
```

trunk 里那句展开解释了过期策略——违反单一原则。改成一行摘要 + 链接。

---

## ACCEPT —— 这一步不能省

`--check` 全绿只说明**结构**对。11 个叶子里可能有 3 个把边界情况编错了，
结构校验一个也查不出来。所以：

```bash
$ python3 scripts/docs_accept.py .tree-docs --list --pending
PAGE                           LAYER   STATUS    ACCEPTED      BY / AT
api/auth/session               leaf    verified  none
api/auth/token                 leaf    verified  none
...
api/auth                       branch  written   none
index                          trunk   written   none

11 leaf page(s) awaiting human acceptance.
```

（分支页与主干页也会列出；末尾那个计数只数叶子。）

**不要把 11 页一次推给用户**——他会全签，账本就废了。挑 3 页，说明为什么这几页值得先看：

> 这三页建议你先过：
> - `api/auth/session` — 核心域，且我标了一条 unverified（并发刷新无锁，看不出是不是 bug）
> - `api/billing/webhook` — 支付回调，写错代价最高
> - `api/http/errors` — 全项目都依赖它的约定
>
> 验收：`! python3 scripts/docs_accept.py .tree-docs api/auth/session --by niko`

用户验收后：

```bash
$ python3 scripts/docs_query.py .tree-docs show api/auth/session | head -1
[✓] status: verified | human-accepted by niko on 2026-08-03
```

**一周后有人改了 session.ts，agent 同步更新了文档**：

```bash
$ python3 scripts/docs_query.py .tree-docs show api/auth/session | head -1
[!] status: verified | ACCEPTED THEN EDITED — niko signed off on 2026-08-03, page changed since; treat as unverified
```

签字自动失效了，agent 改不掉这一点。它该做的是主动告诉用户：
"我更新了 session 文档，你之前的验收已失效，改动是 `--diff` 里这些，要不要重新过一遍。"

---

## 日常检索

树建成后，agent 的入口只有一个命令：

```bash
$ python3 scripts/docs_query.py .tree-docs owner apps/api/src/auth/session.ts
.tree-docs/api/auth/session.md
[✓] status: verified | human-accepted by niko on 2026-08-03
```

**唯一答案，且带着可不可信。** 这就是整个 skill 想买到的东西。

概念检索同理，叶子优先：

```bash
$ python3 scripts/docs_query.py .tree-docs find "会话过期"
✓ api/auth/session          leaf     会话过期用绝对时间，不是 TTL。签名见 [token](token.md)。
· api/auth                  branch   - [session](session.md) — 签发与校验会话

legend: ✓ human-accepted   ! accepted-then-edited   · unreviewed
read the top leaf hit — it is the definition; the rest only link to it
```

排第一的叶子就是定义处；分支那条只是提到过。

---

## 结果

```
.tree-docs/
├── index.md                    trunk
├── _plan.md  _registry.json  _notes/
├── web/index.md + 4 leaves
├── api/
│   ├── index.md
│   ├── auth/{index,session,token,acl}.md
│   ├── billing/{index,subscription,invoice,webhook}.md
│   ├── search/{index,indexer,query}.md
│   └── http/{index,middleware,errors}.md
└── core/index.md + 3 leaves
```

深度 3，符合上限。改 `session.ts` 时：

```bash
$ python3 scripts/docs_query.py .tree-docs owner apps/api/src/auth/session.ts
.tree-docs/api/auth/session.md
[✓] status: verified | human-accepted by niko on 2026-08-03
```

**唯一答案，且带着可不可信。**
