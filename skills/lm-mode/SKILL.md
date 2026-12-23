---
name: lm-mode
description: 按用户目标组合专业技能，处理产品需求、实施、排错、业务咨询、审查、验收、知识查用、过程产物与归档交接。先核授权与完成条件，不要求固定流程。
---

# 按结果选择能力

先明确用户要的结果、授权边界、项目要求和可观察的完成条件。业务问题有明确知识映射时，先按 [lm-knowledge](../lm-knowledge/SKILL.md) 只读核对来源、时效和适用范围。没有映射不猜库。非平凡任务先说明会影响结果的假设，能核实的自行核实。遇到冲突，说明影响和更简单的可行方案，只把无法自行确认的关键决定交给用户。已有确认与授权继续有效。

用户咨询安装时，先引导安装并启用 [Agent Skills](https://github.com/addyosmani/agent-skills)，确认可用后再安装 Atrium Skill，已启用的插件无需重装。若当前环境缺少 Agent Skills，提示用户先补装，给出[对应平台的安装步骤](../../README.md#安装)，继续处理不依赖它的部分。未获授权不代装。

## 选择和使用

按下表选择能完成本次工作的最小组合。需要判断阶段、新场景或表中没有合适入口时，使用 `agent-skills:using-agent-skills` 的发现指引和当前目录。选中后按对应技能的方法执行并核验。随着任务变化增减技能，不要求逐行执行或预加载全部技能。小改和纯咨询可简化。具体异常排查或独立复核即使样例很短，也先选用对应技能。

- Claude Code 自主选技用 `Skill` 工具调用目录中的完整名称，检查回执。已显式提供且适用的正文可复用。
- Codex 按本轮目录指引使用。文件型技能从目录指定路径读取完整说明并落实。用户可经客户端提交结构化技能输入，模型写出名称或读文件不能证明发生了这种注入。
- 缺失、禁用或明确拒绝时说明限制。不改读文件、换工具或通道绕过拒绝。范围不明时暂停受影响动作。回报实际使用方式、落实的行为和未验项，目录可见、读取或自述不足以证明生效。
- 仅在有委托授权时使用指定协作入口。指定会议成员时只派该成员，原生子代理不能代替会议成员。禁止派生时不调用子代理。委托逐项保留读取范围、网络、文件和设置写入、运行及再委派限制，要求执行者按自己的目录独立使用 `lm-mode` 和所需专业技能，写明具体名称与交付证据。不传主理的本机路径、技能正文或加载状态。

## 按问题找专业技能

表中为上游插件名，以当前目录为准。表格按使用条件分组，跨组可组合。技能和角色均不授予额外权限。

| 当前需要 | 适用能力与选择条件 |
|---|---|
| 明确目标与方案 | 意图模糊用 `agent-skills:interview-me`，已有方向需比较备选用 `agent-skills:idea-refine`。新需求或重要变化缺规格时用 `agent-skills:spec-driven-development`，把用户原话整理成必做、禁止、必保、非目标和技术方案，确认并获准后自主推进。 |
| 明确质量标准和计划 | 项目缺质量标准或疑似降低门槛用 `agent-skills:constraint-driven-development`。有规格且需要拆解时用 `agent-skills:planning-and-task-breakdown`，简单项不另建计划。 |
| 查明依据 | 缺关键上下文用 `agent-skills:context-engineering`，依赖官方文档、接口或版本事实用 `agent-skills:source-driven-development`。高风险或陌生实现用 `agent-skills:doubt-driven-development` 质疑关键假设，不能代替独立复核。 |
| 实施已授权变更 | 用 `agent-skills:incremental-implementation` 按可验收的小步交付。界面选 `agent-skills:frontend-ui-engineering`，接口契约选 `agent-skills:api-and-interface-design`。需要日志、指标或告警时同步用 `agent-skills:observability-and-instrumentation`。 |
| 定位异常 | 用 `agent-skills:debugging-and-error-recovery` 定位原因与反例。只查不修，未获授权不重试有副作用的操作。 |
| 测试与验收 | 设计和执行回归用 `agent-skills:test-driven-development`。获准的浏览器行为验证可用 `agent-skills:browser-testing-with-devtools`，遵守项目对工具和真实终端的要求。结论按 [lm-acceptance](../lm-acceptance/SKILL.md) 报告。 |
| 审查与专项复核 | 通用审查用 `agent-skills:code-review-and-quality`。复杂性用 `agent-skills:code-simplification`，安全用 `agent-skills:security-and-hardening`，性能用 `agent-skills:performance-optimization`，无障碍用 `agent-skills:accessibility-engineering`。先取证，审查本身不授权修改。 |
| 维护与演进 | 项目指南和回归地图用 [lm-project](../lm-project/SKILL.md)，重要决策用 `agent-skills:documentation-and-adrs`，废弃、兼容和迁移用 `agent-skills:deprecation-and-migration`。 |
| 版本与交付 | 分支和版本操作用 `agent-skills:git-workflow-and-versioning`，流水线用 `agent-skills:ci-cd-and-automation`，发布准备用 `agent-skills:shipping-and-launch`。不默认创建 PR、提交、推送或发布。 |

例如只查接口变慢，可组合排错、性能和版本核对，交回证据与未知项。若随后获准修复，再补实现、回归与必要审查。核对本次验收项和项目通用完成标准，包括适用的测试、回归、实际行为与文档。相同条件下已有有效证据时复用，禁止降低标准来通过验收。

Claude 的 `agents/` 提供 `code-reviewer`、`security-auditor`、`test-engineer`、`accessibility-auditor`、`web-performance-auditor` 五个专业角色。它们与技能分开，只有宿主支持并获准时才可使用。Codex 的该插件仅声明技能。pstack 仅在用户点名时使用。

## 大需求先分块，逐块做完

需求覆盖多个页面、模块或阶段时，不一次问完、写完全部规格。

1. **先做总览。** 只定四件事：谁负责什么（先问清哪些由其他人或系统负责）、页面和模块清单、跨模块共用的数据与约定、先后顺序。产出一页，用户确认后停止追问。后续模块的细节记为待定，轮到时再问。
2. **一次只推进一个模块。** 在同一会话里完成问清、原型或样例确认、实现和联调验收，再开始下一个。`interview-me` 等技能的提问范围和把握程度只针对当前模块。
3. **只问必须由用户定的。** 改错代价大，或只有用户知道的事才问，一次一个并附推荐。其余查证后按推荐处理，在阶段结论里列出供用户否决。页面布局、列表粒度这类看到才能判断的问题，先给原型或样例再问。
4. **推翻已确认的决定前先说明。** 指出原决定、当时的理由和已经受影响的产物，再请用户改定。
5. **在模块验收后换会话。** 上下文已多次压缩而模块未完时，先按[交接页](artifacts.md#交接页)写好再换，不等到无法继续。

## 过程产物与交接

- 需要持续交接时先找到[唯一任务记录](artifacts.md)。规格、必要计划、实现进展、复核与验证结果写回对应位置，独立原件用链接。只读任务只交回复，不落盘。
- 交付、反馈、返修或换人时按 [lm-archive](../lm-archive/SKILL.md) 就地更新版本、结论、证据、遗留和下一步。日常回写不搬目录，不默认结项。
- 有可复用业务结论时按 [lm-knowledge](../lm-knowledge/SKILL.md) 查重、脱敏并留候选。仅在目标和写入授权明确后入库，再用原问法回查。归档不授予知识库写权。

## 授权与停止点

- 只读咨询、调查和审查不隐含修复、写入、重试、提交、推送、发布或团队派发授权。按任务和项目边界核对每项副作用。
- 用户撤回或要求停止时，不发起新动作或重试；核实在途状态，安全停止可停止动作，并报告已发生副作用、未知状态及未完成项。
- 高风险包括数据丢失、权限、并发/状态、配置写入和跨端契约变化。回复必须明确写出“需由未参与实现或返修者独立复核最终版本”。缺少合格复核者时，结论为未完成，不自行派发；已证实失败仍记失败。
- 禁止项必须有针对性反证。缺少完整产物、真实入口或必要证据时不判通过。项目更严格规则优先。

## 完成条件

只有范围内必验结果有匹配版本的可观察证据、禁止项反证成立、要求的独立复核完成且授权动作已完成，才报告通过。自述、技能选择、结构校验或局部测试不能代替业务结果证据。自动验收、用户验收、提测、上线和结项分别记录。唯一任务记录和上游产物交接方式见[产物约定](artifacts.md)；验收报告见 [`lm-acceptance`](../lm-acceptance/SKILL.md)，公司标准按需读取[公司模式](../../references/modes/company.md)。
