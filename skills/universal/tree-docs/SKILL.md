---
name: tree-docs
description: "Build, query, and maintain a project documentation tree with strict single-source ownership. Use when asked to write/organize/refactor project docs, create a wiki or knowledge base for a codebase, document an architecture, fix duplicated or drifting docs, look up which doc page covers a file or concept, or track which docs a human has actually signed off on. Structure: one trunk (overview) → branch layers (progressively narrower) → leaves (exactly one module each). Every module is defined in exactly one page; every other mention is a reference link, so the canonical page is always the fresh one. Each leaf carries both a completion status and a separate human-acceptance record bound to a content hash, so an agent cannot fake sign-off. Ships query commands (owner/find/show/path/tree) so agents retrieve the one right page instead of globbing. Confirms each layer with the user before writing it. Keywords: documentation tree, docs structure, project wiki, knowledge base, single source of truth, deduplicate docs, architecture docs, module docs, doc search, doc lookup, sign-off, review status, llmwiki, 文档树, 文档结构, 建文档, 项目文档, 知识库, 单一事实来源, 文档去重, 文档检索, 人工验收, 验收状态."
---

# Tree Docs — 单一事实来源的项目文档树

文档腐烂的根因只有一个：**同一件事写在多个地方**。改了 A 处忘了 B 处，读者不知道信哪个，
于是所有文档一起变得不可信。

这个 skill 把文档组织成一棵树，并强制一条铁律：

> **每个模块只在一个页面被定义。其它任何地方提到它，只能是引用链接。**

于是"改了忘了同步"在结构上不可能发生——因为压根没有第二处可改。

## 何时用

- "给这个项目写文档 / 建 wiki / 建知识库"
- "文档乱了/重复了/过期了，重新组织一下"
- 需要一份 AI agent 能按需导航、而不是一次性读完的文档
- 项目有多模块/多服务/多层，一个 README 已经装不下

**不要用**：单个 API 的说明、一段 how-to、README 里加一节。那些直接写。

## 边界：这棵树只对自己负责

**单一原则只在 `.tree-docs/` 内部生效。树外的文档一概不管。**

README、CHANGELOG、ADR、API 参考、代码注释、wiki、Notion——**不迁移、不删除、不改写、不去
"统一"它们**。树只保证一件事：**树内部每个模块恰好一处定义**。

- 已有文档与树内容重复 → **不管**。那是它们的事，不是树的失败
- 已有文档与树矛盾 → 树按代码写。**不要去改那份文档**，最多在 `_plan.md` 记一行
- 用户明确要求"把 README 的架构段迁进来" → 才迁，且**只在他说了之后**

为什么这么定：一旦树开始管理外部文档，它就必须知道那些文档的状态、格式、谁在维护、
是否可改——这些它一概不知道。**边界收紧到"只管自己"，是这个 skill 能给出承诺的前提。**

唯一的例外是**入口**：可以建议用户在 CLAUDE.md / README 里加一行指向 `.tree-docs/index.md`
（一行链接，不是复述内容）。建议，不是自动去改。

## 树的形状

**这是一棵功能分解树**——不是目录树，也不是文件树。

```
主干 TRUNK   .tree-docs/index.md            ← 整个项目能做什么。有且仅有一个
  └─ 分支 BRANCH  .tree-docs/<域>/index.md    ← 一块大功能。可有多级，每级功能颗粒更小
       └─ 叶子 LEAF  .tree-docs/<域>/<模块>.md ← 一个单一能力。最细，是它的唯一定义处
```

功能颗粒逐级变小：

```
整个项目          →  订阅制 SaaS
  └─ 大功能       →  计费
       └─ 子功能  →  订阅管理
            └─ 能力 →  变更订阅套餐并按比例计费    ← 叶子
```

三条不变量，任何时候都成立：

1. **主干唯一** —— 有且只有一个 trunk 页
2. **叶子单能力** —— 一个叶子页 = 一个能力，不多不少（判定见 `references/splitting-rules.md`）
3. **越深越细，越深越窄** —— 覆盖范围单调收窄，细节密度单调上升

