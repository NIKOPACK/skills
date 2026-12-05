# 页面契约（Page Contract）

派给写页 subagent 的 prompt 模板与返回 schema。**返回必须是结构化数据**——
主 agent 靠它更新 `_plan.md` 和检测归属冲突，散文没法机械处理。

**一个子树一个 agent**（见 `efficiency.md`）：写多个页面时，返回**一个数组**，
每页一个 contract 对象。字段语义见下表。

## 公共部分（三种 layer 都发）

```
你在写项目文档树的一页。只写这一页，不越界。

## 铁律（最高优先级）
你 owns 的模块才能展开写；别的模块只能 ≤1 行摘要 + 链接，不许解释。
判据：一句话的主语不是你 owns 的模块，它就该是链接。

## 约束
- 先读 code: 里的真实代码，再动笔。不许凭 README 或命名猜。
- 每条陈述都要能在代码里指出依据；指不出的写"未确认"，不要编。
- 贴代码路径（src/a.ts:42）优于贴代码；片段 ≤ 15 行。
- frontmatter 完整（见下）；refs 与正文链接一一对应。
- 不许自认已验收：不写 accepted/reviewed，status 除非逐条核对过代码否则不写 verified。
- 拿不准的写进返回的 unverified；只有用户知道答案的写进 ask_user。
  不许自己猜，也不许直接问用户——由主 agent 汇总后问。
- 不许写"本文档将介绍…"这类元叙述，直接写内容。
- 只写这一个文件，不改代码、不改别的文档页。

## 你的页面
项目背景: <一句话>  id / layer / scope / owns / code / parent / 兄弟页(可引用不可展开) / 子页(若有需在导航列出)
```

### frontmatter（原样带上）

```yaml
---
id: <id>
layer: <layer>
status: written          # draft 若未跑校验；verified 仅当对照代码逐条核实过
does: <能力句：动词+宾语，不含"和"。叶子必填>
owns: [<模块 id>]
refs: [<页面 id，不带 .md、不带 ./、不带 ../>]
code: [<路径>]
parent: <父页 id 或 null>
updated: <今天日期>
---
```

**refs 与正文链接是两种形式**：`refs: [auth/token]` 用**页面 id**；正文写
`[token](token.md)` 用**相对路径**。两者必须一一对应。页面 id = 相对 `.tree-docs/` 的路径去掉 `.md`
（`auth/index.md` → `auth`）。不写任何验收字段。

## layer 专属约束块

### TRUNK  `index.md`（80–150 行）

按顺序四节：①这是什么（含明确不做什么）②怎么跑起来（命令真实可复制）
③由哪几块组成（顶层架构图）④去哪里找（| 分支 | 什么时候看它 | 导航表）。
禁止：任何模块的内部细节、接口签名、配置项。它们属于叶子。

### BRANCH  `<域>/index.md`（60–200 行）

说清子节点之间的关系，子节点内容不归你。按顺序：①域边界（负责/不负责）
②域内模块导航表（| 模块 | 职责 1 行 | 链接 |）③协作方式（数据流/时序/状态流转，配图，最有价值部分）
④域内共享约定 ⑤对外依赖（链接到别的域）。
禁止：展开任何单个模块的接口或实现。每个模块 ≤1 行 + 链接。

### LEAF  `<域>/<能力>.md`（100–400 行）

你 owns 恰好一个模块，是它的唯一定义处——写全。按顺序：①职责 ②公开接口（签名+语义+参数约束）
③数据结构（类型+不变量）④关键流程（配图）⑤边界情况与错误（重试/幂等/并发）⑥扩展点 ⑦代码地图（| 文件 | 装什么 |，带行号）。
禁止：解释别的模块（只能链接）。超 400 行多半 owns 了多个模块——返回里报 split_suggestion。

## 返回格式

```
## 返回格式
写完你负责的每一页后，返回一个 JSON 数组，每页一个 contract 对象。
主 agent 只解析最后一个 json 块。
```

```json
[
  {
    "id": "auth/session",
    "path": ".tree-docs/auth/session.md",
    "layer": "leaf",
    "status": "done | partial | blocked",
    "owns": ["auth.session"],
    "refs": ["auth/token", "http/middleware"],
    "code": ["src/auth/session.ts"],
    "lines": 210,
    "summary": "一行，供父页导航表直接使用",
    "uncovered": [
      "src/auth/legacy_cookie.ts 明显是遗留实现，不属于本模块，无人认领"
    ],
    "overlaps": [
      {"with": "auth/token", "what": "签名逻辑两边都想写，我这边只留了链接"}
    ],
    "split_suggestion": null,
    "unverified": [
      "并发刷新时的行为——代码里没有锁，但也没测试，未确认是否为 bug"
    ],
    "ask_user": [
      "legacy_cookie.ts 看着像遗留实现，但我找不到调用方——是废弃代码吗？"
    ],
    "confidence": "high | medium | low"
  }
]
```

**看门狗字段（必填）**：数组末尾再附一个进度对象，供主 agent 判断你有没有卡死：

```json
{ "completed_pages": ["auth/session", "auth/token"], "blocked": [], "note": "…" }
```

`completed_pages` 列出**已写完的页 id**。主 agent 超时排查时读它，知道你卡在哪一页、
已完成哪些——能救则救（发「只返回已完成页面的 contract」），救不了只重派你这一子树。

## 字段语义

| 字段 | 主 agent 怎么用 |
|---|---|
| `summary` | 直接填进父页的导航表，避免父页 agent 自己编一句 |
| `owns` | 写进 registry；与其它页冲突则触发归属裁决 |
| `refs` | 校验脚本核对正文链接是否一致 |
| `uncovered` | 汇总成"未被任何页覆盖的代码"，下一轮 PLAN 的输入 |
| `overlaps` | **单一原则的自我修正通道**——两页都想写同一段时在这里暴露 |
| `split_suggestion` | 叶子太大时的拆分建议，回到 PLAN |
| `unverified` | 不许静默丢弃：汇总后交给用户，或开一个只读核查子任务 |
| `ask_user` | **意图问题**（代码里查不到答案的）：主 agent 攒起来一起问用户，不要各自去问 |

`ask_user` 与 `unverified` 的区别：`unverified` 是"读代码没读明白"（可以再读一遍解决），
`ask_user` 是"读多少遍代码也不知道"（只有用户知道，如废弃与否、将来怎么演进）。
**subagent 不许直接向用户提问**——它没有对话上下文；一律走 `ask_user`，由主 agent 汇总后
在该层的确认清单里一起问（见 `splitting-rules.md` §6）。

## 返回值处理

1. 取最后一个 ```json 块，`JSON.parse`（应为数组，每页一个对象）。成功 → 完事。
2. 解析失败 → 回问同一个 subagent："只返回 JSON contract"。便宜且保留它的上下文。
3. 再失败 → 主 agent 读那个文件的 frontmatter 自行构造最小 contract，
   在 `_plan.md` 标记该页需人工复核。**不要假装它 done。**

## 并发与冲突

**一个子树一个 agent**（每批 ≤4、同步收齐，见 `efficiency.md`），子树之间并发。
两个 subtree agent 同时写同一个文件不会发生（每个文件只属于一个子树），但**归属冲突会**——
两页都觉得某段内容归自己。不过相邻叶子同 agent 写，这类冲突已大幅减少。

所以 `overlaps` 仍是必填思考项：写页时发现"这段好像兄弟页也会写"，就写进 `overlaps`，
由主 agent 在收齐后统一裁决（判定表见 `single-source.md`）。
