# Agent Skills

个人 AI Coding Agent 技能库，采用三层范围分类，并配合 [**Skills Manager**](https://github.com/xingkongliang/skills-manager) 统一管理跨工具部署与更新。

## 分类架构

```text
skills/
├── universal/                  # 所有工具通用（Preset: Universal）
├── tool-specific/              # 某个工具特有（Preset: Tool: <Agent>）
│   ├── claude-code/            # 仅 Claude Code
│   └── pi/                     # 仅 Pi（Orca 相关技能）
└── project-specific/           # 项目特有（Preset: Project: On-Demand，不全局部署）
```

> **电脑控制（Computer Use）边界约定**
> - **Claude Code**：使用官方内置 Computer Use，不安装第三方电脑控制 skill。
> - **Codex**：使用官方内置 `computer-use@openai-bundled` / `unified-computer-use@openai-bundled`，不安装第三方电脑控制 skill。
> - **Pi**：使用 `skills/tool-specific/pi/orca-computer-use` 与 `orca-cli`。

---

## 目录一览

### 1. 所有工具通用（`skills/universal/` · 共 10 个）
统一部署到所有已启用主力工具：`claude_code`、`codex`、`cursor`、`opencode`、`antigravity`、`pi`。

| Skill | 路径 | 标签 | 说明 | 上游来源 |
|---|---|---|---|---|
| `code-review` | `skills/universal/code-review` | `engineering`, `workflow` | 针对分支、PR、未提交改动进行 Standards + Spec 双视角代码审查 | 本仓库维护 |
| `diagnosing-bugs` | `skills/universal/diagnosing-bugs` | `engineering`, `debugging` | 复杂 Bug 与性能回归的系统化定位闭环 | 本仓库维护 |
| `git-commit` | `skills/universal/git-commit` | `engineering`, `git` | Conventional Commits 智能暂存与提交 | [github/awesome-copilot](https://github.com/github/awesome-copilot/tree/main/skills/git-commit) |
| `hallmark` | `skills/universal/hallmark` | `design`, `frontend` | 反 AI 味网页/页面设计与主题体系（含 `sloplint`/`capture`） | [nutlope/hallmark](https://github.com/nutlope/hallmark/tree/main/skills/hallmark) |
| `humanizer` | `skills/universal/humanizer` | `writing` | 去除文本中的 AI 写作痕迹 | [blader/humanizer](https://github.com/blader/humanizer) |
| `j-space` | `skills/universal/j-space` | `reasoning` | 复杂推理、长任务与跨文件一致性工作空间（SV1） | [tiger3807861189/j-space-cognition-suite](https://github.com/tiger3807861189/j-space-cognition-suite/tree/main/j-space) |
| `manage-skills` | `skills/universal/manage-skills` | `meta` | 让 Agent 通过 `skills-manager-cli` 规范管理技能库 | [xingkongliang/skills-manager](https://github.com/xingkongliang/skills-manager/tree/main/skills/manage-skills) |
| `task-tree` | `skills/universal/task-tree` | `custom`, `engineering`, `planning` | 面向仓库级开放任务的递归拆解、委派与验收 | 本仓库维护 |
| `tree-docs` | `skills/universal/tree-docs` | `custom`, `docs`, `planning` | 单一事实来源（SSOT）项目文档树构建、检索与人工验收 | 本仓库维护 |
| `ui-ux-pro-max` | `skills/universal/ui-ux-pro-max` | `design`, `frontend` | Web/Mobile/Desktop UI/UX 设计智能库（80 风格 / 194 配色 / 23 栈） | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/main/.claude/skills/ui-ux-pro-max) |

---

### 2. 某个工具特有（`skills/tool-specific/` · 共 3 个）

#### Claude Code 专属（`skills/tool-specific/claude-code/`）
| Skill | 路径 | 标签 | 说明 | 前置依赖 |
|---|---|---|---|---|
| `bombadil-ui-testing` | `skills/tool-specific/claude-code/bombadil-ui-testing` | `tool:claude_code`, `testing`, `ui` | 基于 [Bombadil](https://github.com/antithesishq/bombadil) 的 Web / Terminal 属性 fuzz 测试 | `@antithesishq/bombadil` (`v0.8.x`) + Chrome/Chromium |

#### Pi 专属（`skills/tool-specific/pi/`）
| Skill | 路径 | 标签 | 说明 | 上游来源 |
|---|---|---|---|---|
| `orca-cli` | `skills/tool-specific/pi/orca-cli` | `tool:pi`, `orca` | 通过 `orca` CLI 操作 worktree、终端、自动化与内置浏览器 | [stablyai/orca](https://github.com/stablyai/orca/tree/main/skills/orca-cli) |
| `orca-computer-use` | `skills/tool-specific/pi/orca-computer-use` | `tool:pi`, `orca`, `computer-use` | 通过 `orca computer` 后台驱动本机 GUI 窗口 | [stablyai/orca](https://github.com/stablyai/orca/tree/main/skills/orca-computer-use) |

---

### 3. 项目特有（`skills/project-specific/`）
项目特有 skill 原则上留在各自项目仓库内（`.claude/skills/`、`.codex/skills/`、`.pi/skills/`、`.agents/skills/`），不污染全局目录；通用按需项目 skill 的使用规范见 [`skills/project-specific/README.md`](skills/project-specific/README.md)。

---

## 开源上游自动同步

所有 8 个开源 skill 均在 [`manifest.json`](manifest.json) 的 `sync` 字段中绑定了官方主仓库：

- **GitHub 仓库自动同步**：已配置 [`.github/workflows/sync-upstreams.yml`](.github/workflows/sync-upstreams.yml)（每周一 `03:17 UTC` 自动运行，也支持在 Actions 页面手动 `Run workflow`），调用 `python3 scripts/sync_upstreams.py` 自动同步上游变更并提交。
- **本机 Skills Manager 同步**：本机 8 个开源 skill 均直接追踪官方主仓库，运行以下命令即可一键检查与更新：
  ```bash
  skills-manager-cli skills check --all
  skills-manager-cli skills update --all
  ```

---

## 使用 Skills Manager 安装与同步

```bash
# 安装 Skills Manager (macOS)
brew install --cask skills-manager

# 从本仓库安装单个 skill（示例）
skills-manager-cli skills install https://github.com/NIKOPACK/skills/tree/main/skills/universal/task-tree
skills-manager-cli skills install https://github.com/NIKOPACK/skills/tree/main/skills/tool-specific/claude-code/bombadil-ui-testing

# 按范围部署
skills-manager-cli skills deploy task-tree --agent claude_code --agent codex --agent cursor --agent opencode --agent antigravity --agent pi
skills-manager-cli skills deploy bombadil-ui-testing --agent claude_code
```

机器可读的分类与目标 Agent 映射见 [`manifest.json`](manifest.json)。

## License

Unless a skill states otherwise, original skills in this repository are licensed under the MIT License. Third-party skills retain their original upstream licenses and attributions (see each skill's directory and the upstream links above).
