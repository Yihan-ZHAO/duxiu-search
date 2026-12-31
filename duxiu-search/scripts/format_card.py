#!/usr/bin/env python3
"""把读秀检索结果 JSON 排成带出处的 Markdown 知识卡片。只读输入文件，可选写出一个 Markdown 文件。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EVIDENCE_LEVELS = ("试读原文", "书目信息", "未获取全文")
EVIDENCE_NOTES = (
    ("试读原文", "在检索结果或试读页直接看到的文字，可作引文。"),
    ("书目信息", "只看到书名、作者、出版信息等题录，没有看到正文。"),
    ("未获取全文", "读秀提示需借阅、文献传递或本馆未购，不能引用正文。"),
)
DEFAULT_DATABASE = "读秀学术搜索（福建省图书馆入口）"


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _cell(value: str) -> str:
    text = " ".join(value.split())
    return text.replace("|", "\\|") if text else "—"


def _inline(value: str) -> str:
    return " ".join(value.split())


def validate(data: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["顶层必须是 JSON 对象"]
    if not _text(data.get("query")):
        problems.append("缺少 query（检索词）")
    hits = data.get("hits")
    if not isinstance(hits, list):
        problems.append("hits 必须是数组（没有结果写 []）")
        hits = []
    for index, hit in enumerate(hits, 1):
        if not isinstance(hit, dict):
            problems.append(f"hits[{index}] 必须是对象")
            continue
        if not _text(hit.get("title")):
            problems.append(f"hits[{index}] 缺少 title（书名或章节名）")
        if _text(hit.get("evidence")) not in EVIDENCE_LEVELS:
            problems.append(f"hits[{index}].evidence 必须是 {' / '.join(EVIDENCE_LEVELS)} 之一")
    points = data.get("points", [])
    if not isinstance(points, list):
        problems.append("points 必须是数组")
        points = []
    for index, point in enumerate(points, 1):
        if not isinstance(point, dict):
            problems.append(f"points[{index}] 必须是对象")
            continue
        if not _text(point.get("text")):
            problems.append(f"points[{index}] 缺少 text（要点）")
        if not _text(point.get("source_title")):
            problems.append(f"points[{index}] 缺少 source_title（出处书名）")
        if _text(point.get("evidence")) not in EVIDENCE_LEVELS:
            problems.append(f"points[{index}].evidence 必须是 {' / '.join(EVIDENCE_LEVELS)} 之一")
    gaps = data.get("gaps", [])
    if not isinstance(gaps, list):
        problems.append("gaps 必须是数组")
    return problems


def render_card(data: dict) -> str:
    query = _inline(_text(data.get("query")))
    searched_at = _text(data.get("searched_at")) or "未记录"
    database = _text(data.get("database")) or DEFAULT_DATABASE
    scope = _text(data.get("scope_note"))
    hits = data.get("hits") or []
    points = data.get("points") or []
    gaps = data.get("gaps") or []

    lines: list[str] = [f"# 读秀知识卡片：{query}", ""]
    lines.append(f"- 检索时间：{searched_at}")
    lines.append(f"- 检索库：{database}")
    lines.append(f"- 检索词：{query}")
    if scope:
        lines.append(f"- 检索范围与限定：{scope}")
    lines.append("")

    lines.append(f"## 一、检到的正版图书与章节（{len(hits)} 条）")
    lines.append("")
    if hits:
        lines.append("| # | 书名 / 章节 | 作者 | 出版社 | 出版年 | 页码 / 章节 | 证据等级 | 链接 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for index, hit in enumerate(hits, 1):
            link = _text(hit.get("link"))
            link_cell = f"[读秀页面]({link})" if link else "—"
            cells = [
                str(index),
                _cell(_text(hit.get("title"))),
                _cell(_text(hit.get("author"))),
                _cell(_text(hit.get("publisher"))),
                _cell(_text(hit.get("year"))),
                _cell(_text(hit.get("page"))),
                _cell(_text(hit.get("evidence"))),
                link_cell,
            ]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("未检索到匹配条目。")
    lines.append("")

    lines.append("## 二、要点与出处")
    lines.append("")
    if points:
        for index, point in enumerate(points, 1):
            text = _inline(_text(point.get("text"))).rstrip("。")
            source = f"《{_inline(_text(point.get('source_title')))}》"
            page = _inline(_text(point.get("page")))
            if page:
                source += f"，{page}"
            evidence = _inline(_text(point.get("evidence")))
            line = f"{index}. {text}——出处：{source}（{evidence}）"
            link = _text(point.get("link"))
            if link:
                line += f" [读秀页面]({link})"
            lines.append(line)
    else:
        lines.append("暂无可归纳的要点。")
    lines.append("")

    lines.append("## 三、暂未覆盖 / 缺口")
    lines.append("")
    gap_items = [_inline(_text(item)) for item in gaps if _text(item)]
    if gap_items:
        for item in gap_items:
            lines.append(f"- {item}")
    else:
        lines.append("- 无")
    lines.append("")

    lines.append("## 证据等级说明")
    lines.append("")
    for name, note in EVIDENCE_NOTES:
        lines.append(f"- **{name}**：{note}")
    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="把读秀检索结果 JSON 排成带出处的 Markdown 知识卡片")
    parser.add_argument("--input", required=True, type=Path, help="检索结果 JSON 文件路径")
    parser.add_argument("--output", type=Path, help="可选：把卡片写入这个 Markdown 文件；不传则打印到屏幕")
    args = parser.parse_args()

    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"读取输入失败：{exc}", file=sys.stderr)
        return 2

    problems = validate(data)
    if problems:
        print("输入校验失败：", file=sys.stderr)
        for item in problems:
            print(f"- {item}", file=sys.stderr)
        return 2

    card = render_card(data)
    if args.output:
        target = args.output.expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(card, encoding="utf-8", newline="\n")
        print(f"已写入：{target}")
    else:
        sys.stdout.write(card)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
