"""Offline checks for the Atrium Skill package and its manual evaluation catalog."""

import argparse
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote

try:
    import yaml
except ImportError:
    sys.exit("缺少 PyYAML。请改用已有 PyYAML 的 Python 3.10+ 运行此检查。")

PLUGIN_NAME = "atrium-skill"
PRIVATE_RECORDS = Path("skills/delegate-organizer/references/private")
REQUIRED_ENTRIES = {
    "delegate-organizer",
    "lm-mode",
    "lm-project",
    "lm-knowledge",
    "lm-acceptance",
    "lm-archive",
}
SKILL_NAME = re.compile(r"delegate-organizer|lm-[a-z0-9]+(?:-[a-z0-9]+)*")
# shortcut: 只检查包内常规 Markdown 链接目标，遇到复杂 Markdown 扩展时再采用完整解析器。
MARKDOWN_LINK = re.compile(
    r"\]\(\s*(?:<([^>\n]+)>|([^\s)]+))"
    r"|^ {0,3}\[[^\]\n]+\]:\s*(?:<([^>\n]+)>|(\S+))",
    re.MULTILINE,
)
FENCED_BLOCK = re.compile(
    r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ 	]*(?:\n|$)", re.MULTILINE | re.DOTALL
)


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def mapping(value):
    if not isinstance(value, dict):
        raise ValueError("应为键值对象")
    return value


def check_manifests(root, expected_version, errors):
    versions = {}
    for manifest in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
                     ".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
        try:
            data = mapping(json.loads((root / manifest).read_text(encoding="utf-8")))
            if data.get("name") != PLUGIN_NAME:
                raise ValueError(f"name 应为 {PLUGIN_NAME}")
            if manifest.endswith("/plugin.json"):
                if data.get("skills") not in ("./skills", "./skills/"):
                    raise ValueError("skills 必须指向 ./skills")
                if (root / "skills").resolve() != root / "skills" or not (root / "skills").is_dir():
                    raise ValueError("发现路径必须是包内真实的 skills 目录")
                if not nonempty_text(data.get("description")):
                    raise ValueError("description 须为非空文本")
            else:
                entries = data.get("plugins")
                if not isinstance(entries, list) or len(entries) != 1:
                    raise ValueError(f"plugins 应恰有一个 {PLUGIN_NAME} 条目")
                data = mapping(entries[0])
                if data.get("name") != PLUGIN_NAME:
                    raise ValueError(f"plugins[0].name 应为 {PLUGIN_NAME}")
                source = data.get("source")
                if manifest.startswith(".agents/"):
                    if not isinstance(source, dict) or source.get("source") != "local" or source.get("path") != "./":
                        raise ValueError("plugins[0].source 应为指向 ./ 的本地来源")
                elif source != "./":
                    raise ValueError("plugins[0].source 应指向 ./")
                elif "version" not in data:
                    # Claude 市场条目未显式声明时使用对应插件清单的版本。
                    continue
            version = data.get("version")
            if not isinstance(version, str) or not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", version, re.ASCII):
                raise ValueError("version 须为正式发行版本，例如 2.2.0")
            versions[manifest] = version
            if expected_version and version != expected_version:
                errors.append(f"{manifest}: version 是 {version}，期望 {expected_version}")
        except (OSError, ValueError) as error:
            errors.append(f"{manifest}: {error}")
    if len(set(versions.values())) > 1:
        declared = "；".join(f"{path}={version}" for path, version in versions.items())
        errors.append(f"清单版本不一致：{declared}")
    return next(iter(versions.values()), "未知")


def check_skills(root, errors):
    skills_root = root / "skills"
    try:
        if skills_root.is_symlink():
            raise ValueError("发现目录须为包内真实目录")
        entries = sorted(skills_root.iterdir())
    except (OSError, ValueError) as error:
        errors.append(f"skills/: {error}")
        return set()
    found = set()
    for folder in entries:
        path = folder / "SKILL.md"
        name = folder.name
        if not path.exists() and not path.is_symlink():
            if folder.is_dir() and SKILL_NAME.fullmatch(name) and name not in REQUIRED_ENTRIES:
                errors.append(f"skills/{name}/SKILL.md: 缺少独立技能入口")
            continue
        if not SKILL_NAME.fullmatch(name):
            errors.append(f"skills/{name}/SKILL.md: 分发包仅收录 lm-* 和 delegate-organizer 技能")
            continue
        found.add(name)
        try:
            if folder.is_symlink() or path.is_symlink():
                raise ValueError("发现路径必须位于分发包内，技能目录和 SKILL.md 应为实际文件")
            lines = path.read_text(encoding="utf-8").splitlines()
            if not lines or lines[0] != "---" or "---" not in lines[1:]:
                raise ValueError("缺少由 --- 分隔的 YAML 前言")
            end = lines.index("---", 1)
            data = mapping(yaml.safe_load("\n".join(lines[1:end])))
            if data.get("name") != name:
                errors.append(f"{path.relative_to(root)}: name 应与合法目录名 {name} 一致")
            if not nonempty_text(data.get("description")):
                errors.append(f"{path.relative_to(root)}: description 须为非空文本")
            if not isinstance(data.get("disable-model-invocation", False), bool):
                errors.append(f"{path.relative_to(root)}: disable-model-invocation 须为布尔值")
        except (OSError, ValueError, yaml.YAMLError) as error:
            errors.append(f"{path.relative_to(root)}: {error}")

        metadata = folder / "agents/openai.yaml"
        if metadata.exists():
            try:
                data = mapping(yaml.safe_load(metadata.read_text(encoding="utf-8")))
                policy = mapping(data.get("policy", {}))
                if not isinstance(policy.get("allow_implicit_invocation", True), bool):
                    raise ValueError("allow_implicit_invocation 须为布尔值")
            except (OSError, ValueError, yaml.YAMLError) as error:
                errors.append(f"{metadata.relative_to(root)}: {error}")
    for path in sorted(skills_root.rglob("SKILL.md")):
        if len(path.relative_to(skills_root).parts) != 2:
            errors.append(f"{path.relative_to(root)}: 技能入口应位于 skills/<技能名>/SKILL.md")
    if not found:
        errors.append("skills/: 没有发现任何独立技能")
    for name in sorted(REQUIRED_ENTRIES - found):
        errors.append(f"skills/{name}/SKILL.md: 缺少必要入口")
    return found


