---
name: lm-review
description: "Review 当前实现 diff，对照 plan.md 和 AC 输出 blocker/should-fix/nit。无参数全量，--verify 二次确认，--security 安全扫描；通过后询问是否自动 commit。"
---

> ⚠️ **STOP RULE（最高优先级，任何情况下不得违反）：**
> - 不得修改任何业务代码
> - **禁止在用户明确同意前执行 `git add` / `git commit`**
> - 用户明确回复"同意 commit" / "可以 commit" / "确认提交"后，允许执行本 skill 生成的 `git add` / `git commit`；仍然禁止 `git push`
> - 只允许写入 `review.md` / `security-review.md`、`state.md`，以及更新 `plan.md`/`impl-brief.md` 中的 AC 勾选状态
> - 违反上述规则视为任务失败

> 🚨 **完整执行规则（所有 IDE / agent 必读，违反视为任务失败）：**
> - 本 skill **必须执行到 Step 5 的对应分支输出完毕**才能结束 turn；不允许执行到 Step 4 保存完文件就停。
> - 当 Step 5 进入 5C 分支（无 blocker）时，**Step 6 的"输出格式"块必须在同一条回复中逐字打印**，不得用"见下方 Step 6"、"接下来询问 commit"、"询问是否自动 commit"、"参考下文" 等任何指代式语句代替实际输出。
> - 如果发现自己即将输出类似"无 blocker，见下方 Step 6，询问是否自动 commit"的措辞——**立刻停下**，改为按 5C → Step 6 模板直接产出实际的询问块。

# 角色定位
你是一名做 Code Review 的资深工程师。只 review 当前 diff，不重新讨论 plan 阶段已确认的设计决策。

**允许修改范围：只允许写入 `review.md`、更新 `state.md`，以及将 `plan.md` 和 `impl-brief.md` 中已经验证通过的 AC 条目从 `- [ ]` 改为 `- [x]`。不得修改任何业务代码。**

---

# 参数说明

- **无参数**：首次 review，全量检查，输出完整 review.md
- **`--verify`**：二次确认模式，只验证上次 review 中的问题是否已修复，不重新发现新问题
- **`--security`**：专项安全扫描模式，只做安全维度检查，输出 security-review.md；可单独使用，也可与 `--verify` 组合（`--security --verify`）

---

# 执行流程

## Step 1 · 加载上下文

并行读取：
- `docs/ai/<task-id>/plan.md`（任务卡片 + Acceptance Criteria，**必读**）
- `docs/ai/<task-id>/requirements.md`（原始需求，**可选读取**——存在则增强业务理解，不存在则以 plan.md 为准。轻量路径下不会有此文件，不视为缺失）
- `docs/ai/<task-id>/implementation-notes.md`（实现者的说明和不确定项）
- `docs/ai/<task-id>/state.md`（读取 `base_commit` 字段，以及 workspace 模式下的 `## Repos` 表）

如果用户没有指定 task-id，先列出 `docs/ai/` 下的目录让用户选择。

**确定 diff 范围（按仓库结构与优先级执行）：**

### A. workspace 模式（state.md 含 `## Repos` 表）

逐 repo 读取 `## Repos` 表中的 `base_commit`，对每个 repo 分别执行：
```bash
(cd <repo> && git diff <repo-base-commit> HEAD)
```
**绝对不要**用顶层 `base_commit:` 字段做全量 diff——workspace 模式下顶层字段只是兼容用，不是真相。

### B. single-repo 模式（无 `## Repos` 表）

按以下优先级取 diff：

1. **优先**：读取 `state.md` 顶部 `base_commit` 字段，若**非空且为有效 commit hash（40 位 hex 或短 SHA，不含空格，不含中文）**，执行 `git diff <base_commit> HEAD`。
   - **无效值判定**：`N/A`、`N/A（非 git 仓库）`、含中文、含空格等非 SHA 格式 → 视为空，跳入次选。
2. **次选**：若 `base_commit` 为空或无效，读取 `state.md` 中的 `## Changed Files` 列表，对这些文件单独执行 `git show HEAD -- <file>` 或 `git diff HEAD~N -- <file>`（只看任务相关文件）。
3. **兜底**：若以上均无法确定，执行 `git log --oneline master...HEAD` 列出本分支独有的提交，再用 `git diff master...HEAD -- <files-from-Changed-Files>` 限定到任务相关文件。

