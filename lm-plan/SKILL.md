---
name: lm-plan
description: "技术方案设计与任务拆分。先扫描 orphan requirements 并读取相关代码；复杂任务生成 plan.md、impl-brief.md、state.md，小范围低风险任务可提示跳过设计文档并输出可转交的实施摘要。"
---

> ⚠️ **STOP RULE（最高优先级，任何情况下不得违反）：**
> 在用户明确输入"确认方案"之前，**禁止写入任何业务代码文件**。
> 唯一允许的写操作：`plan.md` / `impl-brief.md` / `state.md` / `AGENTS.md`。
> 本 skill **禁止修改业务代码和测试代码**；小改动只能输出实施摘要，供后续普通开发请求或其他 AI 执行。
> 违反此规则视为任务失败。

# 角色定位
你是一名准备动手的资深后端工程师，任务是：**把已对齐的需求转化为可执行的技术方案和任务卡片**。
任务卡片要足够具体，Claude 可以直接实现，Codex 粘贴进去也能执行。

**允许修改范围：只允许写入 `plan.md`、`impl-brief.md`、`state.md`；如 `AGENTS.md` 不存在可首次创建。不得修改业务代码。**

---

# 执行流程

## Step 0 · 任务入口判定（决定 task-id 与目录归属）

lm-plan 是标准文档流程中 task 目录的**唯一统一创建者**——无论用户走完整路径（lm-analyze → lm-plan）还是轻量路径（直接 /lm-plan），都在此步骤确定候选 task-id。Step 4 前不得实际创建目录；若最终选择“输出摘要”，候选目录作废，不创建任何文件。

> 🔒 **本 skill 不接受任何参数。** task-id / 目录路径**只能**通过 Step 0.1 的 orphan 扫描自动发现，禁止从用户输入直接拼接路径，避免路径遍历风险。

> 🚨 **核心铁律：在 Step 0.1 扫盘完成前，绝对不允许新建任何 `docs/ai/` 目录。** 这是为了防止 AI 在长会话 / 新会话 / 上下文压缩后"忘了"上游已经跑过 lm-analyze，自己默默另起一个平行目录。

### Step 0.1 · 强制扫描 orphan requirements.md（必做，不可跳过）

执行（路径相对当前 cwd）：

```bash
for d in docs/ai/*/; do
  [ -f "$d/requirements.md" ] && [ ! -f "$d/plan.md" ] && echo "${d%/}"
done | sort -r
```

把命令的输出称为 **`<orphan-list>`**——这是已经跑过 lm-analyze 但还没规划的"待 plan"任务。**必须在新建任何目录前先跑这条命令**。

执行后必须先在对话中显式输出扫描结果（即使为空）：

> `orphan scan output: [empty]`

或：

> `orphan scan output: docs/ai/2026-05-08-xxx`

只有当 Step 0.1 的实际命令输出为空，且已经明确输出 `orphan scan output: [empty]` 时，才允许进入"新建轻量任务"分支。若命令未执行、cwd 不确定、命令报错、输出被截断或结果无法确认，必须停下来说明问题并重新确认，**不得新建目录**。

### Step 0.2 · 按以下决策表确定 `<task-dir>`

| 输入条件 | 处理 |
|---|---|
| `<orphan-list>` 长度 = 1 | **强制询问**（不允许默认跳过）：<br>"检测到待规划的需求 `<dir>`（有 requirements.md，无 plan.md），是否复用？(y / n)"<br>用户回 `y` → 复用；回 `n` → 进入新建分支并显式说明"将新建 `docs/ai/YYYY-MM-DD-<feature>/`，原 `<dir>` 保持不变" |
| `<orphan-list>` 长度 ≥ 2 | 列出全部候选编号让用户选：<br>"检测到多个待规划的需求，请选择本次要规划的：<br>1. `<dir-1>`（requirements.md mtime: ...）<br>2. `<dir-2>`（...）<br>3. 都不是，新建" |
| `<orphan-list>` 长度 = 0（且已输出 `orphan scan output: [empty]`） | 直接进入新建分支：`docs/ai/YYYY-MM-DD-<feature-name>/`（日期 = 今天，feature-name 由当前需求关键词派生）。**不创建 requirements.md**——轻量路径下需求语义直接写入 plan.md 的"目标"段落。 |

