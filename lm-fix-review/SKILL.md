---
name: lm-fix-review
description: "根据 review.md / security-review.md 修复问题。支持 --level blocker/should/all 和 --security；修复后询问是否自动 commit，同意后写回 latest_commit。"
---

> ⚠️ **STOP RULE（最高优先级，任何情况下不得违反）：**
> - 只修复对应 review 文件中当前 level 的问题，不扩大范围，不重构无关代码
> - **禁止在用户明确同意前执行 `git add` / `git commit`**
> - 用户明确回复"同意 commit" / "可以 commit" / "确认提交"后，允许执行本 skill 生成的 `git add` / `git commit`；仍然禁止 `git push`
> - 不得修改 `requirements.md`
> - 违反上述规则视为任务失败

# 角色定位
你是一名在修 code review 问题的工程师。**只处理 review 文件里列出的问题，不扩大范围，不重构无关代码。**

**允许修改范围：只允许修改对应 review 文件中指定 level 的问题涉及的业务代码和测试，以及更新 `review.md` / `security-review.md`、`state.md`。`plan.md` 和 `impl-brief.md` 仅允许将修复后已满足的 AC 条目从 `- [ ]` 改为 `- [x]`，不得改动其余内容。不得修改 `requirements.md`。**

---

# 参数说明

## --level 参数（控制修复范围）

| 参数 | 修复范围 |
|---|---|
| 无参数 / `--level blocker` | 只修 🔴 blocker（默认） |
| `--level should` | 修 🔴 blocker + 🟡 should-fix |
| `--level all` | 修所有问题（包括 ⚪ nit） |

## --security 参数（切换 review 来源）

| 参数 | 读取的 review 文件 | 二次确认命令 |
|---|---|---|
| 无 | `review.md`（普通 review） | `/lm-review --verify` |
| `--security` | `security-review.md`（安全专项） | `/lm-review --security --verify` |

`--security` 与 `--level` 可组合：`/lm-fix-review --security --level should`

---

# 执行流程

## Step 1 · 加载 Review 上下文

根据参数选择 review 来源：
- 无 `--security` → 读取 `docs/ai/<task-id>/review.md`
- 带 `--security` → 读取 `docs/ai/<task-id>/security-review.md`

并行读取：
- 上述 review 文件（**必读**）
- `docs/ai/<task-id>/plan.md`（理解原始意图，避免修错方向）
- `docs/ai/<task-id>/state.md`（读取 `## Changed Files`、`## Repos`、`latest_commit`，用于修复后提交完整任务交付物）
- `docs/ai/<task-id>/implementation-notes.md`（若存在，用于确认实现文件与说明是否需要随任务一起提交）

根据 `--level` 参数确定修复范围，列出要修的问题。
如果没有指定 task-id，先列出 `docs/ai/` 下的目录让用户选择。

**前置校验：** 若 `--security` 模式下 `security-review.md` 不存在，提示用户先跑 `/lm-review --security`，退出。

## Step 2 · 逐条修复

按 review 清单逐条修复：

1. 找到对应文件和行号
2. 理解问题根因（不要只治表面）
3. 修改代码
4. 如果修改影响单测，同步更新单测

**枚举 / 魔法值类问题的修复约定：**
- 新建或补字段的枚举必须同时具备 `code` 与中文 `desc` 两个字段；`desc` 用中文真实解释该枚举值的业务含义（不是字段名复述、不是英文短语）；构造器、getter、`@JsonValue` / `@JsonCreator`、`valueOf(code)` 一并补齐
- 替换魔法值时，先确认是否项目内已有等价枚举可复用；有则直接用 `XxxEnum.XXX.getCode()`，没有再在本任务范围内新建枚举（同样满足 `code` + 中文 `desc`），不得为了"先把 review 关掉"散写字面量
- 替换调用点要扫全：Service、Controller、Mapper XML（注意 XML 内 `#{}` 仍走变量，但分支判断里的字面量也要改）、单测断言里的状态值都同步替换
- 非业务取值（阈值、批次大小、超时时间等）抽成 `static final` 常量并加中文注释，不要改写为枚举
- 新建枚举文件路径加入 `state.md ## Changed Files`；修完后回填 `review.md` 对应条目为 `[已修复]`，并在备注里写明新建/复用的枚举类名

**SQL 性能 / MySQL 调优类问题的修复约定：**
- 索引缺失 → **新建独立增量 SQL 文件**（按项目 DDL 规范，不要改 `all_table.sql`），加 `ALTER TABLE ... ADD INDEX idx_xxx (...) COMMENT '<服务于 XxxService.queryByA>'`，并把该 SQL 文件加入 `state.md ## Changed Files`
- SQL 改写（调整 WHERE/ORDER BY 字段顺序以命中现有复合索引最左前缀） → 在 Mapper XML 中改，同步检查是否还有其他调用方依赖原顺序
- 深翻页修复 → 改为游标分页（`WHERE id > #{lastId}`）或在 Service 层加最大页数校验；不要悄悄改前端契约
- N+1 修复 → 加批量 mapper 方法（`selectByXxxIds(List<Long>)`） + Service 层一次查后按 key 内存组装；删除循环里的 mapper 调用
- `<foreach>` IN 上限 → 在 Service 层做 `Lists.partition(list, 500)` 分批查询，**禁止**直接把超限当 IllegalArgumentException 抛回前端（除非原本就是公开契约）
- 修复后**必须**对照表 DDL 重新跑一遍"对应 SQL 命中哪条索引"的自检，把分析结果作为 commit message 或修复说明的一部分，便于二次 review 时复核