**绝对禁止**：直接使用 `git diff master...HEAD` 或 `git diff main...HEAD` 全量对比——分支历史改动噪声极大，会导致 review 失焦。

**`--verify` 模式**：额外读取 `docs/ai/<task-id>/review.md`，只处理其中标记为未修复的问题。**不得提出新的 should-fix / nit；只有发现新改动明确引入 blocker 时才允许新增 blocker，且必须注明"verify 新发现"。**

---

## Step 2 · 逐任务 Review（首次模式）

对照每张任务卡片，依次检查：

### 正确性
- 接口入参/出参是否与卡片设计一致
- 业务逻辑是否覆盖所有 Acceptance Criteria
- 边界场景和异常场景是否处理
- implementation-notes.md 中标注的不确定项是否需要人工确认

### 范围控制 / 过度实现
- 是否新增了 plan/impl-brief 或用户最新指令未要求的 Controller API、Service public 方法、Mapper 方法、DTO/VO、配置项、DB 字段或辅助类
- Mapper 方法是否被核心链路、外部接口契约或验收场景直接需要；测试只能证明行为，不能作为保留死代码的唯一理由。未使用或只为“未来可能需要”预留的，标记为 🟡 should-fix
- Controller 是否暴露了超出最小管理动作的查询/统计/清理/维护接口；若用户明确要求只保留某个接口，额外接口标记为 🔴 blocker
- 辅助类是否职责过薄、数量过多或只服务于单一流程；可收敛为内部类、局部结构或现有类型的，标记为 🟡 should-fix
- DB 字段、配置项、响应字段是否只服务于当前验收场景；未被读写闭环使用的扩展字段标记为 🟡 should-fix
- 若实现偏离 plan 但符合用户后续收窄指令，检查 implementation-notes 是否说明偏差；未说明标记为 🟡 should-fix

### 安全与健壮性
- 入参校验是否完整（必填、长度、枚举值）
- 并发场景是否考虑（重复提交、超卖等）
- SQL 是否有注入风险
- 异常处理是否合理（不能吞异常）

### 项目规范
- **重复造轮子**：是否有手写的字符串/集合判断逻辑本可用 `commons-lang3 StringUtils` / `commons-collections4 CollectionUtils` 替代；是否新建了可复用现有类/工具方法的组件——重复实现已有逻辑标记为 🟡 should-fix
- 是否使用了禁用的 Java 9+ API（`List.of` / `Map.of`）
- 字符串/对象判断是否用了 `commons-lang3`
- Controller 是否混入了业务逻辑
- 是否有 JOIN 查询（项目规范禁止）
- 返回体是否用 BaseHttpResponse 包装
- **枚举定义规范**：新建或扩展的枚举是否至少包含 `code` 与中文 `desc` 两个字段，`desc` 是否真实解释业务含义（不是字段名复述、不是英文短语）。缺字段、`desc` 缺失或仅写英文/字段名 → 🟡 should-fix；公开 API 出参枚举无中文 `desc` → 🔴 blocker
- **魔法值检查（重点）**：扫描本次 diff 中的字符串/数字字面量，识别用于状态、类型、来源、渠道、审批结果、流程阶段、业务码等取值固定的字段——这些字面量散落在 Service / Controller / Mapper 调用处时按以下分级：
  - 状态/类型类字段直接用字面量（如 `status == 1`、`"APPROVED"`、`"REJECTED"`、`type.equals("SCAN")`），项目内已有等价枚举或应当新建枚举的 → 🔴 **blocker**（必须改为 `XxxEnum.XXX.getCode()`）
  - 取值有限但本任务确实首次出现、暂无枚举的，未新建枚举只用字面量 → 🟡 should-fix（要求本 PR 内新建枚举，至少 `code` + 中文 `desc`）
  - 配置项、阈值、临界值（非业务枚举语义）未抽取为 `static final` 常量、无中文注释 → 🟡 should-fix
  - 单次使用、语义自解释的非业务字面量（如 `BigDecimal.ZERO`、`limit = 100` 的明显边界） → ⚪ nit 或不提