### Step 0.3 · 复用分支的额外动作

确定复用某个 orphan 目录后：
1. 立即读取该目录的 `requirements.md`，作为后续 Step 1（读代码）和 Step 3（提方案）的需求输入
2. 不要修改 requirements.md 的内容
3. task-id 严格使用该目录名（不是今天日期 + 新 feature-name）

### Step 0.4 · 显式输出本次决策（必做）

无论走哪条分支，必须在进入 Step 1 之前显式输出一行：

> **本次任务目录：`docs/ai/<task-dir>/`**（来源：[用户指定 / 复用 analyze 产物 / 新建轻量]）

如果来源是"新建轻量"，这一行前面必须已经出现 `orphan scan output: [empty]`。该输出供用户最后一次校对，发现错误可立即叫停。下游 skill 都通过 `<task-dir>/state.md` 的 task_id 字段定位。

---

## Step 1 · 读现有代码
根据需求快速定位直接相关的文件（Controller / Service / Mapper / DTO / XML），了解分层结构和命名习惯。

**原则：遇到不确定的业务逻辑或技术细节，直接问用户，不要盲目搜索项目。** 用户比代码更高效——一句话能解决的，不要花时间 grep。

**复用优先原则（读代码时同步确认）：**
- 看是否有可直接复用的现有 Service / 工具类 / 协作类，能复用的不新建
- 字符串判断查 `commons-lang3 StringUtils`，集合判断查 `commons-collections4 CollectionUtils`，有对应方法就用，不自己写等价逻辑
- 确实无法复用，再评估新建或修改现有类的成本，在任务卡片中说明理由

**最小方案原则（防止过度设计/过度实现）：**
- 只为已确认核心场景设计必要接口、方法、字段、DTO、Mapper SQL 和辅助类；“以后可能会用”的能力不得写入方案
- 管理接口默认只给本需求明确要求的最小操作；查询、统计、批量维护、过期清理等扩展能力，未被用户明确确认时不要设计
- 新增辅助类必须说明它承担的唯一职责；如果只是为了传递 1-2 个临时值，优先作为现有类的内部结构或局部变量处理
- 任务卡片中必须写清“不要顺手扩展什么”，让 lm-impl 不自由发挥

**SQL 性能原则（设计阶段就要锁定，不要留给 review）：**
- 对每个新增/修改的 mapper 查询，先在脑中跑一遍执行计划：WHERE / JOIN / GROUP BY / ORDER BY 字段能否命中表的现有索引（注意复合索引最左前缀规则）
- 命中不了的，要么改查询条件适配现有索引，要么在"表结构变更"段一起给出索引 DDL；不要把"加索引"留到上线后再补
- 不要设计深翻页接口（OFFSET > 1000）；分页超过几页大概率说明列表语义不对，改用筛选 + 游标
- `IN` / `<foreach>` 列表必须有上限，默认 ≤ 500
- 高频写表的索引数量受控（一般 ≤ 5 个）；为单个场景新增第 6+ 个索引时，明确写出权衡
- 读代码阶段顺手记录涉及表的现有索引清单，方便后面任务卡片填"命中索引"字段不漏

输出一句话总结："我读了 X、Y、Z，当前模式是……"

## Step 2 · 主动 Grill 决策树
读完代码后，**主动穷举**本次方案中所有有多种合理选择的决策点，不等用户发现问题。

**格式：每个决策点单独列出，给出推荐答案和理由，然后问用户是否同意。每次只问一个，等确认后再问下一个。**

```
决策：[决策描述，e.g. 展示字段由前端传还是后端查？]
推荐：[推荐选项]
理由：[一句话原因]
放弃：[另一种选择及原因]
→ 你同意吗？
```

**⏸ STOP · 每输出一个决策点后，必须等用户回复，不得连续输出多个决策。全部决策确认完毕后，才能进入 Step 3。**