def check_links(root, errors):
    docs = list(root.glob("*.md"))
    for directory in ("skills", "references", "evals"):
        parent = root / directory
        if parent.is_symlink():
            errors.append(f"{directory}/: 文档目录应位于包内")
            continue
        # 旧评测保留当时的引用，不作为插件文档解析。
        docs.extend(doc for doc in parent.rglob("*.md")
                    if not doc.is_relative_to(root / PRIVATE_RECORDS))
    for doc in sorted(docs):
        try:
            if not doc.resolve().is_relative_to(root):
                raise ValueError("Markdown 源文件位于包外")
            text = doc.read_text(encoding="utf-8")
            text = FENCED_BLOCK.sub(lambda match: "\n" * match[0].count("\n"), text)
            for match in MARKDOWN_LINK.finditer(text):
                link = next(group for group in match.groups() if group is not None)
                if re.match(r"^(?:https?://|mailto:|//)", link, re.IGNORECASE) or link.startswith("#"):
                    continue
                target = unquote(re.split(r"[?#]", link, 1)[0])
                if not target:
                    continue
                line = text.count("\n", 0, match.start()) + 1
                label = f"{doc.relative_to(root)}:{line}"
                if target.startswith(("/", "~", "\\")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target):
                    errors.append(f"{label}: 应使用包内相对链接 {link!r}")
                else:
                    resolved = (doc.parent / target).resolve()
                    if not resolved.is_relative_to(root):
                        errors.append(f"{label}: 链接超出包目录 {link!r}")
                    elif not resolved.exists():
                        errors.append(f"{label}: 链接目标不存在 {link!r}")
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"{doc.relative_to(root)}: {error}")
    return len(docs)


def check_scenarios(root, discovered, errors):
    path = "evals/scenarios.yaml"
    try:
        scenarios = yaml.safe_load((root / path).read_text(encoding="utf-8"))
        if not isinstance(scenarios, list):
            raise ValueError("场景应为列表")
    except (OSError, ValueError, yaml.YAMLError) as error:
        errors.append(f"{path}: {error}")
        return 0, 0

    ids = set()
    covered = set()
    for index, entry in enumerate(scenarios, 1):
        label = f"{path} 第 {index} 组"
        try:
            entry = mapping(entry)
            case_id = entry.get("id")
            if not nonempty_text(case_id) or case_id in ids:
                raise ValueError("id 须为唯一非空文本")
            ids.add(case_id)
            label = f"{path} [{case_id}]"
            coverage = entry.get("coverage")
            if (not isinstance(coverage, list) or not coverage
                    or not all(isinstance(name, str) for name in coverage)):
                raise ValueError("coverage 须明确列出主要覆盖的独立技能")
            if len(coverage) != len(set(coverage)):
                raise ValueError("coverage 包含重复标注")
            unknown = sorted(set(coverage) - discovered)
            if unknown:
                raise ValueError(f"coverage 引用了未发现的技能：{', '.join(unknown)}")
            for kind in ("positive", "negative"):
                case = mapping(entry.get(kind))
                prompt = case.get("prompt")
                criteria = case.get("observe")
                if not isinstance(prompt, str) or not re.search(r"[\u3400-\u9fff]", prompt):
                    raise ValueError(f"{kind}.prompt 须有中文题面")
                if not isinstance(criteria, list) or not criteria or not all(nonempty_text(c) for c in criteria):
                    raise ValueError(f"{kind}.observe 须有可观察判据")
            if entry["positive"]["prompt"].strip() == entry["negative"]["prompt"].strip():
                raise ValueError("正反场景需要不同题面")
            covered.update(coverage)
        except ValueError as error:
            errors.append(f"{label}: {error}")
    for skill in sorted(discovered - covered):
        errors.append(f"{path}: 缺少 {skill} 的有效正反场景覆盖")
    return len(scenarios), len(covered)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--expect-version", help="可选，校验本次冻结的目标版本")
    parser.add_argument("--distribution", action="store_true", help="检查分发副本不含主理私有记录")
    args = parser.parse_args()
    root = args.root.resolve()
    errors = []
    private = root / PRIVATE_RECORDS
    if args.distribution and (private.exists() or private.is_symlink()):
        errors.append(f"{PRIVATE_RECORDS}: 分发副本不可含主理私有记录")
    version = check_manifests(root, args.expect_version, errors)
    skills = check_skills(root, errors)
    documents = check_links(root, errors)
    scenarios, covered = check_scenarios(root, skills, errors)

    for error in errors:
        print(f"失败 {error}", file=sys.stderr)
    print(f"静态结构：{PLUGIN_NAME} {version}，四份清单，{len(skills)} 个技能，{documents} 份 Markdown。")
    print(f"场景目录：{scenarios} 组正反题，覆盖 {covered}/{len(skills)} 个已发现技能（仅检查题库）。")
    print("模型行为、宿主发现与原生调用：未执行。")
    if errors:
        print(f"离线检查失败，共 {len(errors)} 项。", file=sys.stderr)
        return 1
    print("离线检查通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