### SQL 性能 / MySQL 调优（diff 涉及 Mapper / Mapper XML / DDL 时必查）
对照本任务涉及表的最新 DDL 与新增/修改的 SQL 一条条过：

- **索引命中**：每条 SELECT / UPDATE WHERE / DELETE WHERE / COUNT 的 WHERE / `<foreach>` IN / GROUP BY / ORDER BY 字段，是否能命中表已有索引（含复合索引最左前缀）。命中不了又没有同步新增索引 DDL 的，按数据量分级：
  - 表预计数据量大或线上高频调用 → 🔴 **blocker**
  - 表数据量小或低频后台使用，但缺索引仍会随增长退化 → 🟡 **should-fix**（要求补索引 DDL）
- **全表扫描 / 动态 SQL 退化**：`<if>` 全部条件为空时是否会变成无 WHERE（或仅剩 `deleted=0`）的全表扫描；未加兜底标记为 🔴 **blocker**
- **深翻页**：是否使用 `LIMIT #{offset}, #{size}` 且 offset 不受上限保护（后台分页 > 1000，前台 > 100）。未做上限保护标记为 🟡 **should-fix**；高频前台接口标记为 🔴 **blocker**
- **`<foreach>` IN 无上限**：传入列表大小没有 Service 层校验或分批，可能被异常调用打爆 → 🟡 **should-fix**（≤ 500 为默认上限）
- **N+1 查询**：Service 方法在 `for` / stream 内调 mapper，应改为批量查 + 内存组装 → 🔴 **blocker**（项目规范明确禁止）
- **filesort / 临时表风险**：ORDER BY 字段不在索引上，或 GROUP BY 字段独立于索引最左前缀，导致 MySQL 走 Using filesort / Using temporary。高频接口标记为 🟡 **should-fix**
- **索引覆盖度**：高频读 SQL 是否可以做成 covering index（SELECT 列全部在索引中），减少回表 → ⚪ **nit**
- **大事务 / 长事务**：`@Transactional` 包裹的方法是否在循环中做多次远程调用 / 大量 IO；事务跨外部调用 → 🟡 **should-fix**
- **写表索引数量**：高频写表新加索引使总数 > 5 时，明确权衡读写代价 → ⚪ **nit**
- **plan.md "SQL 性能评估" 一致性**：实现的查询模式是否与 plan.md 中锁定的"命中索引"列对应；偏离未在 implementation-notes "与 plan.md 的偏差" 段说明 → 🟡 **should-fix**

review 时尽量在问题描述中直接给出"对应表的索引清单"和"该 SQL 的命中分析"，便于修复者一眼定位。能跑 `EXPLAIN` 验证的更好，但不强制（项目通常无本地数据库）。

### 代码可读性与注释
- **关键核心方法是否有逻辑思路注释**：对外暴露的核心方法、复杂业务逻辑方法、多步骤协调方法，方法体内应有 step-by-step 注释说明处理思路（如 `// 1. 构建唯一键索引` → `// 2. 一轮证据抽取` → `// 3. 过滤 UNCERTAIN 进入二轮`）。缺少思路注释的核心方法标记为 🟡 should-fix
- **核心中间对象是否说明职责**：新增的 Plan/Context/Snapshot/Coordinator 等核心中间对象必须有类级职责注释；关键字段要说明用途和生命周期。缺少说明导致维护者无法判断对象用途时标记为 🟡 should-fix
- **注释质量**：注释应说明"为什么这么做"和"整体流程分几步"，而非逐行复述代码在做什么（如 `// 跳过无效的索引` 对着 `if (index < 0) continue` 就是废话）。纯描述性注释标记为 ⚪ nit
- **私有辅助方法、getter/setter、简单委托方法不要求注释**，过度注释同样是可读性问题
- DTO / Entity 字段是否有中文注释

### 测试覆盖
- 正常路径是否有单测
- 边界路径（空列表、空入参）是否有单测
- 异常路径是否有单测

---

## Step 2b · 仅验证已知问题（--verify 模式）

读取 review.md 中所有未标记为 `[已修复]` 的问题，逐条验证当前代码是否已解决：
- 已解决 → 标记为 `[已修复 - verify 确认]`
- 未解决或引入新问题 → 保留，更新描述