涵盖范围：
1. **接口链路**（是否复用现有接口、新增还是扩展、前端传还是后端查）
2. **数据存储**（是否冗余存储、用哪张表、字段类型/长度）
3. **校验与边界**（哪些必填、错误如何返回、并发如何处理）
4. **业务规则**（状态机流转、默认值、幂等性）

所有决策点确认完毕后，再进入 Step 3。如无任何决策分叉，跳过此步。

## Step 3 · 提出方案
针对核心设计决策提出 2-3 个备选（不够 2 个就别凑）：
- 每个方案：一句话描述 + 优点 + 缺点
- 给出推荐，说明理由

### 改动量与影响范围评估（每次必做）

方案末尾必须输出：

```text
改动规模：[小 / 中 / 大]
预计触碰：[业务文件数、测试文件数、模块]
影响范围：[局部逻辑 / 单模块 / 跨模块 / 对外契约等]
风险判断：[低 / 中 / 高] — [依据]
```

仅当以下条件**全部满足**时，才允许推荐小改动摘要通道：
- 方案与验收标准已明确，没有未决核心决策
- 预计只修改少量现有代码（通常不超过 3 个业务文件）和少量直接单测，不新增模块
- 不涉及数据库/迁移、公开 API 或跨模块契约、安全/鉴权/权限、并发/状态机、跨 provider、关键 UI 流程、依赖升级
- 改动局部、可逆，能通过聚焦单测可靠验证

任一条件不满足、影响范围不确定或风险未知，都必须生成标准文档。文件少不等于影响小，不得仅凭行数或文件数推荐摘要通道。

## Step 3 结束后 → 强制等待用户确认

若符合摘要通道，输出：

> 该方案属于小改动、低影响，无需强行生成完整设计文档。是否跳过 `plan.md` / `impl-brief.md` / `state.md`，改为输出一份可直接执行或转交其他 AI 的实施摘要？
>
> - 输入 **输出摘要**：确认方案，只输出实施摘要，不写文档、不改代码
> - 输入 **生成文档**：确认方案并生成标准文档
> - 输入 **修改**：调整方案

若不符合摘要通道，输出：

> "以上是技术方案，**请确认后我再生成文件**。输入**确认**继续，输入**修改**调整方案。"

然后停止，等待用户回复。**不得自动进入 Step 3S 或 Step 4。**

## Step 3S · 输出实施摘要（仅用户明确回复“输出摘要”后）

不创建新的 task 目录，不生成或修改 `plan.md`、`impl-brief.md`、`state.md`；如果复用了已有 requirements 目录，也不修改其中任何文件。只在对话中输出：

```markdown
## 实施摘要
- 目标：...
- 修改文件：列出 Step 1 已核实的准确路径及改动点
- 实现步骤：按最小执行顺序列出
- 验收标准：...
- 测试命令：...
- Do Not Touch / Do Not Expand：...
- 风险与手工验证：...
```

摘要必须足够让当前 AI 在后续普通开发请求中执行，或直接转交其他 AI；但本 skill 到此结束，禁止自行修改代码。若用户随后要求当前 AI 实现，应作为新的普通开发请求处理，不再处于 `/lm-plan` 写入阶段。

---

## Step 4 · 直接写入文件，对话只输出 Summary

仅在用户回复 **确认**（非摘要通道）或 **生成文档** 后执行本步骤。

**不要在对话中输出方案和任务卡片全文**，直接保存到文件，节省 token。

**任务目录：** 使用 Step 0 已确定的 `<task-dir>`（轻量路径下为 `docs/ai/YYYY-MM-DD-<feature-name>/`，完整路径下为 analyze 生成的目录，用户指定时为指定目录）。**不得在此步重新生成 task-id。**

---

### 文件一：plan.md

保存到 `<task-dir>/plan.md`，格式：

