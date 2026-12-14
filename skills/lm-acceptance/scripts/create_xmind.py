#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert Atrium Skill business UAT Markdown to an XMind file.

Design goal: preserve testcase points and change only the presentation form.
The script keeps Markdown as the source of truth. XMind nodes are used for
navigation; detailed testcase points are stored in topic notes to avoid
hundreds of tiny branches that are hard to expand and collapse.
"""

import argparse
import hashlib
import json
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path


CASE_HEADING = re.compile(r"^(?:用例\s+|TC-?\d+(?![A-Za-z0-9]))", re.IGNORECASE)
PRIORITY_PATTERN = re.compile(r"(🔴\s*P0|🟡\s*P1|⚪\s*P2|P0|P1|P2)")
ROOT_STRUCTURE_CLASS = "org.xmind.ui.map.unbalanced.symmetric"
MAIN_TOPIC_STRUCTURE_CLASS = "org.xmind.ui.logic.right"
EMPTY_THUMBNAIL_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)
LEGACY_CONTENT_XML = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" version="2.0">
  <sheet id="sheet-legacy">
    <topic id="topic-legacy" structure-class="org.xmind.ui.map.unbalanced.symmetric">
      <title>This file is generated in XMind JSON format. Please open it with XMind 2020 or later.</title>
    </topic>
  </sheet>
</xmap-content>
"""


class IdGenerator:
    def __init__(self):
        self.index = 0

    def next(self, text=""):
        self.index += 1
        digest = hashlib.md5((str(self.index) + text).encode("utf-8")).hexdigest()[:8]
        return "t-" + digest


def make_topic(id_gen, title, children=None, notes=None, labels=None):
    title = normalize_title(title)
    topic = {
        "id": id_gen.next(title),
        "class": "topic",
        "title": title or "(空内容)",
    }
    if children:
        topic["children"] = {"attached": children}
    if notes:
        topic["notes"] = {"plain": {"content": notes.strip()}}
    if labels:
        topic["labels"] = labels
    return topic


def normalize_title(text):
    text = re.sub(r"\s+", " ", text.strip())
    return text.replace("\\|", "|")