分支级可以有 1 级，也可以有 3 级，按项目规模定。深度上限 4 级（trunk=0）。

## 核心循环

```
SURVEY               ← 先定档：小→主 agent 内联扫；中→3 视角并发；大→5 视角并发
  └─ PLAN(一级)      ← 主 agent 自己拆（有清单+业务语言）；边界拿不准才派只读 agent 核实
       ├─ 确认       ← 交给用户点头            ← 每一级都要停
       └─ 拆下一级   ← 点头后才往下，直到叶子（单一能力）
            └─ WRITE ← 一个子树一个 agent，顺序写「该子树叶子→分支页」；trunk 主 agent 写
                 └─ REVIEW ← 一个子树一个独立 agent，一次复核整个子树（≠写它的那个）
                      └─ VERIFY ← 跑校验脚本 + 看 tree --full 复核拆分
```

**从大功能到小功能，一级一级确认。** 这不是礼貌，是成本问题：
第 1 级分错了，下面所有页面都要重写；确认一次只花一轮对话。

**这是一个多 agent 工作流，但不是「一页一个 agent」。**
主 agent 只做：**定档、派活、汇总、盯看门狗、跟用户对话**——它不扫它装不下的代码，
但它**写它上下文里已有的页面**（trunk、分支页、小档全部）。agent 数与**子树/规模**成正比，
不按页面数；每批 ≤4、同步收齐、卡死只重派那一个。
定档表、批处理规则、看门狗纪律见 `references/efficiency.md`；编排见 `references/workflow.md`。

---

## 定档 — 开工前先判规模

**subagent 是按批次消耗的稀缺资源，不是免费的。** 开工前先定档，记进 `_plan.md` 顶部；
中途发现档定错 → 立即上调，不必重来。

| 档 | 判据 | SURVEY | 拆级 | WRITE | REVIEW |
|---|---|---|---|---|---|
| **小** | ≤8 叶子 / 单服务 / 源文件 <20 | 主 agent 内联 | 主 agent 内联 | 主 agent 内联 | 1 个独立 agent 全查 |
| **中** | 8–30 叶子 | 3 视角并发 | 主 agent 内联，边界拿不准派 1 个核实 | 每子树 1 个 agent；trunk 主 agent 写 | 每子树 1 个 agent |
| **大** | >30 叶子 / 多仓库 | 5 视角并发 | 大块每块 1 个 agent 并发拆 | 每子树 1 个 agent（大子树再分批） | 核心全查、边缘抽 1/3 |

**子树 = 一个分支 + 它的全部叶子**。完整规则与看门狗纪律见 `references/efficiency.md`。

---

## 0. 目录与落盘

文档树落在 `.tree-docs/`：

```
.tree-docs/
├── index.md                 # TRUNK
├── _plan.md                 # 树的规划与状态，唯一事实来源
├── _registry.json           # 由脚本生成，不手写
├── _accepted.json           # 人类验收账本，由 docs_accept.py 维护
├── _notes/                  # SURVEY 详细笔记；不进树，脚本不扫描
├── <域>/
│   ├── index.md             # BRANCH
│   └── <模块>.md            # LEAF
```

`_plan.md` 用 `assets/plan-template.md`。**它是树结构与状态的唯一事实来源**——
上下文一压缩你就丢了树，靠它恢复。

**中断后恢复 / 不确定进度时，先跑这一条**，不要凭记忆续树：

```bash
python3 scripts/docs_status.py .tree-docs
```

它读 `_plan.md` 与磁盘上的页面，告诉你：下一个待写页、哪些分支还没规划（`children: TBD`）、
哪些叶子待验收、哪些验收已失效。恢复顺序：**先跑它 → 再读 `_plan.md` 的 `## Log` → 再动手。**

项目已有 `docs/` 或 README：**不动它们**（见「边界」）。树自己长自己的，
重复了就重复了——那不是树的失败。用户明确要求迁移时才迁。

## 1. SURVEY — 摸清真实边界