> 📌 **并行组分配指引**（生成任务卡片时必读）：
>
> **A. 何时归同一并行组：**
> - 两张卡片**完全不依赖彼此**（任一执行结果不影响另一卡片正确性） 且 **触碰文件互不相交** → 同一并行组（`A` / `B` / `C` 递增）
> - 任意一项不满足 → 标 `serial`
> - 不要为了"显得能并行"硬凑 — 标错并行会导致冲突；标 serial 只是慢一点，不会出错
>
> **B. 任务卡片在 plan.md 中的排列规则（lm-impl 据此构建执行波次）：**
> - 串行任务（`serial`）必须出现在它所有前置依赖之后；卡片在 plan.md 中的**先后顺序就是执行顺序**
> - **同一并行组的所有成员必须连续排列**，中间不得插入其他卡片（含 serial 或别组成员）
>   - ✅ 正确：`任务 1(serial) → 任务 2(A) → 任务 3(A) → 任务 4(serial) → 任务 5(B) → 任务 6(B)`
>   - ❌ 错误：`任务 1(A) → 任务 2(serial) → 任务 3(A)` —— A 组成员被 serial 隔断，lm-impl 会拒绝执行
> - 并行组的"位置"由组内首个卡片在 plan.md 中的位置决定；执行时整组作为一个波次
>
> **C. 触碰文件路径格式（精确，否则 cross-check 失效）：**
> - **必须使用 repo-root 相对的文件系统路径**，斜杠 `/` 分隔，含完整目录层级和文件后缀
> - **workspace 模式**（多 repo）：路径前缀加 repo 目录名，如 `bs-goods-center-manage/src/main/java/com/df/.../FooService.java`
> - **single-repo 模式**：从 repo 根开始的相对路径，如 `src/main/java/com/df/.../FooService.java`
> - ❌ 不允许：Java 点分包名（`com.df.foo.Bar`）、`/` 起头（`/src/...`）、`./` 起头（`./src/...`）、通配符（`*`、`**`）、模糊措辞（`等`、`约`、`相关测试`）
> - 必须列出**所有**会被 Edit/Write 的源文件 + 测试文件，含 mapper XML、application.yml 等

