# 维护 Atrium Skill

本文件约束插件源码维护。Atrium Skill 是薄约束层，通用工程方法直接由已安装的 Agent Skills 提供；不要复制上游技能、角色或通用清单。修改用户任务时从 [lm-mode](skills/lm-mode/SKILL.md) 进入，并遵守项目规则与当前授权。通用入口不依赖个人路径、pstack 或特定团队宿主，不增加旧版别名和自动同步。

## 向用户说明安装

介绍或协助安装时，先提示用户安装并启用 [Agent Skills](https://github.com/addyosmani/agent-skills)，确认当前环境可用后再引导安装 Atrium Skill。已有可用插件时跳过对应步骤。按用户的平台给出 [README 安装步骤](README.md#安装)，不要把 pstack 列为前置条件。未经授权不代装。

## 唯一职责

通用技能只维护 Atrium Skill 独有内容：`lm-mode` 的结果/授权约束与能力表、`lm-project` 的项目资料职责、`lm-knowledge` 的业务知识安全边界、`lm-acceptance` 的可读验收证据、`lm-archive` 的轻量交接，以及必要的共享产物和公司模式参考。新增规则先确认这些入口是否已能承接；不因一次失误增加新技能。

Agent Skills 的技能与角色通过宿主原生插件直接调用；Atrium Skill 只记录调用名、平台差异和不能被上游替代的本地约束。不要把上游 `AGENTS.md`、`using-agent-skills` 全文或 pstack 正文嵌入 Atrium Skill，也不要为兼容缺失的上游技能重写方法。pstack 只在用户点名时采用。

## 改动定位

| 行为 | 维护位置 | 核查重点 |
|---|---|---|
| Delegate 主理协作 | [主理指南](skills/delegate-organizer/SKILL.md) | 仅限获授权的主理。独立复验[回归题](skills/delegate-organizer/references/regression.md)后再替换，不打包私人记录。 |
| 用户目标、授权停点、完成条件和原生能力对照 | [入口](skills/lm-mode/SKILL.md) | 无固定顺序；只查不修、未授权不写、撤回停新动作；高风险无独立复核不通过。 |
| 上游产物与任务交接 | [唯一记录约定](skills/lm-mode/artifacts.md) | 规格、计划、测试和审查都能从同一原记录接手；项目载体优先。 |
| 新人指南与回归地图 | [项目指南](skills/lm-project/SKILL.md) | 真实入口、项目模板、相关回归证据。 |
| 知识映射、召回和写入 | [业务知识](skills/lm-knowledge/SKILL.md) | 来源/时效、目标权限、脱敏、写后回查。 |
| UAT 用例和验收证据 | [验收](skills/lm-acceptance/SKILL.md)、[报告](skills/lm-acceptance/references/test-report.md) | 业务可读、禁止项有反证、四态计数正确，提测/上线/用户验收/结项各自取证。 |
| 交接、反馈和结项 | [归档](skills/lm-archive/SKILL.md) | 唯一记录、范围与版本明确、不另建流程台账。 |
| 公司正式需求附加标准 | [公司模式](references/modes/company.md) | 只按明确触发条件适用；不扩大授权，不重复通用产物规则。 |

Agent Skills 方法与版本登记在 [UPSTREAMS.md](UPSTREAMS.md)，只维护直接调用的名称和来源，不同步上游正文。许可说明在 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 维护和验证

1. 先核对当前入口、用户批准的行为场景、改动范围和本地文件归属；复用现有评测与项目模板。
2. 最小修改唯一规则源和受影响引用。拆除技能前查全部调用方；不覆盖其他改动。
3. 更新两份插件清单、两份市场版本、README、上游登记及题库时保持版本一致；保留 `.idea` 等非目标内容。
4. 在插件根目录运行 `python3 -B scripts/check.py --expect-version <版本>`。另外按目标检查 UAT 脚本实际产物、相对链接、被删除入口残留和冻结文件清单。结构校验不证明宿主行为。
5. 新会话中由未接触答案的执行者用自然语言场景观察新版来源、原生技能/角色调用、授权行为和唯一记录交接。记录实测与未验证项，不能把静态检查报告成宿主调用通过。
6. 不安装、联网或自动更新。Git 写、分发及外部知识同步均需要各自授权。

### 主理评测资料与安装边界

主理的[独立回归步骤](evals/README.md#delegate-主理回归)使用公开题面。历史材料只保存在源仓库的 `skills/delegate-organizer/references/private/`，不要提交、复制进插件或发给盲测者。安装器可能复制整个市场目录，不能仅依赖 Git 忽略规则。更新前核实实际安装源不含该目录，使用干净的分发副本或先将私有目录安全移出并在安装后原样归位。对安装副本执行 `python3 -B scripts/check.py --root <副本目录> --distribution`，同时核对实际安装版本与文件内容。

## 后续迭代方向

- 用真实需求验证 Claude 的技能与角色、Codex 的技能选择，以及不存在 Codex 角色调用时是否按规则交接。
- 用只读、开发、撤回、高风险和公司正式场景核实 Atrium Skill 约束不漏放，也不强迫无关技能。
- 抽查上游版本时只核验技能/角色名称、适用范围和宿主发现协议是否变化；不因上游版本变动自动改 Atrium Skill。只有接口变化或真实行为证据显示约束失效时才修。
- 确有需要把 Agent Skills 角色写法适配到 Atrium Bot 时，另立需求并验证 Bot 的授权、角色存储和派发合同；本插件不提供 Bot 代码或权限。