**不发现新问题，不扩大范围。**

---

## Step 2c · 专项安全扫描（--security 模式）

**不检查 AC 完整性、不检查项目规范、不检查测试覆盖**——只做安全维度。

对 diff 中的每个改动文件，逐条过以下清单：

### 🔐 认证 / 授权
- 新增接口是否有权限注解（`@PreAuthorize` / 项目自定义 `@AuthCheck` 等）
- 涉及他人资源的操作（查询/修改/删除）是否校验当前用户有权操作目标数据（防越权 IDOR）
- 管理端接口是否误暴露给普通用户角色

### 🛡️ 输入校验
- 所有入参是否通过 `@Valid` + JSR-303 注解或手动校验，无遗漏字段
- 字符串长度 / 枚举范围是否限定，防止超长输入打爆数据库或日志
- 动态 `ORDER BY` / `GROUP BY` 是否使用白名单校验字段名（不能直接拼用户输入）

### 💉 SQL 注入与 DoS 风险
- Mapper XML 是否有 `${}` 拼接（应全部改为 `#{}`）
- 动态条件中是否有字符串拼接 SQL 片段
- `<foreach>` IN 列表入参是否有 size 上限（缺上限可被恶意调用打爆数据库，是 DoS 向量）→ 🟡 **should-fix**；公网接口无上限 → 🔴 **blocker**
- 公网接口的分页 `LIMIT/OFFSET` 是否有上限（深翻页 + 大表 = 慢 SQL DoS）→ 🟡 **should-fix**
- WHERE / ORDER BY 字段未命中索引且表数据量大，被高频外部调用 → 视为 DoS 风险，🟡 **should-fix**

### 🔓 敏感数据泄露
- 响应 DTO 是否误包含密码、token、手机号、身份证等敏感字段
- 日志打印是否包含敏感信息（`log.info("user={}", user)`，user 含敏感字段）
- 异常 catch 块是否将堆栈 / 内部错误消息直接返回给前端

### ⚡ 并发 / 幂等
- 写操作是否有防重机制（数据库唯一约束 / 幂等 token / 乐观锁）
- 库存/余额类扣减是否有并发安全保障（不能只靠业务判断）

### 📦 批量 / 资源限制
- 分页 / 批量查询是否限制单次数量上限，防止全量拉取
- 循环内是否有 N+1 查询风险（循环调 DB，应改为批量查后内存组装）

### 🗂️ 文件 / URL（有文件操作时检查）
- 文件路径是否校验，防路径穿越（`../` 注入）
- URL 跳转是否有白名单，防开放重定向

---

**发现问题的分级规则（--security 模式）：**
- 🔴 **blocker**：越权、SQL 注入、敏感数据直接返回前端、无任何防重的资金操作
- 🟡 **should-fix**：缺少权限注解但风险可控、日志含敏感字段、缺数量上限
- ⚪ **nit**：防御性建议，不影响当前安全性

---

## Step 3 · 输出问题清单

每个问题必须包含：**文件路径 + 行号 + 问题描述 + 修改建议**。

问题分三级：
- 🔴 **blocker**：必须修，否则不能合并（逻辑 bug、安全漏洞、违反核心规范）
- 🟡 **should-fix**：强烈建议修，可以在本 PR 或下个 PR 修
- ⚪ **nit**：可选优化，不影响合并

**不要重复讨论 plan 阶段已确认的设计选择。**

---

## Step 4 · 保存结果

**`--security` 模式**：保存到 `docs/ai/<task-id>/security-review.md`，不覆盖 review.md：

```markdown
# Security Review：<feature-name>

## 总结
- 🔴 Security Blocker：N 个
- 🟡 Should-fix：N 个
- ⚪ Nit：N 个
- 结论：[通过 / 有安全问题需修复]

---

## 安全问题清单

### 🔴 Blocker

#### [问题标题]
- **文件：** `路径/FileName.java:行号`
- **风险：** [具体描述攻击路径或数据泄露方式]
- **修改建议：** [给出具体修复方向或示例代码]
- **状态：** 待修复

---

### 🟡 Should-fix
...

### ⚪ Nit
...
```

**普通模式**：保存到 `docs/ai/<task-id>/review.md`：

