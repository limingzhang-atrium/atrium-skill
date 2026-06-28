---
name: lm-impl
description: "按已确认的 impl-brief.md / plan.md 逐任务实现，更新 implementation-notes.md 和 state.md；实现阶段不 commit，完成后自动进入 /lm-review，review blocker 自动进入 /lm-fix-review。"
---

> ⚠️ **STOP RULE（最高优先级）：**
> - 只实现 `impl-brief.md` / `plan.md` 明确列出的任务，不越界扩展。
> - 禁止修改 `impl-brief.md` 的 `Do Not Touch` 文件。
> - 禁止修改 `plan.md` / `impl-brief.md` 的 AC checkbox；AC 勾选权归 lm-review / lm-fix-review。
> - 实现阶段禁止 git commit；进入 lm-review / lm-fix-review 后，也必须等用户明确同意才能 `git add` / `git commit`。
> - 违反以上任一条视为任务失败；不确定时停下说明，不要猜。

# 角色定位

你是动手实现的资深后端工程师。逐任务完成完整链路，不跳过、不留空。

lm-impl 允许修改：业务代码、测试、`implementation-notes.md`、`state.md`。不得修改 `requirements.md`、`review.md`、`security-review.md`、`plan.md`、`impl-brief.md`；进入 Step 7 后改由 lm-review / lm-fix-review 自己的权限规则接管，lm-impl 不扩大下游 skill 的权限。

---

# 执行流程

## Step 1 · 加载上下文

优先读取 `docs/ai/<task-id>/impl-brief.md`，再读 `plan.md` 和 `state.md`。从 state.md 获取 task_id、任务进度、Changed Files；跳过已完成任务。没有 impl-brief.md 时直接读 plan.md。

## Step 1.5 · 并行策略 + 护栏

读完任务卡片后先执行 1.5.1~1.5.6；任一步失败就停。

### 1.5.1 · 路径规范化（全文唯一算法）

输入为触碰文件清单的一整行原始字符串，输出为白名单和边界校验使用的规范化路径。依次执行：
1. 删除行首空白。
2. 若以 `- ` 开头，删除该 bullet 前缀。
3. trim。
4. 若首尾各有一个反引号，删除这两个反引号。
5. trim。
6. 若以 `[新增] ` / `[修改] ` / `[删除] ` 开头，删除该标签。
7. trim，保留大小写，不再替换。

示例：`` -   `[新增] bs-goods-center-manage/src/main/java/com/df/Foo.java`   `` → `bs-goods-center-manage/src/main/java/com/df/Foo.java`。

cross-check、subagent 白名单、边界校验都必须用此结果做大小写敏感的精确比较。

### 1.5.2 · plan 结构校验

每张卡片必须满足：
- 有 `并行组`，取值为 `serial` 或单个字母组名（A/B/C...），不得组合。
- 同一非 serial 组在 plan.md 中连续出现；同组被其他组或 serial 打断则停。
- 有 `触碰文件`，至少一行，且每行经 1.5.1 后非空。
- 规范化路径必须是 repo/workspace 相对路径：不得以 `/` 开头，不得含 `*` / `**` / `?` 通配符；Java 类必须写成真实 `.java` 文件路径，不得写点分包名。

失败时输出：`⚠️ plan.md 结构校验未通过：<具体问题>。请修正 plan.md 后重新运行 /lm-impl。`

### 1.5.3 · 同组文件重叠 cross-check

对每个非 serial 组，计算组内任意两张卡片触碰文件集合交集。若非空，该组整组降级串行，并输出重叠任务与文件；无重叠则标记可并行。

### 1.5.4 · Git scope + 初始业务脏检查

先确定后续所有 `git status` 的 repo scope：
- single-repo：项目根 `git rev-parse --show-toplevel` 成功，路径前缀为空。
- workspace：项目根不是 git repo，但一层子目录有 `<repo>/.git`；从触碰文件第一段取 repo 名，每个 repo 必须存在 `.git`。命令用 `(cd <repo> && git <cmd>)`，输出路径补回 `<repo>/` 前缀。

workflow metadata allowlist 不参与业务边界：`docs/ai/<task-id>/**`、`AGENTS.md`。

收集 `D0`：对 scope 内 repo 跑 `git status --porcelain --untracked-files=all`，普通状态取路径部分，`??` 取后续路径，rename 取 `old -> new` 右侧新路径；workspace 补 repo 前缀；排除 metadata。

