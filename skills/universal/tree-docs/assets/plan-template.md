# Docs Tree Plan: <项目名>

> 树结构与状态的唯一事实来源。每次层状态变化立刻写回这里。
> **节点状态 node-status**: surveyed | planned | confirmed | writing | written | verified | skipped
>
> 注意有三套互不相同的状态，别混用：
> - **node-status**（这里）—— 规划进度，`docs_status.py` 解析
> - **page-status**（页面 frontmatter 的 `status`）—— draft | written | verified，页面完成度
> - **accepted**（`_accepted.json`）—— 人类验收，`docs_accept.py` 写，页面不许自称已验收
>
> **每一层必须经用户确认（`confirmed`）后才能开始写。**
> `_registry.json` 由 `scripts/docs_registry.py` 生成，不手写；归属只写在页面 frontmatter。

## Goal

- **面向谁**: <改代码的贡献者 / 集成者 / AI agent / 使用者>
- **覆盖范围**: <整个项目 / 某几个服务>
- **Out of scope**: <明确不写的：如 API 参考由 OpenAPI 自动生成，不进树>

## Survey

<!-- SURVEY 产出的能力清单。这份清单直接决定叶子层。详细笔记放 _notes/survey.md -->
<!-- 能力句 = 动词+宾语，不含"和/以及"。拆分规则见 references/splitting-rules.md -->
<!-- 这张表就是检测拆分的界面：逐行问"有'和'吗？""相邻会一起改吗？""句子与路径对得上吗？" -->

| 模块 id | 能力句（does） | 代码路径 | 入口点 |
|---|---|---|---|
| auth.session | 签发并校验用户会话 | src/auth/session.ts, src/auth/store.ts | POST /login |

**Orphan code**（追踪不到任何入口的代码，需用户裁决是死代码还是漏了入口）:
- 

---

## Tree

```
[trunk]  index.md                          [verified]
├── [branch] auth/index.md                 [written]   axis=domain
│   ├── [leaf] auth/session.md   owns=auth.session   [written]
│   └── [leaf] auth/token.md     owns=auth.token     [written]
├── [branch] billing/index.md              [confirmed] axis=domain
│   └── children: TBD
└── [branch] ops/index.md                  [planned]   axis=lifecycle
    └── children: TBD
```

> 未规划的分支必须写 `children: TBD`，否则会被当成可写页派出去。
> 叶子必须带 `owns=<模块 id>`，恰好一个。

---

## Levels

<!-- 功能分解的逐级记录。每一级必须 confirmed 之后才能拆下一级 -->
<!-- 恢复时看这里：最后一个 confirmed 的级 = 可以继续往下拆的位置 -->

### L1 — 把「<项目>」拆成大功能，轴 = <axis>

- **上一级功能**: <父节点的功能描述，L1 的父是整个项目>
- **状态**: planned | confirmed | writing | written | verified
- **确认于**: <日期>，用户裁决: <一句话，如"合并了 auth 与 acl；ops 不做">
- **MECE 检查**: 这几块之和 = 上一级功能？<是 / 否，缺 X>
- **节点**:

| # | 功能 | 它负责什么 | 代码落点 | 下一级轴 |
|---|---|---|---|---|
| 1 | 认证 | 登录、会话、权限判定 | src/auth/ | domain |

### L2 — 把「计费」拆成子功能，轴 = <axis>

<!-- 每一级复制上面的块。叶子级的表格改用能力句： -->

| # | 能力句（动词+宾语，不含"和"） | 代码落点 |
|---|---|---|
| 1 | 创建订阅并绑定套餐 | src/billing/subscription/create.ts |

---

## Coverage

<!-- 由 docs_registry.py --check 更新；未被任何页 owns 的模块 -->

- 未覆盖: <模块 id 列表，或"无">
- 死链: <或"无">
- 孤儿页: <或"无">

## Review

<!-- 独立 agent 回代码复核的结果（见 references/workflow.md 段 4 与 efficiency.md） -->
<!-- 一子树一个复核 agent（≠写它的那个）。has-errors 要回给写该子树的 agent 修，修完再复核一次 -->

| 子树 | 页面 | 复核结果 | 处理 |
|---|---|---|---|
| api/auth | auth/session, token, acl | has-errors（session 2 条：TTL 描述错、漏了并发分支） | 已回写 auth 子树的 agent 修，待二次复核 |

**抽查比例**: <全查 / 核心域全查+边缘抽 1/3>（中小档必须全查；**最终答复里必须说明**）

## Acceptance

<!-- 由 docs_accept.py --list 更新。叶子必须走到人类验收，agent 写完不等于完成 -->
<!-- 验收记录在 _accepted.json，不写在页面 frontmatter，也不手写在这里 -->

- 叶子总数: <n>   已验收: <n>   验收后被改(stale-accept): <n>   待验收: <n>
- 待验收清单（推给用户的顺序，核心域优先）:
  - [ ] auth/session — 有 2 条 unverified，建议优先看
- 验收后被改、需重新验收:
  - [ ] 

## Overlaps

<!-- 写页 subagent 报的 overlaps，及裁决结果 -->

| 涉及页 | 内容 | 裁决 |
|---|---|---|

## Open questions

<!-- 待问用户的意图问题（代码里查不到答案的）。攒到该层的确认清单里一起问 -->
<!-- 问完把裁决移进 ## Log，这里清空。上下文压缩后靠这一段知道还欠用户什么 -->

| # | 涉及 | 我的倾向 | 备选 | 状态 |
|---|---|---|---|---|
| 1 | auth.acl | 并进 session（只被它用） | 独立成页（若要接外部权限系统） | 待问 |

## Unverified

<!-- 写页时无法从代码确认的陈述。不许静默丢弃 -->
<!-- 与 Open questions 的区别：这里是"再读代码能解决"，那里是"只有用户知道" -->

## Conflicts

<!-- 无法自行消解、需用户裁决的（如两份已有文档互相矛盾） -->

## Log

<!-- 一行一条：日期 / 层 / 动作。中断后恢复的依据 -->
- 2026-08-03  tier  定档 medium（20 模块 / 单仓库）；每个子树 1 写 1 复核，trunk 主 agent 写
- 2026-08-03  L1  confirmed by user (axis=domain, 合并了 auth 与 acl)