**读代码，不是读文档。** 凭想象分出来的层，写到一半必然崩；
凭已有文档分出来的层，会把那份文档的错误继承下来。

**按档定视角数**（定档表见上）：

- **小档**：主 agent 内联读入口——装得下，再派 agent 只是把读过的代码重读一遍
- **中档**：3 个只读 agent 并发（入口 / 结构 / 数据）
- **大档**：5 个只读 agent 并发（入口 / 结构 / 数据 / 耦合 / 遗留）

五个视角与派发格式见 `references/workflow.md` 段 1。所有视角返回**结构化能力清单**，
禁止散文（看门狗兜底，见 `references/efficiency.md` §3）。

主 agent 做的是**交叉比对**，这才是并发的真正收益：

- 入口勘察发现的能力，结构勘察里有对应代码吗？没有 → 可能是死路由
- 结构勘察发现的模块，找得到入口吗？没有 → 进 `## Orphan code`
- 耦合勘察报的共享文件 → 是否该提为兄弟叶子

**分歧不要平均，派第三个 agent 去核实那一处代码。**

每个视角都要覆盖到的四件事：

- **从入口点开始**：路由表、CLI 命令注册、对外导出的 API、定时任务清单。
  每个入口 = 一个外部能感知的能力，这是最可靠的能力清单来源
- 包/模块清单（`package.json` workspaces、`Cargo.toml`、`go.mod`、`pyproject.toml`）
  ——**当线索用，不当依据**（叶子按功能切，不按目录切，见 `references/splitting-rules.md`）
- 反向追踪每个能力实际碰了哪些文件（会跨目录，正常）
- 扫一眼 README / CLAUDE.md **仅为了理解项目在做什么**，不是为了继承它的结构，
  更不是为了去修它

产出一份 **能力清单**：每个模块的 id、**能力句**（动词+宾语，不含"和"）、代码路径。
这份清单直接决定叶子层——**拆分规则见 `references/splitting-rules.md`，它是本 skill 最该先读的一篇。**

SURVEY 的产出写进 `_plan.md` 的 `## Survey` 段，详细笔记落 `.tree-docs/_notes/survey.md`。
追踪不到任何入口的代码 → 记进 `## Orphan code`，问用户是死代码还是漏了入口。

## 2. PLAN — 从大功能到小功能，逐级确认

**树是一棵功能分解树：大功能 → 子功能 → 单一能力。**
每下一级，功能颗粒变小、边界变清楚。**每一级都要用户点头才能往下拆。**

```
L0  这个项目能做什么              → trunk      "它是一个订阅制 SaaS，做 X/Y/Z 三件事"
L1  拆成几块大功能                → branch     认证 / 计费 / 搜索
L2  每块大功能下有哪些子功能        → branch     计费 → 订阅管理 / 发票 / 支付回调
L3  每个子功能由哪些单一能力构成     → leaf       订阅管理 → 创建订阅 / 变更套餐 / 取消订阅
```

**自顶向下一级一级来。** 不要一口气拆到底——L2 的正确拆法，往往要等 L1 定了才看得清；
用户在 L1 说一句"计费和订阅其实是两件事"，你下面三层全部重来。**所以每级必停。**

对每一级：

1. **只拆当前这一级**，下一级写 `children: TBD`。
   **拆级默认主 agent 自己拆**——它有 SURVEY 清单 + 上一级确认的业务语言，拆级是推理活
   不是读码活，为每块各派一个 agent 只是把已有上下文重读一遍。只有**边界看不清**才派
   1 个只读 agent 去核实那一处代码；大档且单块代码量大时，才每块派 1 个 agent 并发拆
2. **拆分依据**：上一级的功能，在这一级分成哪几个更小的功能？
   同一级只用一个切分轴（轴目录见 `references/layer-rules.md`）
3. **每个节点写一句功能描述**——用户能看懂的业务语言，不是模块名。
   到了叶子级，这句话就是 `does:`（动词+宾语，不含"和"）
