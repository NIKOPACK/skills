# 验收与检索（Acceptance & Retrieval）

两件事共用一套记账，所以放在一起：**检索时必须能看到这一页可不可信。**

---

# 一、两种状态

一个页面永远有两个独立状态。**用一个冒充另一个是这个 skill 最危险的失败模式**——
结构完美、`--check` 全绿、通篇幻觉的文档树，比没有文档更糟，因为它看起来可信。

## `status` —— 页面完成度（frontmatter，agent 维护）

| 值 | 判据 |
|---|---|
| `draft` | 在写，或写了但没跑 `--check` |
| `written` | 内容完整，`--check` 通过 |
| `verified` | **对照代码**核实过每条陈述。不是"跑了结构校验" |

`written → verified` 的动作是：重读 `code:` 列出的源文件，逐条核对页面里的陈述。
没做这件事就不许写 `verified`。

## `accepted` —— 人类验收（`_accepted.json`，`docs_accept.py` 维护）

| 值 | 含义 |
|---|---|
| `none` | 没人签过字 |
| `accepted` | 有人签字，且正文自签字后未变 |
| `stale-accept` | 签过字，之后正文被改 → 签字自动失效 |

### 为什么不放 frontmatter

agent 重写页面时连 frontmatter 一起重写。验收若写在那里，**agent 改页面会顺手把别人的签字带走**
（或者更糟：照抄旧的 `accepted: true`，于是一份全新的、没人看过的内容顶着已验收的标记）。

放在独立账本里，agent 能改页面，改不掉签字记录。

### 为什么绑内容 hash

签字绑定签字那一刻的正文 hash。

- 实质改动 → hash 变 → `stale-accept` → 必须重新验收
- 空行、行尾空格的变动 → 归一化后 hash 不变 → 签字保留（不因格式化作废人类的工作）

于是"验收"表达的是**"某人看过这段确切的文字"**，而不是"某人某天大概看过这一页"。

---

# 二、验收流程

```bash
A=scripts/docs_accept.py

python3 $A .tree-docs --list              # 全部页面的验收状态
python3 $A .tree-docs --list --pending    # 只看没验收的
python3 $A .tree-docs auth/session --by niko --note "对过并发那段"
python3 $A .tree-docs --diff auth/session # 验收后被改了什么（有漂移或未验收时 exit 1）
python3 $A .tree-docs auth/session --revoke --by niko
```

`--list` 支持 `--json`，`--diff` 不支持。`--diff` 的非零退出是**状态信号不是错误**——
接进 CI 或 `&&` 链时注意。

## agent 的行为约束

- **只在用户明确说"这页我验收了"之后**才跑 accept，`--by` 写用户本人的名字
- 用户没说过的验收**绝不许记**。记一次，整个账本就不再是证据，只是装饰
- 也可以让用户自己跑——在 Claude Code 里提示他们输入：
  `! python3 scripts/docs_accept.py .tree-docs auth/session --by <你>`
- `status: draft` 的页面脚本会**拒绝验收**。先写完再签字
- 改完一页后**主动告知**："这页的验收已失效（`stale-accept`），需要你重新过一遍"

## 什么时候把验收清单推给用户

不要等用户问。这三个时刻主动列：

1. **一批叶子写完时** —— 跑 `--list --pending`，把清单给用户，按重要性排序，
   建议他先看哪几页（通常是核心域的叶子）
2. **root 完成时** —— 最终答复必须包含：叶子总数 / 已验收 / `stale-accept` / 待验收
3. **维护期改完文档后** —— 告知哪几页因改动失效了

## 验收该看什么（给用户的建议）

人类验收不是校对错别字。值得看的只有三类：

- **事实错误** —— 页面说的与代码实际行为不符（agent 最容易在边界情况上编）
- **`unverified` 标注** —— 写页 agent 自己标了"未确认"的地方，见 `_plan.md` 的 `## Unverified`
- **归属是否合理** —— 这一页 owns 的东西，是不是真的该由它 owns

结构问题（死链、重复归属、孤儿）不用人看，`--check` 已经查了。

---

# 三、检索

**agent 不要 glob `.tree-docs/`，也不要一次读整棵树。**
树的全部意义是让每个问题有唯一答案页——用 `docs_query.py` 直接问到那一页。

```bash
Q=scripts/docs_query.py

python3 $Q .tree-docs owner  src/auth/session.ts   # 代码路径 -> 唯一归属页（最常用）
python3 $Q .tree-docs find   "会话过期"             # 全文检索，叶子优先排序
python3 $Q .tree-docs show   auth/session          # 读一页（带信任头）
python3 $Q .tree-docs path   auth/session          # trunk -> ... -> 该页，按序读
python3 $Q .tree-docs tree                         # 整棵树 + status + 验收标记
python3 $Q .tree-docs module auth.session          # 模块 id -> 唯一定义页
```

全部支持 `--json`。

## 各命令怎么选

| 你的处境 | 用哪个 |
|---|---|
| 要改某个文件，想知道该同步哪份文档 | `owner <路径>` |
| 只知道概念名，不知道在哪 | `find "<概念>"` |
| 已知页面 id，要读内容 | `show <id>` |
| 不熟悉这个项目，需要先建立上下文 | `path <目标页>`，按输出顺序从上往下读 |
| 想看整体进度与验收覆盖 | `tree` |

`find` 的排序规则：**叶子加权**。因为叶子是定义处，分支页只是链接到它。
排第一的叶子命中就是你要的那页；后面的分支命中只说明"那里提到过"。

## 信任头 —— 检索的兑现处

`show` / `owner` 先打印一行信任状态；`find` / `tree` / `path` 对每条结果打前缀标记，末尾附图例：

```
[✓] status: verified | human-accepted by niko on 2026-08-03
[!] status: verified | ACCEPTED THEN EDITED — niko signed off on 2026-08-03, page changed since; treat as unverified
[·] status: draft    | NOT human-accepted — agent-written, unreviewed
```

**规则**：`·` 和 `!` 的页面，不许当既定事实转述给用户。引用时必须带一句：

> 「这份文档尚未经人验收，我按它做了 X，建议你核一下 `src/auth/session.ts`。」

记了状态却不在引用时兑现，等于没记。这一条是整个验收机制存在的理由——
状态不是给仪表盘看的，是用来改变 agent 说话方式的。

## 与 `--check` 的分工

| 问题 | 谁负责 |
|---|---|
| 结构（死链、重复归属、孤儿、形状） | `docs_registry.py --check`，机器 |
| 内容对不对 | 人类验收 |
| 找到那一页 | `docs_query.py` |
| 哪些页还没人看 | `docs_accept.py --list --pending` |
| 代码变了哪些页可能过期 | `docs_status.py --stale` |
