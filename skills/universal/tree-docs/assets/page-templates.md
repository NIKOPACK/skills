# 页面骨架

三种 layer 的骨架。**结构照抄，内容别照抄**——占位符里的提示删掉再交付。

`status` 三档：`draft`（在写）/ `written`（完整且 `--check` 通过）/
`verified`（**对照代码**逐条核实过）。**不要写任何验收字段**——人类验收记在
`_accepted.json`，页面自己不许声明自己被验收了（见 `references/acceptance.md`）。

---

## TRUNK — `.tree-docs/index.md`

```markdown
---
id: index
layer: trunk
status: written
owns: []
refs: [auth, billing, ops]
code: []
parent: null
updated: 2026-08-03
---

# <项目名>

<一段话：这是什么、解决什么问题、给谁用。包含明确不做什么。>

## 快速开始

<从零到能跑的最短路径，命令真实可复制。>

```bash
pnpm install
pnpm dev
```

## 架构

<一张图：顶层由哪几块组成、怎么协作。>

```
浏览器 → [web] → [api-server] → [postgres]
                      ↓
                  [worker] → [redis]
```

<一段话解释这张图里最不显然的那条边。>

## 文档导航

| 分支 | 什么时候看它 |
|---|---|
| [认证](auth/index.md) | 会话、令牌、权限判定 |
| [计费](billing/index.md) | 订阅、发票、支付回调 |
| [运维](ops/index.md) | 部署、监控、排障 |

## 约定

<所有模块都遵守的少数几条：错误处理、日志、配置来源。多于 5 条就该独立成一个叶子。>
```

---

## BRANCH — `.tree-docs/<域>/index.md`

```markdown
---
id: auth
layer: branch
status: written
owns: []
refs: [auth/session, auth/token, http/middleware]
code: [src/auth/]
parent: index
updated: 2026-08-03
---

# 认证

## 职责边界

**负责**: <…>
**不负责**: <…，并链接到真正负责的页>

## 模块

| 模块 | 职责 | |
|---|---|---|
| session | 签发与校验会话 | [→](session.md) |
| token | 签名与验签 | [→](token.md) |

<!-- 每个模块恰好一行。想多写一句就说明你在抢叶子的活 -->

## 协作方式

<本页最有价值的部分：这些模块怎么拼在一起。配时序图或状态图。>

```
登录 → session.create → token.sign → 写 cookie
请求 → middleware → token.verify → session.load
```

<解释这条链上的关键决策：为什么 session 不自己签名。>

## 域内约定

<所有子模块共同遵守的规则。>

## 外部依赖

<本域依赖哪些别的域，链接过去。>
```

---

## LEAF — `.tree-docs/<域>/<模块>.md`

```markdown
---
id: auth/session
layer: leaf
status: written
does: 签发并校验用户会话
owns: [auth.session]
refs: [auth/token]
code: [src/auth/session.ts, src/auth/store.ts]
parent: auth
updated: 2026-08-03
---

# session

## 职责

<一段话：解决什么问题，为什么单独成模块。>

## 公开接口

### `create(user, opts): Promise<Session>`

<语义、参数约束、返回什么、什么时候抛。>

### `load(id): Promise<Session | null>`

<…>

## 数据结构

```ts
type Session = {
  id: string        // 32 字节随机，非 JWT
  userId: string
  expiresAt: Date   // 绝对时间，不是 TTL
}
```

<不变量：哪些字段永不为空、哪些组合非法。>

## 关键流程

<主路径怎么走。配图。>

## 边界情况

| 情况 | 行为 |
|---|---|
| 并发刷新 | <…> |
| Redis 不可用 | <…> |

## 扩展点

<想加功能该改哪里。>

## 代码地图

| 文件 | 装什么 |
|---|---|
| `src/auth/session.ts:1-80` | 公开接口 |
| `src/auth/store.ts` | Redis 读写 |
```

---

## 通用提示

- 图优先于文字：架构、时序、状态机都配图（ASCII 或 mermaid）
- 表优先于列表：导航、边界情况、代码地图都用表
- 代码路径带行号锚点（`src/a.ts:42`），比贴代码耐用
- 别写"本文档将介绍…"，直接写内容