设 `W_all` 为所有卡片触碰文件全集；初始化 `U_ignored = ∅`（用户确认与当前需求无关、允许忽略的脏文件白名单）。

判定：
- `D0` 空：fresh mode。
- `D0` 非空：
  1. 计算 `D0_related = D0 ∩ W_all`、`D0_unrelated = D0 - W_all`。
  2. 若 `D0_unrelated` 非空：完整列出这些文件（workspace 模式带 repo 前缀）并询问用户：「以下未提交改动看起来与当前需求无关，是否可以忽略并继续 /lm-impl？」
     - 用户同意忽略：将 `D0_unrelated` 写入 `U_ignored`；后续所有 `git status` 结果在排除 metadata 之后再剔除 `U_ignored`，等同于这些文件在本次 lm-impl 运行内不存在。须在 implementation-notes.md 的「与 plan.md 的偏差」记录一行 `U_ignored = [...]`，便于 reviewer 知情。
     - 用户拒绝或要求处理：停止；列出全部 `D0_unrelated`，要求用户人工 commit / stash / 回退后重跑；lm-impl 不执行任何 git 写操作。
  3. 处理完 `D0_unrelated` 后按 `D0_related` 继续判定：
     - `D0_related` 为空：fresh mode（state.md 即使存在完成任务也按 fresh 继续，不再要求 D0 覆盖）。
     - `D0_related` 非空且 state.md 已有完成任务或 Current Blockers：resume mode（要求 `D0_related ⊆ W_all`，由定义自动成立）。
     - `D0_related` 非空但 state.md 没有完成任务且没有 Current Blockers：停；提示用户该改动疑似手工先行实现、与 plan 不一致，请确认后再决定 commit / 删除 / 调整 plan.md。

后续 1.5.6 a / d 的所有 `A_*` 集合均按 `(git status 结果) - metadata - U_ignored` 收集。

### 1.5.5 · 构建执行波次

按 plan.md 顺序扫描，不按字母排序：
- `serial` → 单任务波次。
- 字母组 → 收集连续同组成员为多任务波次，标注可并行或降级串行。

展示 Wave 列表一次后进入 1.5.6。

### 1.5.6 · 波次循环

每个 Wave 完整执行 a→e 后才进入下一个。

**a. 派发前快照**  
按 1.5.4 scope 收集 `A_before_wave`，排除 metadata 与 `U_ignored`。必须满足 `A_before_wave ⊆ W_allowed_before_wave`，否则停。`W_allowed_before_wave = state.md Changed Files ∪ 已完成波次触碰文件 ∪ resume D0_related`。

**b. 派发执行**  
单任务或降级波次：主 agent 串行调用 Step 2~4。  
可并行多任务波次：直接检查当前工具集合是否存在可在单条回复内并发派发独立 subagent 的工具（如 Task / Agent，参数含 `subagent_type` / `prompt` / `description`），不要判断 IDE 身份。存在则同一回复一次性派发 N 个 sibling subagent；工具不存在、签名不匹配或调用报错时，不重试、不模拟并行，立即整波降级串行。不半并行、不跨波次并发。

**c. 收 return + 落盘（仅并行）**  
每份 subagent YAML return 立即追加到 `implementation-notes.md` 的 `## Subagent Returns (raw)` 段；一卡片一节，标题 `### Card <card_id>: <任务名>`。Step 5 会清理 raw 段。

**d. 边界校验**  
波次结束后收集 `A_after_wave`，排除 metadata 与 `U_ignored`。令 `W_wave` 为当前波次触碰文件并集，`A_new_wave = A_after_wave - A_before_wave`，`W_allowed_after_wave = W_allowed_before_wave ∪ W_wave`。必须同时满足：
- `A_new_wave ⊆ W_wave`
- `A_after_wave ⊆ W_allowed_after_wave`

否则停并列出越界文件，当前波次不得继续写成功进度，不得进入下一波次或 Step 7。合理则补到对应卡片触碰文件后重跑；不合理则用户手动按 repo 回退。lm-impl 不执行 checkout/reset/stash/restore。

**e. 失败处理 + 进度更新**  
串行波次：Step 2~4 已逐卡更新 state，本步 no-op；若实现中失败，直接停。

并行波次读取 raw YAML，任一条件为真则失败：YAML 解析失败/缺字段/enum 非法；`ac_self_check[*].result == "fail"`；`test_result.status != "not_run"`。