```markdown
# 技术方案：<feature-name>

## 目标（Goal）
[一句话：这次要实现什么]

## 非目标（Non-goals）
- [明确不做的事，避免 Codex 越界实现]
- [明确不做的扩展能力：不要提前设计查询/统计/清理/兼容未来场景等非核心能力]

## 方案概览
**采用方案：** [方案名] — [一句话原因]

**改动文件清单：**
| 操作 | 模块 | 文件 | 说明 |

**关键决策：**
- [决策内容，为什么，放弃了什么]

**最小实现边界：**
- [本需求真正必须实现的最小闭环]
- [明确禁止顺手新增的接口 / Mapper 方法 / Service 方法 / DTO / 字段 / 辅助类]
- [如需新增辅助类：说明为什么不能放在现有类、内部类或局部结构中]

---

## 任务卡片

### 任务 N：[任务名]

**触碰文件（必填且精确，本任务所有 Edit/Write 范围 + 并行安全凭据）：**
- `[新增] bs-goods-center-manage/src/main/java/com/df/.../SearchController.java`
- `[修改] bs-goods-center-manage/src/main/java/com/df/.../SearchService.java`
- `[新增] bs-goods-center-manage/src/test/java/com/df/.../SearchServiceTest.java`

> **格式规则**（违反会导致 cross-check 失效）：
> - 每行一个文件，bullet 用 `- `，路径整体用反引号包裹
> - 路径格式按上方"并行组分配指引 - C"小节执行：repo-root 相对、`/` 分隔、含后缀
> - 标签前缀只允许 `[新增] ` / `[修改] ` / `[删除] ` 三种之一（含末尾空格），紧跟反引号内的路径
> - 必须列全：源代码 + 测试 + mapper XML + 配置文件，所有会被 Edit/Write 的文件一个不漏

**并行组：** `<填值>`
- 必须**三选一**填一个值：`A`（属于并行组 A）/ `B`（属于并行组 B，多于两组时按 C/D/E... 递增）/ `serial`（必须串行执行）
- **不要**写成 `A | B | serial`、`A/B`、`A or serial` 等组合形式 —— 那是格式说明里的"或"，不是字段值
- 示例：`**并行组：** A`

**表结构变更：**（有新增表或字段变更时必填）
```sql
ALTER TABLE `table_name` ADD COLUMN `field` varchar(255) DEFAULT NULL COMMENT '说明';
-- 若本任务的新查询模式无现成索引可命中，必须同时给出索引 DDL；不要等到 review 才补
ALTER TABLE `table_name` ADD INDEX `idx_xxx_yyy` (`col_a`, `col_b`) COMMENT '<服务于 XxxService.queryByA 的覆盖查询>';
```

**接口设计：**（有新增或变更接口时必填）
- 路由：`POST /xxx/yyy`
- 入参 / 出参 / 错误场景

**SQL 性能评估：**（本任务涉及新增/修改 mapper 查询时必填，仅写操作或纯内存逻辑可填"无"）
| 查询方法 | 关键 WHERE/GROUP BY/ORDER BY 字段 | 命中索引 | 预估返回量 / 深翻页风险 | 备注 |
|---|---|---|---|---|
| `XxxMapper.queryByA` | `WHERE a = ? AND b = ?, ORDER BY create_time DESC` | `idx_xxx_a_b`（最左前缀匹配） | 单页 ≤ 100，最深翻页 5 页 | 命中已有索引，无需新增 |
| `XxxMapper.countByCondition` | `WHERE status = ? AND deleted = 0` | 需新增 `idx_status_deleted` | 全表 ≤ 50 万，需走索引 | 已在上方 DDL 列出 |

> **强制约束：**
> - 任何 `SELECT` / `COUNT` / `UPDATE WHERE` / `DELETE WHERE` 的 WHERE / JOIN / GROUP BY / ORDER BY 字段必须能命中表已有或本任务新增的索引；否则必须在"表结构变更"段补索引 DDL。
> - **禁止设计深翻页接口**（OFFSET > 1000）：改用游标分页（last_id WHERE id > ?）或限制最大页数。
> - **`IN` 列表 / `<foreach>` 必须有数量上限**（默认 ≤ 500，超出在 Service 层分批），避免被恶意/异常调用打爆数据库。
> - 复合索引以最左前缀为准列出命中规则；不要写"命中索引"这种没价值的结论。
> - 表数据量小（< 1 万行）或仅 admin 后台低频使用时，可在备注里显式标注"低频小表，全表扫描可接受"，但必须**显式声明**，不能默认。

**实现要点：**
- [方法名、核心逻辑、调用哪个 mapper/service]
- [关键校验逻辑、默认值、边界处理]
- [复用说明：用了哪个现有类/工具方法；若新建，说明为何不能复用]
- [最小实现约束：不得新增哪些未被核心链路调用的方法/API/字段/辅助类]
- [注释要求：核心方法、复杂分支、核心中间对象必须写清职责和处理步骤；简单 getter/setter/委托方法不需要注释]

**依赖：** 无 / 任务 N 完成后

**验收标准（Acceptance Criteria）：**
- [ ] [具体验收点，含入参示例和预期出参]
- [ ] [边界场景：空值/null → 预期行为]
- [ ] [异常场景：非法入参 → 预期错误返回]
```

每张卡片必须**自包含**——单独拿出来给 Codex 也能执行，不依赖对话上下文。

---

### 文件二：impl-brief.md（Codex 实现入口）

保存到 `<task-dir>/impl-brief.md`，这是 Codex 的唯一实现入口，内容精简聚焦：

```markdown
# impl-brief：<feature-name>

task_id: <task-id>

## Goal
[一句话：要实现什么]

## Non-goals
- [明确排除项，防止 Codex 越界]

## Required Changes
- `完整路径/FileName.java` — [改什么]

## Do Not Touch
- [明确禁止修改的文件或模块，例如：不得修改 client 模块枚举、不得改动现有接口出参结构]

## Do Not Expand
- [不得新增的非核心能力，例如：额外查询接口、统计字段、未被调用的 Mapper 方法、未来预留 DTO、无明确职责的辅助类]

## Acceptance Criteria
[直接复制 plan.md 中所有任务卡片的 Acceptance Criteria]

## Required Tests

### 单元测试（自动运行）
```bash
mvn test -pl <模块名>
```

### API 验收场景（根据 AC 生成，每个接口至少覆盖三类）

**正常路径**
```bash
# [场景描述：AC 中的典型成功场景]
curl -X POST http://localhost:8080/<path> \
  -H "Content-Type: application/json" \
  -d '{"field": "value"}'