4. **叶子级必须过 `references/splitting-rules.md` 的五条测试**
5. **拿不准就问**（六种必问情况见 `splitting-rules.md` §6）：
   答案在代码里 → 自己查；在用户的意图里 → 问
6. **检查 MECE**：这几个子功能加起来，是不是刚好等于上一级那个功能？不重不漏
7. **交给用户确认** → 用户点头后才拆下一级

### 每一级的确认格式（必须做，不许跳）

**用业务语言，不要用文件名和模块 id 汇报。** 用户确认的是"功能这样分对不对"，
不是"目录这样切对不对"。

```
【第 <n> 级】上一级功能：<父节点的功能描述>

我把它分成 <k> 块（切分轴：<axis>）：

| # | 功能 | 它负责什么 | 代码落点 |
|---|---|---|---|
| 1 | 订阅管理 | 创建、变更、取消订阅 | src/billing/subscription/ |
| 2 | 发票     | 生成与查询发票       | src/billing/invoice.ts |
| 3 | 支付回调 | 接收并核对支付网关通知 | src/billing/webhook.ts |

覆盖检查：上一级"计费"= 这 3 块之和？<是 / 否，缺 X>

我拿不准的（带我的倾向 + 选项，你回一个词就行）：
1. 退款算「发票」还是单独一块？我倾向并进发票（同一套账务逻辑），
   但若你们的退款要走独立审批流，它该单独一块。哪种？

确认后我拆第 <n+1> 级；这一级下面每块的子功能暂不展开。
```

**到叶子级时，表格换成能力句**（这一级不再往下拆，所以要看得更细）：

```
【叶子级】上一级功能：订阅管理

| # | 能力句（动词+宾语，不含"和"） | 代码落点 |
|---|---|---|
| 1 | 创建订阅并绑定套餐 | src/billing/subscription/create.ts |
| 2 | 变更订阅套餐并按比例计费 | src/billing/subscription/change.ts |
| 3 | 取消订阅并处理剩余周期 | src/billing/subscription/cancel.ts |

逐行自查：有"和"吗？相邻两个会不会总是一起改？句子与代码对得上吗？
```

**疑问攒到这里一起问，一级最多一轮往返**——除非某个疑问会改变整级的切分轴，
那要立刻问（继续往下拆是在错误的地基上盖楼）。

**用户没回复前不要拆下一级，更不要开始 WRITE。**
裁决记进 `_plan.md` 的 `## Log`；同类问题**按先例办，不要重复问**。

### 一个项目要停几次

20 个模块的项目约 **3–5 次**：L1 一次、每个大功能的 L2 各一次、叶子级合并确认一到两次。
每次一张表 + 一两个具体问题，你回一两句话。

**觉得频繁时的正解不是少问，是把树做浅**——如果 L1 直接就能到叶子，那就只有两级。
深度是被项目规模逼出来的，不是目标。

## 3. WRITE — 写页面

**一个子树一个 agent，不按页数。** 子树 = 一个分支 + 它的全部叶子。
每个子树 agent 拿到该子树的叶子清单（id / layer / scope / owns / code / 兄弟页清单）、
`references/page-contract.md` 的契约、`assets/page-templates.md` 的骨架各**一次**，
先读代码，**顺序写全部叶子，再写该分支页**，最后返回一个 contract **数组**（每页一个对象）。

- 相邻叶子同 agent 写 → refs 天然一致、不重复展开、`overlaps` 大幅减少
- 分支页紧跟叶子写 → 不再需要「等全部叶子」的同步屏障
- **trunk 主 agent 写**：它有全部分支返回的 `summary`，直接填导航表，不必另派 agent
- **小档**：主 agent 内联写全部页面（它已经读过代码，再派 agent 只是重读一遍）

**并发度**：每批 **≤4** 个子树 agent，`run_in_background: false` 等收齐，再派下一批；
卡死时只重派那一个（看门狗，见 `references/efficiency.md` §3）。大档且某子树叶子 >6 时，
该子树内再分 2–3 批。编排见 `references/workflow.md`。

三种 layer 的写法差别是本质的，不是详略差别：