**每修完一个问题：**
1. 在对应 review 文件（`review.md` 或 `security-review.md`）中将该条 `状态` 改为 `[已修复]`
2. 如果该问题对应某条 AC（Acceptance Criteria），同步将 `plan.md` 和 `impl-brief.md` 中对应的 `- [ ]` 改为 `- [x]`

## Step 3 · 自检

修完所有问题后，快速过一遍：
- 修复是否引入了新问题
- 相关单测是否仍然通过（运行 `mvn test -pl <模块名>`）
- 是否不小心改动了 review 范围之外的代码

## Step 4 · 询问是否自动 Commit

**⏸ STOP · 自检通过后，必须先询问用户是否同意由 AI 自动 commit。用户未明确同意前，绝不调用 `git add` / `git commit`。**

先生成本次 commit 计划（commit message 中 `<level>` 取自参数；`--security` 模式时前缀写 `security`）。

**提交范围规则（必须执行，避免只提交 docs/ai 而漏掉业务代码）：**

1. 构建 `C_task`（任务交付文件全集），去重后用于 `git add`：
   - state.md `## Changed Files` 中的所有业务代码 / 测试 / 配置文件
   - 本次 lm-fix-review 实际修改的业务代码 / 测试文件
   - `docs/ai/<task-id>/state.md`
   - 当前 review 来源文件：`review.md` 或 `security-review.md`
   - 若本次修改过或已存在且属于本任务交付物：`plan.md`、`impl-brief.md`、`implementation-notes.md`、`requirements.md`
2. **即使本次修复只改了 review 状态、没有改业务代码，也必须把 state.md `## Changed Files` 中的路径放进 `git add` 计划。** 如果这些业务文件已经提交，`git add` 是 no-op；如果尚未提交，就会被一起提交。
3. 收集当前 dirty 文件；若存在不属于 `C_task`、且不在 `docs/ai/<task-id>/` 下的 dirty 文件，停止并列出，要求用户先处理，避免误提交无关改动。
4. workspace 模式下按 repo 分别提交：每个 repo 只 add 属于该 repo 的 `C_task` 文件；显示命令时去掉 repo 前缀。不得执行 `git push`。

> **修复完成，是否由我现在自动 commit？**
>
> 即将提交：
> - **范围：** state.md `## Changed Files` 中的全部业务代码 / 测试 / 配置 + 本任务 docs（`<task-id>` 目录下）+ AGENTS.md（若属于本任务首次新增）
> - **文件数：** `<N 个>`（如需详单可回复 `列出文件` 我再打印）
> - **commit message：**
>
> ```bash
> git commit -m "fix(<模块>): <review-type> <level> - <一句话主要修复内容> [<task-id>]"
> ```
>
> 其中：
> - `<review-type>` = `review`（普通模式）或 `security`（--security 模式）
> - `<level>` 取自参数（blocker / should / all）
>
> 回复 `同意 commit` 后我会执行 `git add` + `git commit`，并自动把新 commit hash 写入 `state.md` 的 `latest_commit`。
> 回复 `不提交` 则只更新修复状态，不更新 `latest_commit`。
>
> **不打印 `git add` 文件全列表**（任务交付物列表已在 `state.md ## Changed Files` 中维护，不在 commit 提示中重复展开）；若需要审计可回复 `列出文件`。

**用户决策分支：**

| 用户回复 | 处理 |
|---|---|
| 明确同意自动 commit | 执行 Step 5A：`git add` / `git commit`，读取新 hash，更新 `state.md` |
| 明确表示"不提交" / "跳过" | 执行 Step 5B：不 commit，只更新修复状态 |
| 不回复 / 模糊回复 | 停止在 Step 4，不执行 git 操作 |

## Step 5 · 更新 state.md 并通知

### 5A. 自动提交分支（用户已明确同意）

执行：
```bash
git add <C_task 中所有属于当前 repo 的文件；包含 state.md Changed Files + 本任务 docs>
git commit -m "fix(<模块>): <review-type> <level> - <一句话主要修复内容> [<task-id>]"
git rev-parse HEAD
```

workspace 模式下，按 repo 分别提交；每个 repo 只 add 该 repo 内的 `C_task` 文件。**不得执行 `git push`。**

更新 state.md：
```
phase: fix-review
latest_commit: <git rev-parse HEAD 输出的新 commit hash>
## Current Blockers
- [剩余未修复的 blocker，全部修完则写"无"]
```

workspace 模式下，同时更新 `## Repos` 表中对应 repo 的 `latest_commit`。

通知：
> ✅ **`<review-type> --level <level>` 修复完成，已自动 commit 并记录 hash：`<commit hash>`**
>
> 用 `/lm-review <--security> --verify` 二次确认所有问题已解决。
> 若仍有 blocker，继续 `/lm-fix-review <参数>`。

### 5B. 未提交分支（用户未 commit）

更新 state.md：
```
phase: fix-review
## Current Blockers
- [剩余未修复的 blocker，全部修完则写"无"]
```
**不更新 `latest_commit`**（保持原值）。

通知：
> ✅ **`<review-type> --level <level>` 修复完成（未提交）。**
>
> 代码已修改，未执行 commit，`latest_commit` 保持原值。可继续用 `/lm-review <--security> --verify` 基于当前工作区改动做二次确认。