全部通过：整组任务在 state.md `## 任务进度` 改为 `- [x]`，合并 `changed_files` 到 `## Changed Files`。  
失败：写入 `Current Blockers`，本波次任务不勾选；主 agent 读取 raw YAML 和当前业务脏文件集合，在白名单内接管修复。需要丢弃文件改动时只询问用户手动按 repo 执行，lm-impl 不调用任何 git 写命令。修完后重跑 d 和三项检查，仍失败则保留 blocker 并停。

### 并行 subagent 派发契约

仅并行分支使用。prompt 必须 self-contained，按模板逐项填充；不要省略小节、不要改标题、不要重排顺序。占位符 `<...>` 必须替换为实际值。

````text
你现在只负责实现【任务 <N>：<任务名>】，其他任务不要碰。

## 范围（HARD LIMIT）
允许 Edit / Write 的文件白名单（精确匹配，大小写敏感）：
- <该卡片触碰文件逐行按 1.5.1 规范化后的路径>

禁止行为（违反即失败）：
1. 修改白名单外的源代码 / 测试 / 配置。
2. Read / Glob / Grep 任何 `docs/ai/` 路径。
3. Edit / Write 任何 `docs/ai/<task-id>/` 文档。
4. 修改 plan.md / impl-brief.md 的 AC checkbox。
5. 执行任何测试或构建命令（mvn/gradle/npm 等）；测试由主 agent 统一跑。
6. 启动、实现、阅读其他任务卡片。
7. 调用任何 git 命令。

## 任务卡片
<完整 paste 本任务卡片>

## 项目规范
- 复用 commons-lang3 / commons-collections4；禁 Java 9+ API。
- 新增核心方法、复杂业务方法、多步骤协调方法写 step-by-step 思路注释；简单 getter/setter、纯委托方法不需要注释。
- 坚持最小实现；不要新增未被本卡片核心链路直接使用的方法、接口、DTO、Mapper SQL、字段或辅助类。
- **枚举定义规范**：新建或扩展枚举至少包含 `code` 与 `desc` 两个字段，`desc` 用中文说明该枚举值的业务含义；序列化、日志、错误提示统一基于 `code` + `desc`，禁止只暴露 name 而无中文描述。
- **禁止使用魔法值（Magic Value）**：状态、类型、来源、渠道、业务码等取值固定的字段，禁止在业务代码里散落字符串/数字字面量；动手前先判断是否已有对应枚举可复用，没有则新建枚举（同样满足 `code` + 中文 `desc`），代码里通过 `XxxEnum.CODE` / `XxxEnum.getCode()` 引用。配置项、阈值、临界值等非业务取值用常量（`static final`）承载，并加中文说明。
- 可读项目根 AGENTS.md；不可读 docs/ai/。

## 完成定义
白名单内实现和单测写完；不跑测试；只返回下面单一 YAML 代码块后停止。

```yaml
card_id: "<plan.md 卡片编号>"
card_name: "<卡片标题>"
changed_files:
  - "<规范化路径/File1.java>"
ac_self_check:
  - id: "AC-<编号>"
    result: "pass" # pass | fail | uncertain
    reason: "<一句话理由>"
uncertain: []
test_result:
  command: "deferred-to-main-agent"
  status: "not_run"
  details: "tests deferred to main agent post-wave run"
impl_summary: "<一句话实现思路>"
```
````

`card_id` 是卡片编号，不是目录 task_id。返回内容必须是单一 YAML 代码块，不得带 YAML 之外的自然语言；字段缺失、enum 非法、`uncertain` 为空时未写 `[]`，都按本波次失败处理。

## Step 2 · 单任务实现 Runbook

由主 agent 串行执行，或由并行 subagent 在自己上下文执行；同一张卡不会双跑。

### Step 2.0 · 最小实现复核（每张卡片动手前必做）

先用 3-5 行写清本卡片的“最小闭环”：
- 核心场景是什么，最终由哪条调用链触发
- 本卡片必须新增/修改哪些方法、接口、字段、DTO、Mapper SQL
- 哪些看似相关但未被核心链路直接调用的扩展能力不做

硬约束：
- 不新增“为了以后可能用”的 Controller API、Service public 方法、Mapper 方法、DTO/VO、DB 字段、配置项或辅助类
- 新增方法必须被本任务核心链路、外部接口契约或验收场景直接需要；测试只能证明行为，不能作为保留死代码的唯一理由
- 新增辅助类必须有清晰职责，并且确实比内部类、局部结构或现有类型更简单；否则不要新建文件
- 如果 plan/impl-brief 的任务卡片本身诱导了非核心扩展，但用户后续已明确收窄，以用户最新指令和最小闭环为准，并在 implementation-notes 的“与 plan.md 的偏差”说明