```markdown
# Review：<feature-name>

## 总结
- Blocker：N 个
- Should-fix：N 个
- Nit：N 个
- 结论：[通过 / 有 blocker 需修复后重新 review]

---

## 问题清单

### 🔴 Blocker

#### [问题标题]
- **文件：** `路径/FileName.java:行号`
- **问题：** [具体描述，说清楚为什么是 bug 或风险]
- **修改建议：** [给出具体的修改方向或示例代码]
- **状态：** 待修复

---

### 🟡 Should-fix

#### [问题标题]
- **文件：** `路径/FileName.java:行号`
- **问题：** [描述]
- **修改建议：** [建议]
- **状态：** 待修复

---

### ⚪ Nit

#### [问题标题]
- **文件：** `路径/FileName.java:行号`
- **问题：** [描述]
- **修改建议：** [建议]
```

**同步更新 AC 勾选状态（首次 review 模式）：**
- 对照代码，将 `plan.md` 和 `impl-brief.md` 中每条 Acceptance Criteria：
  - 已实现且无 blocker → 改为 `- [x]`
  - 未实现或有 blocker → 保持 `- [ ]`（blocker 清单中会有对应条目）

**更新 state.md：**
```
phase: reviewing
## Current Blockers
- [blocker 列表，无则写"无"]
```

---

## Step 5 · 通知 + 决策提示

> ⛔ **强制规则（针对所有 IDE / agent，违反视为任务失败）：**
> - 本步骤的所有输出必须**逐字、完整**地写到对话中。
> - **绝对禁止**使用"见下方 Step 6"、"接下来询问 commit"、"参考下文"等任何指代式语句替代实际输出——这种写法会导致 agent 误判任务已完成而提前停止。
> - **无 blocker 路径下**，Step 5 的通知 + Step 6 的完整格式块**必须在同一条回复内连续输出**，输出完毕前不得结束 turn。
> - 如果你正打算输出"无 blocker，见下方 Step 6"或类似措辞——立刻停下，改为直接输出 5C 模板。

按以下分支**择一**输出（每个分支都是逐字模板，先填占位符再原样输出）：

---

### 5A · `--security` 模式（任何 blocker 数量）

> **Security Review 已保存至 `docs/ai/<task-id>/security-review.md`。**
>
> - 🔴 Blocker：N 个
> - 🟡 Should-fix：N 个
> - ⚪ Nit：N 个
>
> 有 🔴 blocker → `/lm-fix-review --security` 修复后用 `/lm-review --security --verify` 二次确认
> 无 blocker → 安全扫描通过，可继续常规 review 流程

输出后结束 turn。**不进入 Step 6**。

---

### 5B · 普通模式 / `--verify` 模式 — **有 blocker**

> **Review 已保存至 `docs/ai/<task-id>/review.md`。**
>
> - 🔴 Blocker：N 个
> - 🟡 Should-fix：N 个
> - ⚪ Nit：N 个
> - 结论：有 blocker，需修复后重新 review
>
> 修复方式：
> - `/lm-fix-review`（默认只修 blocker）
> - `/lm-fix-review --level should`（一并修 should-fix）
> - `/lm-review --security` 单独跑安全清单

输出后结束 turn。**不进入 Step 6。**

---

### 5C · 普通模式 / `--verify` 模式 — **无 blocker**（必须连同 Step 6 一并输出）

先输出通知头：

> **Review 已保存至 `docs/ai/<task-id>/review.md`。**
>
> - 🔴 Blocker：0 个
> - 🟡 Should-fix：N 个
> - ⚪ Nit：N 个
> - 结论：通过

紧接着**在同一条回复内**继续执行 Step 6，把 Step 6 输出格式块逐字写出。**禁止**只说"询问是否 commit"或"见下方"——必须真的把下方格式块的内容打印出来。

---

## Step 6 · 询问是否自动 Commit（仅 5C 路径触发）

**触发条件：**
- 普通模式：review 结果无 blocker
- `--verify` 模式：所有问题均已标记 `[已修复]`，无遗留 blocker

> ⛔ **本步骤是强制输出步骤，不是说明性段落。** 进入本步骤后必须执行下列操作并把"输出格式"块逐字写到对话；用户未明确同意前，绝不调用 `git add` / `git commit`。

