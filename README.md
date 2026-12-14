# LM Skills 2.3.2

用中文说明想要的结果，从 [lm-mode](skills/lm-mode/SKILL.md) 开始。LM 只补本地独有的目标、授权、验收、知识和产物约束；Agent 根据任务直接组合已安装的 Agent Skills 原生技能与可用角色，不必走固定步骤。项目规则优先。

## 安装

**先安装并启用 [Agent Skills](https://github.com/addyosmani/agent-skills)，再安装 LM Skills。** 前者提供排错、开发和测试等专业技能，后者负责根据目标选择和组合这些技能。已启用的插件和已添加的市场可以跳过相应步骤。pstack 可选。

让 Agent 协助时，可以直接说：

> 请先检查当前环境是否已启用 addyosmani/agent-skills。缺少时先指导我安装并确认可用，再指导我安装 limingzhang-atrium/lm-skills。

下面只需选择当前使用的平台。若第一步失败，请先解决 Agent Skills 的安装问题。访问受限的仓库需要先用有权限的 GitHub 账号登录。

### Claude Code

在 Claude Code 中依次输入，按提示确认安装。

```text
/plugin marketplace add addyosmani/agent-skills
/plugin install agent-skills@addy-agent-skills
```

确认 Agent Skills 已启用后，再输入：

```text
/plugin marketplace add limingzhang-atrium/lm-skills
/plugin install lm-skills@lm-skills
```

### Codex CLI

在终端执行：

```sh
codex plugin marketplace add addyosmani/agent-skills
codex plugin add agent-skills@agent-skills
```

确认 Agent Skills 已启用后，再执行：

```sh
codex plugin marketplace add limingzhang-atrium/lm-skills
codex plugin add lm-skills@lm-skills
```

新开会话，检查技能目录中能否找到两个插件各自的技能，例如 `agent-skills:using-agent-skills` 和 `lm-skills:lm-mode`。

## 直接这样告诉 Agent

| 目标 | 示例 | LM 要守的边界 |
|---|---|---|
| 澄清和确认需求 | “把导出需求整理成一份可确认的范围和方案。” | 只追问影响结果、风险或授权的缺口；列必做、禁止、必保、非目标。 |
| 开发已批准需求 | “方案已确认并授权，请实现并证明原分页没变。” | Agent 自选原生技能；不得扩写授权，按风险和项目规则验收。 |
| 只查异常 | “解释翻页漏行的原因，先只读，不要修。” | 只读定位，不写入、不重试有副作用动作；给证据和未知项。 |
| 业务咨询 | “同名单位为什么会返回两条？” | 有项目知识映射时先查并注明来源、版本和适用范围；不把代码现状说成业务确认。 |
| 建设项目指南 | “给新人一条从真实入口到相关回归的路线。” | 使用项目已有文档位置，基于真实代码和验证入口。 |
| 复核交付 | “按最终版本说明通过、失败、未测和上线依据。” | 禁止项要有反证；高风险缺独立复核不得判通过。 |
| 归档 | “只把已验收的范围和遗留写回原记录。” | 更新唯一任务记录；不把验收推定为提测、上线或结项。 |

## Delegate 主理

[delegate-organizer](skills/delegate-organizer/SKILL.md) 供已获授权的 Atrium Delegate 主理使用。它根据任务选择技能，向会议成员交代范围和限制，并分别核对业务结果和技能使用证据。普通对话和 Worker 无需加载它。

Claude Code 的插件入口为 `/lm-skills:delegate-organizer`。Codex 可在 `/skills` 中选择 `lm-skills:delegate-organizer`。手动选择技能不会授予主理权限。

主理手册和[回归题](skills/delegate-organizer/references/regression.md)由本仓库统一维护。历史答卷与题面分开保存，见[评测说明](evals/README.md#delegate-主理回归)。

## 上游能力与平台

[Agent Skills](https://github.com/addyosmani/agent-skills) 需要在宿主中可用。Claude Code 用户可输入 `/agent-skills:<skill-name>`，Codex CLI 或 IDE 用户可通过 `/skills` 或 `$` 选择目录中的技能。模型也能按意图自主选用，具体方式见 [lm-mode](skills/lm-mode/SKILL.md)。五个 `agents/` 专业角色由 Claude Code 支持；Codex 的 Agent Skills 插件只装载 `skills/`。LM 不复制上游技能正文或角色文件。上游技能缺失时如实说明能力缺口，不仿写一份替代流程。

[pstack](https://github.com/cursor/plugins/tree/main/pstack) 仅在用户点名时使用。其多数技能禁用模型自动调用。插件清单、上游来源和版本见 [UPSTREAMS.md](UPSTREAMS.md)。公司模式只在用户明确要求或项目规则明确适用时读取[公司模式](references/modes/company.md)；模式不增加权限。

## 业务用例与验收报告

用例和报告从业务场景说明数据、操作、预期、实测、差异和证据。按需采用 [UAT 用例格式](skills/lm-acceptance/references/uat-format.md)；XMind 是 Markdown 的可选展示件：

```sh
python3 skills/lm-acceptance/scripts/create_xmind.py <markdown> [-o <output.xmind>]
```

自动验收、用户验收、提测、上线和结项分别取证。报告格式及四态计数见 [测试报告约定](skills/lm-acceptance/references/test-report.md)。

## 知识与任务交接

有明确项目知识映射时，先用 [lm-knowledge](skills/lm-knowledge/SKILL.md) 只读查用并给出来源和时效。交付、反馈或换人时用 [lm-archive](skills/lm-archive/SKILL.md) 更新原任务。可复用结论先留作候选，知识库目标、写入授权和副作用明确后才写入，并用原问法回查。[产物约定](skills/lm-mode/artifacts.md)要求上游规格、计划、测试和审查结果汇入或链接到同一任务记录，状态首行交代版本、下一步和负责人。

## 安装后的检查

在宿主新会话里确认所读的 LM Skills 版本和来源；再用真实请求观察上游技能选择、授权边界和任务记录交接。结构检查不是行为验收。

离线检查：Python 3.10+ 与 PyYAML。

```sh
python3 -B scripts/check.py --expect-version 2.3.2
```

该命令检查清单、技能前言、包内相对链接和正反题覆盖；不会执行模型，也不能证明宿主发现或业务结果。