| layer | 回答的问题 | 写什么 | 绝不写什么 |
|---|---|---|---|
| **TRUNK** | 这个项目是什么、怎么跑起来、由哪几块组成 | 定位、能力边界、上手路径、顶层架构图、指向各分支的导航 | 任何模块的内部细节 |
| **BRANCH** | 这个域内有哪些模块、它们怎么协作 | 域的职责边界、模块间关系与数据流、共享约定、指向各叶子的导航 | 单个模块的实现 |
| **LEAF** | 这一个模块怎么工作、怎么用、怎么改 | 职责、公开接口、数据结构、关键流程、边界情况、扩展点、代码路径 | 别的模块的定义（只能引用） |

**每层都要比上层更细。** 若一个分支页和它的叶子页说的话一样细，说明这层分支是多余的——删掉它，
把叶子提升一层。

**写作顺序：自顶向下规划，自底向上写。** 叶子先写，因为分支页要靠叶子的实际内容来写摘要与关系；
反过来会写出与叶子不符的空话。**分支页必须等它的叶子写完**，否则它会照着不存在的内容编摘要——
子树 agent 就是按这个顺序顺写的（叶子 → 分支页），天然满足，不需要跨 agent 的同步屏障。

## 3.5 REVIEW — 独立复核（不能省）

**写页 agent 自己检查自己等于没检查**——它会重复自己写页时的同一个误解。
子树写完后，**每子树派 1 个独立 agent**（≠写该子树的那个）回代码复核，不告诉它写页 agent 的理由：

> 默认怀疑这个子树每一页都有错——你的任务是找出各页与代码不符之处。不要相信页面里的任何断言，
> 逐条回代码验证。重点：接口签名 / 边界情况 / 有没有越界写别的模块 / `does:` 与内容是否相符。

完整 prompt 与返回 schema 见 `references/workflow.md` 段 4。

- `has-errors` → **回给写该子树的那个 agent 修**（它有那一页的完整上下文），修完再复核一次
- `unverifiable` → 汇总进 `_plan.md` 的 `## Unverified`，验收时交给用户
- 抽查只在大档（核心子树全查、边缘抽 1/3），但**抽查比例必须在最终答复里说明**；
  中小档 agent 数本来就少，**全查**

为什么不能省：用户验收的是**内容对不对**，这是最贵的资源。
先让机器复核过一轮，再占用他的时间。

## 4. 单一原则 — 这个 skill 的核心

> 每个模块**恰好**由一个页面 `owns`。其它页面提到它，只能写 `[模块名](相对路径.md)`。

判断"这段该定义还是该引用"，只问一个问题：
**"这段内容如果过期了，是谁的责任？"** 是别人的责任 → 引用，不要抄。

一个等价的、更好用的启发：**如果一段话的主语不是本页 `owns` 的那个模块，它就该是链接。**

允许的重复、引用语法、以及"这段该放哪一层"的完整判定表，见 `references/single-source.md`。

归属只写在页面 frontmatter，**这是唯一的记账处**（不要另开手写注册表，两处必然漂移）：

```yaml
---
id: auth/session
layer: leaf
status: draft | written | verified   # 页面自己的完成度，见第 6 节
does: 签发并校验用户会话       # 能力句：动词+宾语，不含"和"。叶子必填
owns: [auth.session]          # 本页是这些模块的唯一定义处
refs: [auth/token, http/middleware]
code: [src/auth/session.ts]
parent: auth                  # 父页 id；trunk 写 null。检索靠它建树，漏了整棵树塌成一行
updated: 2026-08-03
---
```

`does:` 是**检测拆分的抓手**——它让你不读页面内容就能质疑边界（`tree --full` 会列出它）。
判定规则见 `references/splitting-rules.md`。

**人类验收不写在这里**——它在 `_accepted.json`，由 `docs_accept.py` 维护。理由见第 6 节。

`_registry.json` 由 `scripts/docs_registry.py` 从这些 frontmatter **生成**，不手写。

## 5. VERIFY — 机器校验

写完一层就跑：