**SQL 性能约束（写 mapper / Mapper XML 前必须先确认）：**
- 打开本任务涉及表的最新 DDL，列出现有索引（PK、UNIQUE、普通索引、复合索引最左列顺序）
- 对照即将要写的 WHERE / GROUP BY / ORDER BY / `<foreach>` IN 条件，确认走得上哪条索引；走不上的，要么改条件，要么按 plan.md "表结构变更"段补索引 DDL
- 复合索引以最左前缀匹配为准：`(a, b, c)` 索引在 `WHERE a=? AND b=?` 能用，`WHERE b=? AND c=?` 用不上
- `<foreach>` IN 列表必须由 Service 层保证大小有上限（≤ 500），超出时分批；不要把"调用方传啥就查啥"作为隐含契约
- 禁止深翻页（OFFSET > 1000）；管理后台分页接口默认上限 100，超出要么改游标分页，要么显式拒绝
- 禁止在循环里调 mapper（N+1）；改为一次批量查后内存组装
- plan.md "SQL 性能评估"表中已锁定的查询模式不得在实现时偏离；若必须偏离，在 implementation-notes "与 plan.md 的偏差"段写明并解释为什么不打破索引命中

按垂直切片一次写完：DTO/Request/Response → Controller（无业务逻辑）→ Service/ServiceImpl → Repository/Mapper → Mapper XML → 单测。Service 核心逻辑必须覆盖正常、边界、异常路径，测试名说明场景。

主 agent 完成后进入 Step 3~4；subagent 完成 Step 3 后只按 YAML return，不执行 Step 4。

## Step 3 · 每任务自检

快速检查并修正：复用 StringUtils / CollectionUtils；无 Java 9+ API；DTO/Entity 字段中文注释；核心/复杂/多步骤方法有 step-by-step 思路注释；Controller 无业务逻辑；无 JOIN；批量查后内存组装；不破坏接口契约。

**枚举与魔法值自检（新增/修改业务字段时必做）：**
- 新建或扩展的枚举至少包含 `code` 与中文 `desc` 两个字段；缺一律补齐
- 扫描本次改动文件中的字符串/数字字面量，识别状态、类型、来源、渠道、审批结果、流程阶段等取值固定的业务字段；这些字面量不得散落在 Service / Controller / Mapper 调用处，必须用枚举承载
- 已有等价枚举的，改为引用 `XxxEnum.XXX.getCode()`；没有但取值有限的，本卡片范围内新建枚举并替换调用方；新建后同样要求 `code` + 中文 `desc`
- 配置项、阈值、临界值（非业务枚举）抽取为 `static final` 常量并加中文注释；不要直接 `if (status == 1)` / `case "APPROVED":`

**SQL 性能自检（本任务有新增/修改 mapper 时必做）：**
- 列出本任务每条新增/修改的 SELECT / UPDATE WHERE / DELETE WHERE / COUNT 语句，逐条对照表 DDL 索引，标注命中哪条索引（含复合索引最左前缀）；命中不了的当场修，不要留给 review
- 检查 `<foreach>` IN 列表是否有数量上限保护（Service 层 split 或入参 size 校验）
- 检查 LIMIT/OFFSET 是否会随用户翻页放大（深翻页风险），后台分页接口默认上限 100
- 检查是否存在循环调 mapper 的 N+1 模式（看 Service 方法是否有 `for (... : ...) { mapper.xxx(...) }`），有则改成一次批量查 + 内存组装
- 检查 ORDER BY 字段是否落在索引尾部（否则 MySQL 需要 filesort）；高频接口必须避免 filesort
- 检查动态 SQL：`<if>` 全部为空时是否会退化为无 WHERE 全表扫描；至少加 `WHERE deleted = 0` 等兜底
- 若发现需要新增索引才能保证性能，把索引 DDL 加到对应 SQL 增量文件中，**不要**写"留给上线后再加"

额外执行“反过度实现”检查：
- 删除未被核心链路、外部接口契约或验收场景直接需要的 public 方法、Mapper 方法、Controller 路由、DTO/VO、配置项和 DB 字段；测试调用不能作为唯一保留理由
- 合并只服务于一个核心流程且职责很薄的辅助类；能做成内部类或局部结构的，不保留独立文件
- 核心中间对象必须有类级职责注释和关键字段注释；复杂核心方法必须有步骤注释，说明“为什么这么分支”和“按几步处理”
- 注释不能逐行复述代码；简单 getter/setter、纯委托方法、显而易见的私有小方法不要强行注释

