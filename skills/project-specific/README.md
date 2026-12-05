# Project-Specific Skills (`scope:project-specific`)

项目特有的 skill 遵循以下原则：

1. **隔离边界**：不全局部署到任何 Agent 的用户目录（如 `~/.claude/skills`、`~/.codex/skills`），避免跨项目误触发。
2. **存放方式**：
   - **私有/业务项目专属 skill**：保留在对应项目仓库内的 `.claude/skills/`、`.codex/skills/`、`.pi/skills/` 或 `.agents/skills/` 中，不提交到本公开仓库。
   - **可公开复用的按需项目 skill**：放入本目录 `skills/project-specific/<skill-name>/`，在 Skills Manager 中归入 `Project: On-Demand` Preset，按需注入指定项目。

## 通过 Skills Manager 按需部署到单个项目

```bash
# 1. 注册项目工作区
skills-manager-cli projects add /path/to/your-project

# 2. 仅将指定 skill 部署到该项目的对应 Agent 目录
skills-manager-cli projects deploy /path/to/your-project <skill-name> --agent claude_code

# 3. 查看项目内已部署与项目自带的 skill
skills-manager-cli projects show /path/to/your-project
```