```bash
python3 scripts/docs_registry.py .tree-docs --check
```

它检查六件事，任何一条 FAIL → 修完再进下一层：

1. **唯一性**：没有两个页面 `owns` 同一个模块
2. **覆盖率**：SURVEY 清单里的模块都有归属（没有的列出来）
3. **链接**：所有内部链接指向存在的页面
4. **孤儿**：每个页面都能从 trunk 走到
5. **形状 + 拆分**：trunk 唯一；叶子恰好 `owns` 一个模块；深度 ≤ 4；`parent:` 成链；
   `code:` 路径存在；`status` 合法。**叶子必须有 `does:`**（FAIL）；
   能力句含"和/以及/、"、杂物间命名（utils/common/misc）、`code:` > 8 个文件 → WARN
6. **验收**：验收账本仍与页面内容 hash 匹配（见下一节）

**拆分对不对，脚本只能查到这个程度**（能力句的字面特征）。
能力句是否诚实、相邻叶子是否该合并，要你自己看：

```bash
python3 scripts/docs_query.py .tree-docs tree --full
```

它逐个叶子列出**能力句 + 代码路径 + 状态 + 验收标记**，并标出可疑项。
逐行问三句（见 `references/splitting-rules.md` §8）——**不用打开任何页面就能质疑拆分**。

脚本查不了的另一条**由你人工过**：**同一段内容是否被抄了两遍**。
写完一层，grep 几个关键概念名，看它是否在非归属页里被展开解释了——是则删掉改成链接。

---

## 6. 两种状态：机器完成 ≠ 人类认可

每个页面有**两个独立的状态**，永远不要用一个冒充另一个：

- **`status`**（页面 frontmatter，agent 维护）—— 页面写完了没有
- **`accepted`**（`_accepted.json`，`docs_accept.py` 维护）—— **人看过没有**

分开存是有意的：agent 重写页面会连 frontmatter 一起重写，验收若写在那里就会被它自己带走
（或更糟：照抄旧的已验收标记，让一份没人看过的新内容顶着签字）。账本里的每条签字**绑正文 hash**，
页面一改就降为 `stale-accept`——**agent 能改页面，改不掉别人的签字**。

三条铁律：

1. **只在用户明确说"这页我验收了"之后**才记，`--by` 写用户本人。没说过的验收绝不许记——
   记一次，整个账本就不再是证据
2. **`draft` 页拒绝验收**（脚本会挡）。先写完再签字
3. 一批叶子写完 → **主动把待验收清单推给用户**，别等他问。
   叶子是模块的唯一定义处，**没被人看过的叶子等于没有文档**——它可能通篇是幻觉但结构完美

完整的状态定义、验收命令、推送节奏、以及用户该看什么，见 `references/acceptance.md`。

## 7. 检索：agent 怎么用这棵树

**不要 glob `.tree-docs/`，也不要一次读整棵树。** 树就是为了让每个问题有唯一答案页而建的：

```bash
python3 scripts/docs_query.py .tree-docs owner src/auth/session.ts   # 最常用
```

六个子命令（`owner` / `find` / `show` / `path` / `tree` / `module`）、选用判据、
以及输出里的信任标记怎么读，见 `references/acceptance.md` 第三节。

**唯一必须记住的一条**：检索结果带 `·`（未验收）或 `!`（验收后被改）标记时，
**不许当既定事实转述给用户**，必须说明"这份文档尚未经人验收，建议你核一下"。
这是整个验收机制的兑现处——记了状态却不在引用时兑现，等于没记。

---


## 维护：文档树建成之后

树的价值在于**改代码时只需要改一处文档**。维护动作只有三个：

- **代码改了** → `docs_query.py owner <代码路径>` 反查出唯一的归属页，只改那一页。
  **改完必然使该页的验收失效**（`stale-accept`）——主动告诉用户这页需要重新验收，别装作没发生
- **新增模块** → 找到它属于哪个分支，加一个叶子；分支页的导航加一行链接；新叶子进待验收队列
- **模块删了** → 删叶子页，跑 `--check` 找出所有指向它的死链（账本里的孤儿条目也会被报出）