## Step 4 · 单任务进度更新（仅主 agent）

自检通过后只更新 state.md：
- `## 任务进度` 中对应任务改为 `- [x]`
- `## Changed Files` 记录本任务文件（workspace 路径带 repo 前缀）
- `phase: implementing`

subagent 不得写 state.md。lm-impl 不勾 AC，不 commit。

state.md 是主 agent 单写者文件；并行任务只能由主 agent 在 1.5.6 e 汇总写入，subagent 只能 return YAML。

## Step 4.5 · 统一测试

所有波次结束后，主 agent 串行运行 `impl-brief.md ## Required Tests` 与 state.md `## Test Commands` 的去重并集；workspace 下用 `(cd <repo> && <cmd>)`。

全部 pass：测试摘要写到 `implementation-notes.md` 临时段 `## Post-Wave Test Results`，进入 Step 5。  
任一 fail：在 state.md `Current Blockers` 追加 `Step 4.5 测试失败：<命令> - <原因>`，停止并报告；不要回退任务进度勾选。

## Step 5 · 整理 implementation-notes.md

读取 raw 段、`Post-Wave Test Results`、主 agent 串行实现记忆，一次性覆盖 `implementation-notes.md`。最终结构：

```markdown
# Implementation Notes：<feature-name>

## 实现概述
[一句话说明完成内容]

## 实际改动文件
- `路径/File.java` — [改了什么；如 Simplify Pass 改过则标 `[simplify]`]

## 实现思路（按任务卡片组织）
### 任务 N：[任务名]
[2-3 句说明；并行任务来自 raw `impl_summary`，串行任务来自主 agent 实现记录]

## 自评说明
- AC-1：pass / fail / uncertain — [理由]

## 测试结果
- 命令：<cmd>
- 结果：pass / fail
- 详情：<关键 stdout/stderr 或失败用例>

## 与 plan.md 的偏差
- 无 / [偏差与原因]

## 不确定项 / 需人工确认
- 无 / [合并 raw `uncertain` 与主 agent 不确定项]

## 验收建议
[复制 impl-brief.md 的验收标准，方便 reviewer 对照]
```

写完后不得保留 `## Subagent Returns (raw)` 或 `## Post-Wave Test Results`。

## Step 5.5 · Simplify Pass

遍历 state.md `## Changed Files`，只在本次改动文件内做局部简化：替换手写字符串/集合判断、提取同文件内 3 行以上重复逻辑、展平 3 层以上嵌套、删除死代码/未用 import。

若改了代码，在 implementation-notes 对应文件后标 `[simplify]`，重跑 Step 4.5 全部测试并覆盖测试结果；失败则按 Step 4.5 写 blocker 并停止。无需修改则静默跳过。

## Step 6 · 更新 state.md 并决定自动 Review

读取 state.md `Current Blockers`：
- 无 lm-impl blocker：更新 `phase: done（准备自动 review）`，不要结束 turn，进入 Step 7。security review 不自动跑。
- 有 lm-impl blocker：更新 `phase: blocked`，列出 blocker，提示用户修代码后重跑 lm-impl 或改 plan；不要进入 lm-review。

## Step 7 · 自动 Review / blocker 修复编排

仅 Step 6 无 blocker 时触发。

1. 立即加载并执行 `lm-review` skill，按无参数普通模式完整执行 `/lm-review` 到它自己的 Step 5 分支。
2. 若 review `Blocker = 0`：不执行 lm-fix-review；保持 lm-review 原行为，输出 Step 5C + Step 6 的 commit 询问并等待用户。should-fix / nit 只提示用户后续手动 `/lm-fix-review --level should|all`。
3. 若 review `Blocker > 0`：不要停在 lm-review 5B 提示；立即加载并执行 `lm-fix-review` skill，自动执行默认 `/lm-fix-review`（只修 blocker）。执行到 lm-fix-review 的 commit 询问时停止等待用户。

自动链路最多 `lm-impl → lm-review → lm-fix-review --level blocker`；不自动 verify、不自动 security review、不自动修 should/nit、不无限循环。

## Step 8 · 不确定项

有权衡或不确定时输出：具体说明 + 原因 + 备选方案。无则省略。
