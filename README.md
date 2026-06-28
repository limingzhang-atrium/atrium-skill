# atrium-skill

Atrium workflow skills for LM-style development flows.

This repository contains the `lm-*` skills used by Atrium and compatible coding agents to run manual and Auto workflow stages. Atrium's Auto analyze/plan feature depends on the two artifact skills in this repository to write approved outputs into `docs/ai/<task_id>/`.

## Skills

| Skill | Purpose |
|---|---|
| `lm-analyze` | Clarify requirements and optionally write `docs/ai/<task-id>/requirements.md`. |
| `lm-plan` | Turn requirements into `plan.md`, `impl-brief.md`, and `state.md`. |
| `lm-impl` | Implement confirmed task cards from `impl-brief.md` / `plan.md`. |
| `lm-review` | Review the current implementation diff against the plan and acceptance criteria. |
| `lm-fix-review` | Fix issues reported by `lm-review` / security review. |
| `lm-auto-analyze-artifact` | Atrium Auto Analyze artifact writer; writes approved `requirements.md`. |
| `lm-auto-plan-artifact` | Atrium Auto Plan artifact writer; writes approved `plan.md`, `impl-brief.md`, and `state.md`. |

Each skill lives in its own directory and contains:

- `SKILL.md`: the executable skill instruction.
- `agents/openai.yaml`: OpenAI/Codex-facing display metadata.

## Atrium Auto Dependency

Atrium's Auto workflow uses provider-native skill loading. The runner does not inline these instructions into prompts; it dispatches skill invocations through the provider's native skill channel.

Required Auto artifact skills:

- Analyze stage: `lm-auto-analyze-artifact`
- Plan stage: `lm-auto-plan-artifact`

Manual workflow skills:

- `/lm-analyze`
- `/lm-plan`
- `/lm-impl`
- `/lm-review`
- `/lm-fix-review`

## Installation

Install or sync these skill directories into the skill location used by your coding agent runtime. Keep the directory names unchanged, because Atrium and the skill metadata refer to the names directly.

Example target layout:

```text
skills/
├── lm-analyze/
├── lm-plan/
├── lm-impl/
├── lm-review/
├── lm-fix-review/
├── lm-auto-analyze-artifact/
└── lm-auto-plan-artifact/
```

After updating skills, restart or refresh the agent runtime so it can reload skill metadata.

## Compatibility Notes

- These skills are designed for repository workflows that write planning artifacts under `docs/ai/<task-id>/`.
- The Auto artifact skills are intentionally narrow: they only write the locked artifact files provided by Atrium and must not ask questions, run git commands, or modify business code.
- The manual skills enforce explicit STOP rules before writing planning files, modifying code, or committing.

## Repository Hygiene

Do not commit local editor state, generated logs, or machine-specific paths. Skill instructions should stay portable across machines and agent runtimes.
