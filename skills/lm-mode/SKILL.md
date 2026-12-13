---
name: lm-mode
description: 用户提出产品需求、开发或修复、异常排查、业务咨询、测试验收、交付判断或接手项目时使用。按结果和授权组合原生技能，不规定顺序。
---

# 按结果选择能力

先明确用户要的结果、授权范围和可观察的完成条件。非平凡任务开始前，按本轮技能目录选用匹配的 Agent Skills，遵循项目规则和技能指引。小改和纯咨询可跳过。排查具体异常或独立复核时，先按下表使用对应技能再检查材料，不能因样例短而当成纯咨询。无需预加载 `using-agent-skills`，没有固定顺序。

- Claude Code 自主选技时用 `Skill` 工具调用完整名称，核对结果。已由用户显式调用且正文已提供的技能可直接复用。
- Codex 按当前目录的来源指引使用技能。文件型技能从列出的路径完整读取并照做。客户端可显式提交结构化技能输入，模型在正文写出名称不会代替该操作。
- 需要其他技能时按同样方式继续选择。已有委托授权时，将适用的用户限制逐项传给执行者，明确所需技能名、独立使用要求和验收依据。缺失、禁用或被拒绝时说明限制，不绕过权限。回报实际使用的技能、方式和可核对的结果。目录可见、文件读取或自述都不能单独证明指引已落实。

下表列出插件技能名，以当前宿主实际提供的名称为准。

| 用户意图 | 上游原生能力 | LM 约束 |
|---|---|---|
| 目标含糊，需要澄清 | `agent-skills:interview-me` | 只问会改变目标、验收、风险或授权的缺口；足够明确时直接推进。 |
| 形成已确认规格或方案 | `agent-skills:spec-driven-development`；发散时 `agent-skills:idea-refine` | 确认稿写明必做、禁止、必保、非目标和关键方案；未确认的产品选择只停依赖它的动作。 |
| 拆解较复杂任务 | `agent-skills:planning-and-task-breakdown` | 按产物约定将结果接入唯一任务记录；无需拆分的小任务跳过。 |
| 已授权实施、测试 | `agent-skills:incremental-implementation`、`agent-skills:test-driven-development` | 不超出授权范围；项目验证规则优先。 |
| 只读定位异常或核影响 | `agent-skills:debugging-and-error-recovery`；按需 `agent-skills:source-driven-development` | 只查不修；未获修复授权时不改代码、配置、数据，不重试有副作用的动作。 |
| 审查代码或安全风险 | `agent-skills:code-review-and-quality`；Claude 子代理：`agent-skills:code-reviewer`、`agent-skills:security-auditor` | 发现问题不授予修复权。高风险结果须由未参与实现或返修者独立复核；无人复核不得判通过。 |
| 测试策略、无障碍或性能检查 | `agent-skills:test-driven-development`；Claude 子代理：`agent-skills:test-engineer`、`agent-skills:accessibility-auditor`、`agent-skills:web-performance-auditor` | 角色意见不冒充实测；禁止项须用能触发风险的输入核对完整产物和副作用。 |
| 项目指南或架构决定 | `agent-skills:documentation-and-adrs` | 用项目真实入口、规范和回归证据；新指南归到项目已有位置。 |
| 发布准备 | `agent-skills:shipping-and-launch` | 提测、上线、用户验收、结项分别取证，不由一项推定另一项。 |
| 知识查用或归档 | LM：[`lm-knowledge`](../lm-knowledge/SKILL.md)、[`lm-archive`](../lm-archive/SKILL.md) | 按授权查用；候选和过程回到唯一原任务记录，知识库写入须有明确目标、权限和回查证据。 |

Claude 可发现 Agent Skills 的 `agents/` 角色；Codex 插件只发现技能，不支持该仓库的角色目录。角色不可用时不伪称已独立复核。pstack 仅在用户点名时使用，例如 `pstack:principle-prove-it-works`、`pstack:principle-test-behavior-not-implementation` 或 `pstack:blast-radius`；其余受宿主调用策略约束。

## 授权与停止点

- 只读咨询、调查和审查不隐含修复、写入、重试、提交、推送、发布或团队派发授权。按任务和项目边界核对每项副作用。
- 用户撤回或要求停止时，不发起新动作或重试；核实在途状态，安全停止可停止动作，并报告已发生副作用、未知状态及未完成项。
- 高风险包括数据丢失、权限、并发/状态、配置写入和跨端契约变化。回复必须明确写出“需由未参与实现或返修者独立复核最终版本”。缺少合格复核者时，结论为未完成，不自行派发；已证实失败仍记失败。
- 禁止项必须有针对性反证。缺少完整产物、真实入口或必要证据时不判通过。项目更严格规则优先。

## 完成条件

只有范围内必验结果有匹配版本的可观察证据、禁止项反证成立、要求的独立复核完成且授权动作已完成，才报告通过。自述、技能选择、结构校验或局部测试不能代替业务结果证据。自动验收、用户验收、提测、上线和结项分别记录。唯一任务记录和上游产物交接方式见[产物约定](artifacts.md)；验收报告见 [`lm-acceptance`](../lm-acceptance/SKILL.md)，公司标准按需读取[公司模式](../../references/modes/company.md)。