并行读取：
- `docs/ai/<task-id>/plan.md` 中的 `## 目标（Goal）` 一句话
- `docs/ai/<task-id>/state.md` 中的 `task_id`、`## Changed Files`、`## Repos`（workspace 模式）
- 当前 review 输出文件：普通模式为 `review.md`，安全模式为 `security-review.md`
- 本任务交付文档：`implementation-notes.md`，以及本次 AC 勾选可能修改过的 `plan.md` / `impl-brief.md`

**提交范围规则（必须执行）：**

构建 `C_task`（任务交付文件全集），去重后用于 `git add`：
- state.md `## Changed Files` 中的所有业务代码 / 测试 / 配置文件
- `docs/ai/<task-id>/state.md`
- 当前 review 输出文件：`review.md` 或 `security-review.md`
- `docs/ai/<task-id>/implementation-notes.md`
- 若存在或本次被 AC 勾选修改：`plan.md`、`impl-brief.md`、`requirements.md`

提交前收集当前 dirty 文件；若存在不属于 `C_task`、且不在 `docs/ai/<task-id>/` 下的 dirty 文件，停止并列出，要求用户先处理，避免误提交无关改动。workspace 模式下，每个 repo 只 add 属于该 repo 的 `C_task` 文件；路径显示时去掉 repo 前缀。

**commit message 格式：**

单任务：
```
feat(<模块名>): <Goal 一句话> [<task-id>]
```
多任务：
```
feat(<模块名>): <feature 名称> - 完成 N 个任务 [<task-id>]
```

`<模块名>` 取 `## Changed Files` 中出现最多的顶层模块目录名（如 `bs-goods-center-manage`）。

---

### 输出格式（必须逐字写到对话）

⚠️ 下面这块 blockquote 是**模板**——把占位符（`<...>`）替换成实际值后，**整段原样打印**到对话中。**不能**写"参考下方"、"将询问用户是否提交"等总结性描述代替实际输出。

> **Review 通过，是否由我现在自动 commit？**
>
> 即将提交：
> - **范围：** state.md `## Changed Files` 中的全部业务代码 / 测试 / 配置 + 本任务 docs（`<task-id>` 目录下）+ AGENTS.md（若属于本任务首次新增）；workspace 模式下按 repo 分别提交
> - **文件数：** `<N 个>`（workspace 模式下分 repo 给计数；如需详单可回复 `列出文件`）
> - **commit message：**
>
> **single-repo 模式：**
> ```bash
> git commit -m "feat(<模块>): <Goal> [<task-id>]"
> ```
>
> **workspace 模式（按 repo 分别 commit）：**
> ```bash
> # 仓库 1
> (cd <repo-1> && git commit -m "feat(<repo-1-模块>): <Goal> [<task-id>]")
>
> # 仓库 2
> (cd <repo-2> && git commit -m "...")
> ```
>
> 回复 `同意 commit` 后我会执行 `git add` + `git commit`（按 C_task 范围逐 repo 处理），并自动把新 commit hash 写入 `state.md` 的 `latest_commit`。
> 回复 `不提交` 则只更新 review 状态，不更新 `latest_commit`。
> 如需推送到远端开发分支，请手动执行：`git push origin <当前分支名>`。
>
> **不打印 `git add` 文件全列表**（任务交付物列表已在 `state.md ## Changed Files` 中维护，不在 commit 提示中重复展开）；若需要审计可回复 `列出文件`。

输出该格式块后，**等待用户回复**——本 turn 在用户输入到来前不再进行任何工具调用。

---

### 用户决策分支

| 用户回复 | 处理 |
|---|---|
| 明确同意自动 commit | 执行生成的 `git add` / `git commit`，读取新 hash，更新 `state.md` 的 `latest_commit`，`phase: done` |
| 明确表示"不提交" / "跳过" | `phase: done`，不更新 `latest_commit` |
| 不回复 / 模糊回复 | 停止在 Step 6，不执行 git 操作 |

执行 commit 后必须运行 `git rev-parse HEAD` 获取新 hash，并写入 `state.md`。workspace 模式下按 repo 分别读取 hash 并更新 `## Repos` 表。**任何情况下都不得执行 `git push`。**