完整的增量更新流程、漂移检测、以及"树该重整了"的信号，见 `references/maintenance.md`。

## 与其它 skill 组合

- **`task-tree`** —— **树建好之后的主要使用者**。task-tree 靠文档树快速理解项目
  （BUILD 拿能力清单、派叶子时给文档页路径，省 subagent 的上下文），
  改完代码后在收尾阶段按 tree-docs 的规则同步文档。
  **接入方式见 `references/with-task-tree.md`。**
  注意反向不成立：**不要用 task-tree 建文档树**——建树要逐级问用户，节奏对不上。
- **`ui-ux-pro-max`** —— 文档里要出 UI/组件说明时
- **`dataviz`** —— 架构图、依赖图、数据流图
- **`init`** —— CLAUDE.md 应当**指向** `.tree-docs/index.md`，而不是复述树里的内容（单一原则同样适用于它）

## 反模式

| 别做 | 改做 |
|---|---|
| 主 agent 自己扫完整个代码库 | 按**档**派视角并发扫（小档装得下就主 agent 内联），主 agent 只做交叉比对 |
| 五个 SURVEY agent 各扫一个目录 | 按**视角**分（入口/结构/数据/耦合/遗留）——交叉才有信息增益；按档定视角数 |
| 写页 agent 自己检查自己 | 每子树派 1 个独立 agent 回代码复核，且不告诉它写页 agent 的理由 |
| 跳过 REVIEW 直接推给用户验收 | 先让机器复核一轮；用户的时间该花在机器查不了的地方 |
| 上下文装得下还把活全派出去 | 主 agent 内联写它已读过代码的页面（小档全部 / trunk / 分支页） |
| 一页一个写页 agent | 一个子树一个 agent，顺序写叶子再写分支页 |
| 分支页与它的叶子并发写 | 同 agent 顺写——分支页依赖叶子内容，必须排在叶子后 |
| 每块拆级各派一个 agent | 主 agent 自己拆（有清单+业务语言）；只有边界看不清才派 1 个只读核实 |
| 拆级 agent 各自去问用户 | 走 `ask_user`，主 agent 在闸门处汇总一次问完 |
| 一次性把所有页后台派出去 | 分批 ≤4、同步收齐；卡死只重派那一个（看门狗） |
| 把整个建树写成一次 Workflow 跑到底 | 闸门处必须停给用户；每段一次调用 |
| 抽查了却说"全部复核过" | 在最终答复里说明抽查比例 |
| 去迁移/改写/统一 README、已有 docs、wiki | 树只管自己内部；外部重复了就重复着（见「边界」） |
| 按目录机械对齐：12 个目录 → 12 个叶子 | 按**功能**切；目录只是线索（`splitting-rules.md`） |
| 建 `utils` / `common` / `misc` 叶子 | 不是能力，是杂物间；逐个归进用它的能力页 |
| 能力句写"处理 X 和 Y" | 有"和"就是两个能力 → 两个叶子 |
| 按技术分层切叶子（controller/service/dao 各一页） | 一个能力一页，页内按层分小节 |
| 只被一个地方用的东西也单独成页 | 并入那个能力页；过度拆分比拆粗更糟 |
| 拆分边界拿不准就自己猜一个 | 问用户——答案在代码里就自己查，在用户意图里就问（`splitting-rules.md` §6） |
| 开放式提问："auth 你想怎么拆？" | 带方案去问：我的倾向 + 拿不准那一处 + 两个具体选项 |
| 每有一个疑问就打断一次用户 | 攒到该层确认清单一起问，一层一轮往返 |
| subagent 写页时直接向用户提问 | 走 contract 的 `ask_user`，由主 agent 汇总后统一问 |
| 叶子不写 `does:` | 必填——没有它就无法在不读页面的情况下检查拆分 |
| 一口气把三层树画完再写 | 一级一级拆，每级用户点头后才拆下一级 |
| 用模块名/文件名向用户汇报功能分解 | 用业务语言（"订阅管理"不是 `subscription.ts`）——他确认的是功能分得对不对 |
| 上一级还没确认就先拆下一级 | `planned` = 未确认；`docs_status.py` 会标 BLOCKED |
| 觉得确认太频繁就少问几级 | 正解是把树做浅——深度该被项目规模逼出来，不是目标 |
| 凭想象分模块 | SURVEY 从入口点反查真实能力，不靠猜也不靠已有文档 |
| 一个叶子页写两个能力 | 拆成两个叶子；"它俩总一起改"才是同一个能力 |
| 在分支页里把叶子的内容又讲一遍 | 一句话摘要 + 链接 |
| 同一个概念在三页里各写一段 | 选一页 `owns`，另两页改成链接 |
| 自底向上规划（先列文件再凑层） | 自顶向下规划，自底向上写 |
| 分支页与叶子页详细度一样 | 该分支多余，删掉，叶子提升一层 |
| 跳过用户确认直接写完整棵树 | 每级停一次；功能分错了重拆才免费 |
| 手写一份 registry.yaml | 归属只写在页面 frontmatter，registry 由脚本生成 |
| 写完不跑 `--check` | 每层写完就跑；死链和重复归属只会越滚越多 |
| 把验收状态写进页面 frontmatter | 写进 `_accepted.json`；否则 agent 重写页面时会把签字一起带走 |
| agent 自己签"已验收" | 只有用户说了才记，`--by` 写用户本人；否则账本失去全部意义 |
| 叶子写完就当完事 | 主动列出待验收清单交给用户；没人看过的叶子可能通篇是幻觉 |
| 把 `status` 直接标 `verified` 充进度 | `verified` 指对照过代码；脚本会 WARN "verified 但无人验收" |
| 引用 `·` / `!` 的页面时当既定事实说 | 明示"这份文档未经人验收"——不兑现就等于没记状态 |
| 改完文档不提验收已失效 | 改动使签字变 `stale-accept`，主动告知用户重新验收 |
| glob `.tree-docs/` 找文档 / 一次读整棵树 | 用 `docs_query.py owner\|find\|show`——树就是为了唯一答案而建的 |
| 树只存在对话里 | 落盘 `_plan.md`，上下文压缩后靠它恢复 |
| 文档里贴大段代码 | 贴 `code:` 路径 + 少量关键片段；代码会变，路径不会 |
| 模块清单里出现 "其它 / misc" | 轴选错了，重选 |