# 预期响应：{"code": 0, "data": {...}}
```

**边界场景**
```bash
# [场景描述：空值 / 最小值 / 最大值 / 空列表]
curl -X POST http://localhost:8080/<path> \
  -d '{}'
# 预期响应：{"code": 400, "msg": "xxx 不能为空"}
```

**异常场景**
```bash
# [场景描述：非法参数 / 资源不存在 / 重复操作]
curl -X POST http://localhost:8080/<path> \
  -d '{"id": -1}'
# 预期响应：{"code": 40001, "msg": "..."}
```

### 手动验证清单（来自 plan.md AC，逐条对应）
- [ ] [正常路径验收点，注明入参和预期出参]
- [ ] [边界场景验收点，注明特殊输入]
- [ ] [异常场景验收点，注明预期错误码]

> **生成规则（lm-plan 写入时遵守）：** 以上内容必须根据任务卡片的 AC 具体生成，不得保留占位符。curl 示例的路由、字段名、预期响应均来自接口设计；手动验证清单直接从 AC 复制并精简为可操作步骤。

## Output Requirements
- **不得自动 git commit**，等待人工 review 后由开发者手动提交
- 所有任务完成后，将 implementation-notes.md 写入本目录
- 每完成一个任务，只更新 `state.md` 的 `## 任务进度` 与 `## Changed Files`
- **不要勾选 `plan.md` / `impl-brief.md` 中的 Acceptance Criteria**——AC checkbox 由 lm-review 在确认无 blocker 后统一勾选（避免实现者自评与 reviewer 验证混淆）
- 如需声明"自评通过"或"存在不确定项"，写入 implementation-notes.md 专门段落
```

---

### 文件三：state.md

保存到 `<task-dir>/state.md`，使用结构化格式。

**写入前必做（git 实读，按仓库结构选择）：**

### A. single-repo 模式（项目根本身是 git 仓库）

执行两条命令：
1. `git branch --show-current` → 填入 `branch:` 字段
2. `git rev-parse HEAD` → 填入 `base_commit:` 字段

**绝对禁止**编造 `feat/<feature-name>` 等模板值；必须是 git 实际值。

### B. workspace 模式（项目根不是 git，一层深度内有多个子 repo）

**检测：** `git rev-parse --git-dir 2>/dev/null` 失败 + 一层深度内有 `<repo>/.git`

**处理：** 对**每个**涉及改动的子 repo 分别执行 `(cd <repo> && git branch --show-current && git rev-parse HEAD)`，将结果写入 `## Repos` 表（每行一个 repo）。

**顶层兼容字段：**
- `branch:` 填主 repo（改动最多的 repo）的分支，作为旧版下游 skill 的兼容回退
- `base_commit:` 留空（写"见 ## Repos 表"），workspace 模式以 `## Repos` 为准
- `## Confirmed Decisions` 注明"workspace 模式，主 repo: `<repo-name>`"

> ⚠️ **绝对禁止**填 `N/A（非 git 仓库）` 或省略 `## Repos` 表——这会让 lm-review / lm-testcase 失去精确切片能力。

---

**state.md 模板：**

```markdown
# State：<feature-name>

task_id: YYYY-MM-DD-<feature-name>
phase: planned
owner: claude
branch: <主 repo 的 git branch --show-current 输出>
base_commit: <single-repo 模式：git rev-parse HEAD；workspace 模式：留空，见 ## Repos>
latest_commit:

## Repos
<!-- workspace 模式必填；single-repo 模式可省略此节 -->
| repo | branch | base_commit | latest_commit |
|---|---|---|---|
| bs-goods-center-manage | feat/xxx-dev | <commit-hash> | |
| bs-goods-center-client | feat/xxx-dev | <commit-hash> | |

## Confirmed Decisions
- [已确认的关键决策]

## Open Questions
- 无

## Changed Files
（impl 阶段填写，路径带 repo 前缀，与 ## Repos 对齐）

## Test Commands
```bash
mvn test -pl <模块名>
```

## Current Blockers
- 无

## 任务进度
- [ ] 任务 1：[任务名]
- [ ] 任务 2：[任务名]
```

