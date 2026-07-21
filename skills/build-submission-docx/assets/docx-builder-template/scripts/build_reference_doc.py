# -*- coding: utf-8 -*-
"""
build_reference_doc.py — 生成 pandoc --reference-doc 用的 Word 模板。

包含封面页（主图 + 标题 + 团队名）、正文样式（等线 11pt 1.5 行距）、
标题样式（黑体）、引用样式、代码样式。可直接作为 pandoc 转换 docx
时的参考模板。

用法：
    python scripts/build_reference_doc.py                    # 用 config.yml
    python scripts/build_reference_doc.py --output ref.docx  # 指定输出
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

try:
    import yaml
except ImportError:
    yaml = None

DEFAULT_CONFIG = {
    "output_path": "../doc/submission-reference.docx",
    "cover_image": "",                # 封面主图路径，留空则跳过
    "title": "项目标题",
    "subtitle": "提交资料",
    "team_name": "团队名称",
    "tagline": "—— 项目简述 ——",
    "page_width_cm": 21.0,
    "page_height_cm": 29.7,
    "margin_top_cm": 2.5,
    "margin_bottom_cm": 2.5,
    "margin_left_cm": 2.8,
    "margin_right_cm": 2.8,
    "body_font_east": "等线",
    "body_font_latin": "Calibri",
    "body_size_pt": 11,
    "body_line_spacing": 1.5,
    "heading_font_east": "黑体",
    "heading_font_latin": "Calibri",
    "heading_sizes": [16, 14, 12],
    "cover_title_size_pt": 26,
    "cover_subtitle_size_pt": 18,
    "cover_team_size_pt": 14,
    "cover_image_width_cm": 15.0,
}

SCRIPT_DIR = Path(__file__).resolve().parent


def load_config(config_path: Path | None) -> dict:
    if config_path and config_path.exists() and yaml:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        merged = dict(DEFAULT_CONFIG)
        merged.update(data)
        return merged
    return dict(DEFAULT_CONFIG)


def set_run_font(run, east_asia: str, latin: str, size_pt: float,
                 bold: bool = False, color=None):
    run.font.name = latin
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def configure_styles(doc: Document, cfg: dict):
    normal = doc.styles["Normal"]
    normal.font.name = cfg["body_font_latin"]
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), cfg["body_font_east"])
    normal.font.size = Pt(cfg["body_size_pt"])
    pf = normal.paragraph_format
    pf.line_spacing = cfg["body_line_spacing"]
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)

    sizes = cfg["heading_sizes"]
    heading_specs = [
        ("Heading 1", sizes[0], Pt(14), Pt(8), 1.25),
        ("Heading 2", sizes[1], Pt(10), Pt(6), 1.25),
        ("Heading 3", sizes[2], Pt(8), Pt(4), 1.20),
    ]
    for name, size, sp_before, sp_after, line_spacing in heading_specs:
        h = doc.styles[name]
        h.font.name = cfg["heading_font_latin"]
        h._element.rPr.rFonts.set(qn("w:eastAsia"), cfg["heading_font_east"])
        h.font.size = Pt(size)
        h.font.bold = True
        hp = h.paragraph_format
        hp.space_before = sp_before
        hp.space_after = sp_after
        hp.line_spacing = line_spacing


def configure_quote_style(doc: Document, cfg: dict):
    if "Quote" not in [s.name for s in doc.styles]:
        return
    q = doc.styles["Quote"]
    q.font.name = cfg["body_font_latin"]
    q._element.rPr.rFonts.set(qn("w:eastAsia"), cfg["body_font_east"])
    q.font.size = Pt(10.5)
    q.font.italic = False
    qp = q.paragraph_format
    qp.left_indent = Cm(0.8)
    qp.right_indent = Cm(0.8)
    qp.first_line_indent = None
    qp.line_spacing = 1.35


def configure_code_style(doc: Document, cfg: dict):
    names = {s.name for s in doc.styles}
    if "Source Code" in names:
        sc = doc.styles["Source Code"]
        sc.font.name = "Consolas"
        sc._element.rPr.rFonts.set(qn("w:eastAsia"), cfg["body_font_east"])
        sc.font.size = Pt(10)
        pf = sc.paragraph_format
        pf.first_line_indent = None
        pf.line_spacing = 1.3


def add_cover_page(doc: Document, cfg: dict):
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(24)

    if cfg["cover_image"]:
        hero = doc.add_paragraph()
        hero.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = hero.add_run()
        try:
            run.add_picture(cfg["cover_image"], width=Cm(cfg["cover_image_width_cm"]))
        except FileNotFoundError:
            run.add_text("[封面主图缺失]")
        hero.paragraph_format.space_after = Pt(32)

    t1 = doc.add_paragraph()
    t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t1.paragraph_format.space_after = Pt(10)
    r1 = t1.add_run(cfg["title"])
    set_run_font(r1, cfg["heading_font_east"], cfg["heading_font_latin"],
                 cfg["cover_title_size_pt"], True)

    t2 = doc.add_paragraph()
    t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t2.paragraph_format.space_after = Pt(30)
    r2 = t2.add_run(cfg["subtitle"])
    set_run_font(r2, cfg["heading_font_east"], cfg["heading_font_latin"],
                 cfg["cover_subtitle_size_pt"], True)

    t3 = doc.add_paragraph()
    t3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t3.paragraph_format.space_after = Pt(6)
    r3a = t3.add_run("团队：")
    set_run_font(r3a, cfg["body_font_east"], cfg["body_font_latin"],
                 cfg["body_size_pt"] + 2, False)
    r3b = t3.add_run(cfg["team_name"])
    set_run_font(r3b, cfg["heading_font_east"], cfg["heading_font_latin"],
                 cfg["cover_team_size_pt"], True)

    if cfg.get("tagline"):
        t4 = doc.add_paragraph()
        t4.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r4 = t4.add_run(cfg["tagline"])
        set_run_font(r4, cfg["body_font_east"], cfg["body_font_latin"],
                     cfg["body_size_pt"], False)

    doc.add_page_break()


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 Word 参考模板")
    ap.add_argument("--config", default=str(SCRIPT_DIR.parent / "config.yml"))
    ap.add_argument("--output", default=None)
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(cfg["page_width_cm"])
    section.page_height = Cm(cfg["page_height_cm"])
    section.top_margin = Cm(cfg["margin_top_cm"])
    section.bottom_margin = Cm(cfg["margin_bottom_cm"])
    section.left_margin = Cm(cfg["margin_left_cm"])
    section.right_margin = Cm(cfg["margin_right_cm"])

    configure_styles(doc, cfg)
    configure_quote_style(doc, cfg)
    configure_code_style(doc, cfg)
    add_cover_page(doc, cfg)

    output = Path(args.output or cfg["output_path"])
    if not output.is_absolute():
        output = (SCRIPT_DIR / output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))
    print(f"[OK] 参考模板已保存: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
