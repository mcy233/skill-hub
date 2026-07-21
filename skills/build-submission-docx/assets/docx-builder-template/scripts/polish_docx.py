# -*- coding: utf-8 -*-
"""
polish_docx.py — 对 pandoc 生成的 docx 做排版润色。

功能：
  · 强制 A4 页边距
  · 正文段落：两端对齐 + 2字符首行缩进 + 1.5行距 + 等线11pt
  · 标题/代码/引用/列表/表格：左对齐、无首行缩进、单独字体配置
  · 表格统一 Table Grid 样式 + 可读字体

用法：
    python scripts/polish_docx.py --input draft.docx --output polished.docx
    python scripts/polish_docx.py --input draft.docx            # 原地覆盖
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

LEFT_ALIGN_STYLES = (
    "TOC", "List", "Caption", "Title", "Subtitle",
    "Source Code", "Verbatim", "Code", "Quote", "Intense Quote",
    "Block Text", "No Spacing",
)


def set_run_font(run, east_asia: str, latin: str, size_pt: float):
    run.font.name = latin
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size_pt)


def is_heading(style_name: str) -> bool:
    return style_name.startswith("Heading")


def is_left_align_only(style_name: str) -> bool:
    return any(style_name.startswith(s) for s in LEFT_ALIGN_STYLES)


def polish_paragraph(para, cfg: dict):
    text = (para.text or "").strip()
    style_name = para.style.name if para.style else ""
    pf = para.paragraph_format

    if is_heading(style_name):
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.first_line_indent = None
        return

    if not text:
        return

    if is_left_align_only(style_name):
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.first_line_indent = None
        pf.line_spacing = 1.35
        pf.space_before = Pt(2)
        pf.space_after = Pt(2)
        for run in para.runs:
            if style_name.startswith(("Source Code", "Verbatim", "Code")):
                set_run_font(run, cfg["body_font_east"], "Consolas", 10)
            elif style_name.startswith(("Quote", "Intense Quote", "Block Text")):
                set_run_font(run, cfg["body_font_east"], cfg["body_font_latin"], 10.5)
                run.font.italic = False
        return

    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Cm(cfg["first_line_indent_cm"])
    pf.line_spacing = cfg["body_line_spacing"]
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    for run in para.runs:
        set_run_font(run, cfg["body_font_east"], cfg["body_font_latin"], cfg["body_size_pt"])


def polish_tables(doc: Document, cfg: dict):
    for table in doc.tables:
        table.style = "Table Grid"
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    para.paragraph_format.first_line_indent = None
                    para.paragraph_format.line_spacing = 1.3
                    para.paragraph_format.space_after = Pt(2)
                    for run in para.runs:
                        set_run_font(run, cfg["body_font_east"], cfg["body_font_latin"], 10.5)


def main() -> int:
    ap = argparse.ArgumentParser(description="润色 docx 排版")
    ap.add_argument("--input", required=True, help="输入 docx 路径")
    ap.add_argument("--output", default=None, help="输出路径（默认覆盖原文件）")
    ap.add_argument("--config", default=str(Path(__file__).resolve().parent.parent / "config.yml"))
    args = ap.parse_args()

    try:
        import yaml
        cfg_path = Path(args.config)
        if cfg_path.exists() and yaml:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        else:
            cfg = {}
    except ImportError:
        cfg = {}

    cfg.setdefault("body_font_east", "等线")
    cfg.setdefault("body_font_latin", "Calibri")
    cfg.setdefault("body_size_pt", 11)
    cfg.setdefault("body_line_spacing", 1.5)
    cfg.setdefault("first_line_indent_cm", 0.74)
    cfg.setdefault("margin_top_cm", 2.5)
    cfg.setdefault("margin_bottom_cm", 2.5)
    cfg.setdefault("margin_left_cm", 2.8)
    cfg.setdefault("margin_right_cm", 2.8)

    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve() if args.output else in_path

    doc = Document(str(in_path))
    for section in doc.sections:
        section.top_margin = Cm(cfg["margin_top_cm"])
        section.bottom_margin = Cm(cfg["margin_bottom_cm"])
        section.left_margin = Cm(cfg["margin_left_cm"])
        section.right_margin = Cm(cfg["margin_right_cm"])

    for para in doc.paragraphs:
        polish_paragraph(para, cfg)
    polish_tables(doc, cfg)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"[OK] 润色完成: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