def strip_markdown_inline(text):
    text = text.strip()
    text = re.sub(r"^\[[ xX]\]\s*", "", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return text.strip()


class MarkdownNode:
    def __init__(self, level, title):
        self.level = level
        self.title = strip_markdown_inline(title)
        self.content = []
        self.children = []


def parse_markdown(md_path):
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    id_gen = IdGenerator()

    root_title = md_path.stem
    doc_root = MarkdownNode(0, root_title)
    stack = [doc_root]
    in_code = False

    for line in lines:
        if line.strip().startswith("```"):
            in_code = not in_code
            stack[-1].content.append(line)
            continue
        heading = None if in_code else re.match(r"^(#{1,6})\s+(.+)$", line.strip())
        if heading:
            level = len(heading.group(1))
            title = strip_markdown_inline(heading.group(2))
            if level == 1 and doc_root.title == md_path.stem:
                doc_root.title = title
                continue
            while stack and stack[-1].level >= level:
                stack.pop()
            node = MarkdownNode(level, title)
            stack[-1].children.append(node)
            stack.append(node)
        else:
            stack[-1].content.append(line)

    root = make_topic(id_gen, doc_root.title)
    root["structureClass"] = ROOT_STRUCTURE_CLASS
    root["children"] = {"attached": []}

    def children_of(topic):
        topic.setdefault("children", {}).setdefault("attached", [])
        return topic["children"]["attached"]

    def add_child(parent, title, children=None, notes=None, labels=None):
        topic = make_topic(id_gen, title, children, notes, labels)
        children_of(parent).append(topic)
        return topic

    def clean_note(lines_value):
        compact = []
        blank_seen = False
        for item in lines_value:
            if item.strip():
                compact.append(item.rstrip())
                blank_seen = False
            elif not blank_seen and compact:
                compact.append("")
                blank_seen = True
        return "\n".join(compact).strip()

    def priority_labels(text_value):
        if "P0" in text_value:
            return ["P0"]
        if "P1" in text_value:
            return ["P1"]
        if "P2" in text_value:
            return ["P2"]
        return None

    def split_case_blocks(content_lines):
        blocks = []
        current_title = "说明"
        current_lines = []
        meta_lines = []
        for item in content_lines:
            stripped = item.strip()
            match = re.match(r"^\*\*(.+?)\*\*\s*$", stripped)
            if match:
                if current_lines:
                    blocks.append((current_title, current_lines))
                elif current_title == "说明" and meta_lines:
                    blocks.append((current_title, meta_lines))
                    meta_lines = []
                current_title = strip_markdown_inline(match.group(1))
                current_lines = []
            else:
                if current_title == "说明" and not current_lines:
                    meta_lines.append(item)
                else:
                    current_lines.append(item)
        if current_lines:
            blocks.append((current_title, current_lines))
        elif meta_lines:
            blocks.append(("说明", meta_lines))
        return [(title, clean_note(block_lines)) for title, block_lines in blocks if clean_note(block_lines)]

    def node_to_topic(node, parent):
        content_note = clean_note(node.content)
        title = node.title
        labels = priority_labels(title + "\n" + content_note)
        if title.startswith("用例 "):
            first_line = next((strip_markdown_inline(x) for x in node.content if x.strip()), "")
            display_title = title if not first_line else f"{title} | {first_line}"
            case_topic = add_child(parent, display_title, labels=labels)
            for block_title, note in split_case_blocks(node.content):
                add_child(case_topic, block_title, notes=note)
            for child in node.children:
                node_to_topic(child, case_topic)
            return case_topic

        topic = add_child(parent, title, notes=content_note or None, labels=labels)
        for child in node.children:
            node_to_topic(child, topic)
        return topic

    for child in doc_root.children:
        node_to_topic(child, root)

    return root


def collect_stats(topic):
    stats = {"topics": 1, "cases": 0, "p0": 0, "p1": 0, "p2": 0}
    title = topic.get("title", "")
    if CASE_HEADING.match(title):
        stats["cases"] += 1
    for match in PRIORITY_PATTERN.findall(title):
        if "P0" in match:
            stats["p0"] += 1
        elif "P1" in match:
            stats["p1"] += 1
        elif "P2" in match:
            stats["p2"] += 1
    for child in topic.get("children", {}).get("attached", []):
        child_stats = collect_stats(child)
        for key, value in child_stats.items():
            stats[key] += value
    return stats


def collect_source_stats(md_path):
    text = md_path.read_text(encoding="utf-8")
    return {
        "p0": len(re.findall(r"^🔴\s+\*\*P0\*\*", text, re.M)),
        "p1": len(re.findall(r"^🟡\s+\*\*P1\*\*", text, re.M)),
        "p2": len(re.findall(r"^⚪\s+\*\*P2\*\*", text, re.M)),
    }


def create_xmind(md_path, output_path):
    root_topic = parse_markdown(md_path)
    sheet = {
        "id": str(uuid.uuid4()),
        "revisionId": str(uuid.uuid4()),
        "class": "sheet",
        "title": md_path.stem,
        "topicOverlapping": "overlap",
        "extensions": [
            {
                "provider": "org.xmind.ui.skeleton.structure.style",
                "content": {
                    "centralTopic": ROOT_STRUCTURE_CLASS,
                    "mainTopic": MAIN_TOPIC_STRUCTURE_CLASS,
                },
            }
        ],
        "theme": build_theme(),
        "rootTopic": root_topic,
    }
    content = [sheet]
    metadata = {
        "dataStructureVersion": "2",
        "creator": {"name": "Atrium Skill UAT converter", "version": "3.0.0"},
        "layoutEngineVersion": "3",
    }
    manifest = {
        "file-entries": {
            "content.json": {},
            "metadata.json": {},
            "Thumbnails/thumbnail.png": {},
        }
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.json", json.dumps(content, ensure_ascii=False, separators=(",", ":")))
        zf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
        zf.writestr("content.xml", LEGACY_CONTENT_XML)
        zf.writestr("Thumbnails/", b"")
        zf.writestr("Thumbnails/thumbnail.png", EMPTY_THUMBNAIL_PNG)
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    stats = collect_stats(root_topic)
    stats.update(collect_source_stats(md_path))
    return output_path, stats


def build_theme():
    return {
        "map": {
            "id": str(uuid.uuid4()),
            "properties": {
                "svg:fill": "#ffffff",
                "multi-line-colors": "#D92D20 #F79009 #12B76A #2E90FA #7A5AF8 #667085",
                "line-tapered": "none",
            },
        },
        "centralTopic": {
            "id": str(uuid.uuid4()),
            "properties": {
                "fo:font-family": "NeverMind",
                "fo:font-size": "26pt",
                "fo:font-weight": "600",
                "svg:fill": "#1D2939",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
            },
        },
        "mainTopic": {
            "id": str(uuid.uuid4()),
            "properties": {
                "fo:font-family": "NeverMind",
                "fo:font-size": "16pt",
                "fo:font-weight": "600",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
            },
        },
        "subTopic": {
            "id": str(uuid.uuid4()),
            "properties": {
                "fo:font-family": "NeverMind",
                "fo:font-size": "12pt",
                "fo:font-weight": "400",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
            },
        },
        "skeletonThemeId": "atrium-skill-uat-balanced-logic",
        "colorThemeId": "atrium-skill-uat-balanced",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Convert Atrium Skill business UAT Markdown to XMind.")
    parser.add_argument("markdown", help="source testcase markdown")
    parser.add_argument("-o", "--output", help="output .xmind path")
    args = parser.parse_args(argv)

    md_path = Path(args.markdown).expanduser().resolve()
    if not md_path.exists():
        raise SystemExit(f"Markdown file not found: {md_path}")
    output_path = Path(args.output).expanduser().resolve() if args.output else md_path.with_suffix(".xmind")

    xmind_path, stats = create_xmind(md_path, output_path)
    print(f"✅ XMind文件已创建：{xmind_path}")
    print(
        "📌 转换统计："
        f"节点 {stats['topics']}，用例标题 {stats['cases']}，"
        f"P0 {stats['p0']}，P1 {stats['p1']}，P2 {stats['p2']}"
    )


if __name__ == "__main__":
    main()