## 引用文件

- `references/workflow.md` — **多 agent 工作流**：按档派活、子树批处理、REVIEW 复核 prompt
- `references/efficiency.md` — **定档表、批处理规则、看门狗纪律**（编排的唯一权威，先读这篇）
- `references/with-task-tree.md` — **与 task-tree 组合**：怎么被读、结束后怎么同步
- `references/splitting-rules.md` — **怎么把项目拆成模块：五条测试、判定阶梯、检测方法**（先读这篇）
- `references/layer-rules.md` — 三层的判定规则、切分轴目录、详细度阶梯
- `references/single-source.md` — 归属声明、引用语法、"定义还是引用"判定表
- `references/page-contract.md` — 各层页面的 subagent prompt 模板与返回 schema
- `references/acceptance.md` — 两种状态的完整定义、验收流程、检索命令速查
- `references/maintenance.md` — 增量更新、漂移检测、重整信号
- `references/worked-example.md` — 一个真实项目从 SURVEY 到 VERIFY 的完整过程
- `assets/plan-template.md` — `_plan.md` 模板
- `assets/page-templates.md` — trunk / branch / leaf 三种页面骨架
- `scripts/docs_query.py` — **检索入口**：owner / find / show / path / tree / module
- `scripts/docs_accept.py` — 人类验收账本：签字 / 撤回 / 待验收清单 / 失效 diff
- `scripts/docs_registry.py` — 生成 `_registry.json` + 六项校验
- `scripts/docs_status.py` — 进度、未覆盖模块、待验收叶子、下一个待写页面