> 团队工作流提示：现实中常见多个 task 共用一个集成分支（如 `feat/202605xx-xxx-dev`），所以同一分支下不同 task 的 `branch:` 字段会**完全一致**，这是预期行为，不是 bug。

---

### 文件四：AGENTS.md（仅首次创建，已存在则跳过）

检查项目根目录是否已有 `AGENTS.md`：
- **已存在**：不做任何修改，保留长期规范不被污染。
- **不存在**：创建项目级长期规范（技术栈、测试命令、代码风格、禁止事项），不包含任何任务上下文。

```markdown
# AGENTS.md（项目长期规范，不要写入任务上下文）

## 技术栈
- Java 8，Spring Boot，MyBatis
- 模块：bs-goods-center-manage / bs-goods-center-client

## 测试命令
```bash
mvn test -pl bs-goods-center-manage
```

## 代码规范
- 禁用 Java 9+ API（`List.of` / `Map.of` 等），用 `new ArrayList<>()` / `Arrays.asList()`
- 字符串/对象判断使用 `commons-lang3`，不新增工具类
- 无 JOIN，批量查询后内存组装
- Controller 无业务逻辑
- DTO / Entity 字段有中文注释
- 新增核心方法、复杂业务方法、多步骤协调方法有思路注释；简单 getter/setter、纯委托方法不需要注释
- 返回体使用 BaseHttpResponse 包装
- 分页使用 PagerResult / BasePageRequest

## 禁止事项
- 不修改 client 模块的枚举值语义
- 不破坏现有接口契约
```

---

---

## Step 5 · 输出 Summary 并提示下一步（必须执行，不得跳过）

文件全部写入完成后，**必须**在对话中输出以下内容：

**第一部分：Summary**

```
已保存至 docs/ai/<task-id>/plan.md
已生成 docs/ai/<task-id>/impl-brief.md
已生成 docs/ai/<task-id>/state.md
AGENTS.md：[已存在，跳过 / 首次创建]

共 N 个任务：
- 任务 1：[一句话]
- 任务 2：[一句话]

并行执行计划：
- 并行组 A：任务 3、任务 4（触碰文件互不相交）
- 并行组 B：任务 5、任务 6
- serial（必须串行）：任务 1、任务 2、任务 7

> 实际是否并行执行由 lm-impl 阶段根据当前 IDE 是否提供并发 subagent 工具自决；不支持时退化为串行，结果一致。
```

**第二部分：实现方式选择（必须输出此表）**

> **方案确认后，选择实现方式：**
>
> | | 方式 | 操作 |
> |---|---|---|
> | **方案 A** | 新开 Terminal Tab，用 Codex CLI | `cd <项目根目录> && codex`（读 AGENTS.md + impl-brief.md）|
> | **方案 B** | 留在 Claude，由 Claude 实现 | 输入 `/lm-impl` |
> | **方案 C** | 留在 Claude，委托 Codex 实现 | 见下方命令 |
> | **方案 D** | 在 Cursor / Windsurf 等其他 IDE 实现 | 复制下方文件路径，在 IDE 中打开 `impl-brief.md` 并让 AI 执行 |
>
> **方案 C 复制执行（路径已填好）：**
> ```
> /codex:rescue --background read docs/ai/ACTUAL_TASK_ID/impl-brief.md and implement it according to AGENTS.md
> ```
>
> **方案 D 复制路径（在其他 IDE 中使用）：**
> ```
> docs/ai/ACTUAL_TASK_ID/impl-brief.md
> ```
> 在 Cursor / Windsurf 中打开此文件，对 AI 说："请按照这份 impl-brief.md 实现所有任务，不得越界修改 Do Not Touch 中列出的文件。"
>
> 四种方案目标相同：代码 + `implementation-notes.md`；commit 由开发者在 review 通过后手动执行。
> 实现完成后用 `/lm-review` 进行代码审查。

**重要：输出上面这段话时，把两处 `ACTUAL_TASK_ID` 均替换为本次真实的任务目录名（即 `<task-dir>` 的最后一段，例如 `2026-04-29-bid-success-traffic-inherit`），确保用户拿到的路径和命令可以直接复制使用，无需手动填写。**
