# 单一原则（Single Source）

> 每个模块**恰好**由一个页面 `owns`。其它页面提到它，只能是引用。

这条规则的全部收益：**改代码时，"该改哪份文档"永远有唯一答案。**
一旦破例一次，读者就再也不知道该信哪一份。

## 归属声明

每个页面的 frontmatter 是**唯一的记账处**。不要另开手写注册表——两处必然漂移。

```yaml
---
id: auth/session              # 唯一，等于相对 .tree-docs/ 的路径去掉 .md
layer: trunk | branch | leaf
owns: [auth.session]          # 本页是这些模块的唯一定义处
                              # leaf 恰好 1 个；branch 通常为 []；trunk 为 []
refs: [auth/token, http/middleware]   # 本页引用了哪些页（脚本会核对正文链接）

code: [src/auth/session.ts, src/auth/store.ts]  # 归属的代码路径
parent: auth                  # 父页 id；trunk 写 null
updated: 2026-08-03
---
```

**模块 id 的写法**：用点号路径 `<域>.<模块>`，与代码目录对齐（`src/auth/session.ts` → `auth.session`）。
不要用中文名或显示标题当 id——标题会改，id 不能改。

`_registry.json` 由 `scripts/docs_registry.py` 从这些 frontmatter 生成。永远不要手写它。

## "定义还是引用" 判定表

对每一段内容问：**"它过期了，是谁的责任？"**

| 你想写的内容 | 归属在哪 | 本页怎么写 |
|---|---|---|
| 本模块的公开接口 | 本页（叶子） | 完整写 |
| 本模块内部的数据结构 | 本页 | 完整写 |
| 本模块调用的另一个模块做什么 | 那个模块的叶子 | `见 [token](token.md)`，最多加一句"用它换取 X" |
| 两个模块之间的调用时序 | 它们共同的分支页 | 分支页写时序图；叶子只写自己那一端 |
| 全局约定（错误码规范、日志格式、命名） | 一个专门的叶子（`conventions.md`） | 引用 |
| 术语定义 | 一个专门的术语表叶子 | 首次出现时链接一次 |
| "怎么本地跑起来" | trunk | 引用 |
| 一个跨模块的完整流程（如"用户下单") | 覆盖这些模块的最近公共分支页 | 分支页写流程；每个叶子只写自己的一环 |

一个好用的启发：**如果你要写的这段话里，主语不是本页 `owns` 的那个模块，就该是链接。**

## 允许的重复（仅此两类）

1. **一行摘要 + 链接**。导航需要它。
   ```markdown
   - [session](session.md) — 签发与校验会话，基于 Redis
   ```
   摘要 ≤ 1 行，且**不含任何会随实现变化的细节**（不写 TTL 是多少、不写函数名）。

2. **示例代码里出现的别的模块的名字**，且不解释它。
   ```ts
   const s = await session.create(user, { ttl: TTL })  // ok
   ```

其余一律引用。**"读者跳转很麻烦所以我抄一份过来"是这条规则最常见的破口**——
抄过来的那份三个月后一定是错的，那比跳转麻烦得多。

## 引用语法

**`refs:` 与正文链接是两种不同的写法，别写成一样的**——这是实测中最容易漂移的一处：
同一批并发写页的 subagent，会给出三种互不兼容的 `refs` 格式。

| | 写什么 | 例子 |
|---|---|---|
| **frontmatter `refs:`** | **页面 id**（无 `.md`、无 `./`、无 `../`，从树根算起） | `refs: [auth/token, http/middleware]` |
| **正文链接** | **相对路径**（带 `.md`） | `[token](token.md)`、`[middleware](../http/middleware.md)` |

页面 id = 相对 `.tree-docs/` 的路径去掉 `.md`（分支页的 `index` 后缀也去掉）。
所以 `.tree-docs/http/middleware.md` 的 id 是 `http/middleware`，
`.tree-docs/auth/index.md` 的 id 是 `auth`。

```yaml
# ✅ 正确
refs: [auth/token, http/middleware]

# ❌ 带 .md
refs: [auth/token.md, ../http/middleware.md]
# ❌ 相对路径
refs: [./token, ../http/middleware]
```

正文里用**相对路径的 markdown 链接**：

```markdown
[token](token.md)                  # 同级叶子
[认证域](index.md)                  # 父分支
[http/middleware](../http/middleware.md)   # 跨域
```

不要用绝对路径、不要用 wiki 风格 `[[双括号]]`——校验脚本只认相对 markdown 链接。

**两者必须一一对应**：正文链接到的每一页，其 id 都要出现在 `refs:` 里，反之亦然。
`--check` 会双向核对（不一致报 WARN）。

引用时**带上为什么要跳**，否则读者不会跳：

```markdown
❌ 详见 [token](token.md)。
✅ session 不自己签名，签名逻辑在 [token](token.md)——换算法只需改那里。
```

## 冲突处理

发现两个页面都在讲同一个模块时：

1. **确定唯一归属**：优先给"离代码最近"的那一页——即 `code:` 能指向该模块实现文件的那一页
2. 另一页**删掉正文，换成一行摘要 + 链接**（不是保留一份"简版"——简版也会过期）
3. 两份内容不一致时 → **回去读代码判定哪份是对的**，不要合并两份错误
4. 判不了 → 写进 `_plan.md` 的 `## Conflicts`，交给用户

## 人工检查（脚本查不了的那条）

脚本能查重复 `owns`、死链、孤儿；查不了**同一段内容被抄了两遍**。
每写完一层，人工过一遍：

```bash
# 挑 3–5 个关键概念名，看它在哪些页里被"展开解释"了
grep -rn "会话过期" .tree-docs/
```

出现在非归属页且不止一行 → 删掉，改成链接。
