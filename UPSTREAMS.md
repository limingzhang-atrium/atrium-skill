# 直接调用的上游能力与版本

本文件登记 LM 2.2 直接依赖的上游名称、版本和宿主发现方式，不复制或改写其技能、角色或 reference 正文。运行前确认宿主确实安装并启用了相应插件；不可发现时说明缺口，不仿造上游能力。

## Agent Skills

- 来源：本机核对的 `addyosmani/agent-skills` 0.6.19；MIT，原提交 `57d90c8b288b6d87787e6451f24af6e095ef4488`。
- 插件技能按当前宿主目录中的完整名称选择，例如 `agent-skills:interview-me`。用户入口见 [README](README.md)，模型自主选用方式见 [lm-mode](skills/lm-mode/SKILL.md)。
- LM 入口直接提及的技能：`using-agent-skills`（发现时按需，不预加载全文）、`interview-me`、`idea-refine`、`spec-driven-development`、`planning-and-task-breakdown`、`incremental-implementation`、`test-driven-development`、`debugging-and-error-recovery`、`source-driven-development`、`code-review-and-quality`、`documentation-and-adrs`、`shipping-and-launch`。
- Claude `agents/` 角色：`code-reviewer`、`security-auditor`、`test-engineer`、`accessibility-auditor`、`web-performance-auditor`。Codex 插件接入只声明 `skills/`，不声明这些角色。
- Agent Skills 自有 references 由上游技能在需要时加载；LM 不拷贝其通用验收、测试、安全、性能或协作清单。

## pstack（显式点名）

- 来源：本机缓存 `cursor-plugins/pstack` 0.15.51；MIT。该缓存没有可核实的上游提交号。
- 调用名为 `pstack:<skill-name>`。只在用户点名时采用，例如 `principle-prove-it-works`、`principle-test-behavior-not-implementation`、`blast-radius`。
- 本机版本的 60 个技能中，59 个将 `disable-model-invocation` 设为 `true`；不能依赖模型自动挑选。

## 更新核查

跟进上游时重新核对来源版本、可调用名称和 Claude/Codex 的实际插件合同。只更新本登记中的名称/版本/宿主事实以及因真实失效而需要的 LM 专属约束；不自动同步、不复制正文、不把版本变化本身当作更新 LM 的理由。
