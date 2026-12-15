"""Regenerate BikeFlow deck with python-pptx instead of hand-written OOXML."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
LEGACY_PATH = ROOT / "scripts" / "make_bikeflow_ppt.py"
OUT = ROOT / "docs" / "第11组-基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统.pptx"

NAVY = "0B1F33"
INK = "1F2937"
MUTED = "64748B"
BG = "FFFFFF"
WHITE = "FFFFFF"
LINE = "D9E2EC"
CYAN = "0B7180"
TEAL = "087F70"
BLUE = "1D4F91"
YELLOW = "976A00"
RED = "A33A3D"
PURPLE = "59438F"
PALE_BLUE = "E9F2FF"
PALE_TEAL = "E8FAF6"
PALE_YELLOW = "FFF7DE"
PALE_RED = "FFF0F0"


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color.replace("#", ""))


def load_legacy_module():
    spec = importlib.util.spec_from_file_location("bikeflow_legacy_content", LEGACY_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


PRS: Presentation | None = None


class Slide:
    """Compatibility adapter for the content-building API in the first generator."""

    def __init__(self, number: int, title: str, section: str = ""):
        assert PRS is not None
        self.number = number
        self.title = title
        self.section = section
        layout = PRS.slide_layouts[6]
        self.slide = PRS.slides.add_slide(layout)
        self.bg(BG)

    def bg(self, color: str):
        fill = self.slide.background.fill
        fill.solid()
        fill.fore_color.rgb = rgb(color)

    def shape(self, x, y, w, h, fill=WHITE, line=LINE, kind="rect", radius=False):
        shape_type = MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if radius else MSO_AUTO_SHAPE_TYPE.RECTANGLE
        if kind == "ellipse":
            shape_type = MSO_AUTO_SHAPE_TYPE.OVAL
        sh = self.slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.fill.solid() if fill is not None else sh.fill.background()
        if fill is not None:
            sh.fill.fore_color.rgb = rgb(fill)
        if line is None:
            sh.line.fill.background()
        else:
            sh.line.color.rgb = rgb(line)
            sh.line.width = Pt(0.8)
        return sh

    def text(self, text, x, y, w, h, size=16, color=INK, bold=False, align="left", valign="mid", font="Microsoft YaHei"):
        box = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
        tf.vertical_anchor = {"top": MSO_ANCHOR.TOP, "mid": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}.get(valign, MSO_ANCHOR.MIDDLE)
        align_value = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}.get(align, PP_ALIGN.LEFT)
        for i, line in enumerate(str(text).split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align_value
            p.space_before = Pt(0)
            p.space_after = Pt(0)
            p.line_spacing = 1.05
            run = p.add_run()
            run.text = line
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = rgb(color)
        return box

    def line(self, x1, y1, x2, y2, color=LINE, width=1.5, arrow=False, dash=False):
        sh = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        sh.line.color.rgb = rgb(color)
        sh.line.width = Pt(width)
        return sh

    def image(self, path, x, y, w, h):
        # Keep formula PNGs from being stretched when their intrinsic aspect
        # ratio differs from the logical layout box. Charts also remain inside
        # their requested box with the same visual proportions.
        with PILImage.open(path) as image:
            iw, ih = image.size
        scale = min(w / iw, h / ih)
        draw_w, draw_h = iw * scale, ih * scale
        draw_x, draw_y = x + (w - draw_w) / 2, y + (h - draw_h) / 2
        return self.slide.shapes.add_picture(str(path), Inches(draw_x), Inches(draw_y), width=Inches(draw_w), height=Inches(draw_h))

    def circle(self, cx, cy, r, fill, line_color=None):
        return self.shape(cx - r, cy - r, 2 * r, 2 * r, fill, line_color, "ellipse")

    def header(self, kicker: str, title: str, subtitle: str = ""):
        self.text(kicker.upper(), 0.65, 0.34, 4.5, 0.26, 9.5, CYAN, True)
        self.text(title, 0.65, 0.63, 10.8, 0.45, 24, NAVY, True)
        if subtitle:
            self.text(subtitle, 0.67, 1.13, 11.6, 0.28, 10.5, MUTED)
        self.line(0.65, 1.53, 12.7, 1.53, LINE, 1)

    def footer(self):
        self.text("BikeFlow · 机器学习基础与实践结课项目", 0.65, 7.12, 5.2, 0.16, 8.5, MUTED)
        self.text(f"{self.number:02d}", 12.15, 7.09, 0.55, 0.2, 9, MUTED, True, "right")

    def card(self, x, y, w, h, title="", fill=WHITE, accent=CYAN):
        self.shape(x, y, w, h, fill, LINE, radius=True)
        self.shape(x, y, 0.08, h, accent, accent, radius=True)
        if title:
            self.text(title, x + 0.25, y + 0.18, w - 0.4, 0.25, 12, NAVY, True)


def pill(slide, x, y, w, text, fill, color=NAVY):
    slide.shape(x, y, w, 0.32, fill, fill, radius=True)
    slide.text(text, x + 0.08, y + 0.055, w - 0.16, 0.19, 9.5, color, True, "center")


def metric(slide, x, y, w, label, value, unit="", color=CYAN):
    slide.card(x, y, w, 0.98, fill=WHITE, accent=color)
    slide.text(label, x + 0.2, y + 0.16, w - 0.4, 0.18, 9.5, MUTED)
    slide.text(str(value), x + 0.2, y + 0.38, w - 0.7, 0.32, 22, color, True)
    if unit:
        slide.text(unit, x + w - 0.58, y + 0.49, 0.4, 0.18, 9.5, MUTED, True, "right")


def add_stage(slide, x, y, w, h, num, title, subtitle, color):
    slide.card(x, y, w, h, fill=WHITE, accent=color)
    slide.circle(x + 0.38, y + 0.42, 0.2, color, color)
    slide.text(str(num), x + 0.23, y + 0.28, 0.3, 0.22, 12, WHITE, True, "center")
    slide.text(title, x + 0.7, y + 0.25, w - 0.9, 0.25, 12, NAVY, True)
    slide.text(subtitle, x + 0.25, y + 0.7, w - 0.5, h - 0.85, 10, MUTED)


def section_slide(number, title, question, keywords, slides, part_number):
    s = Slide(number, title)
    # Keep section pages dark, but use a dark navy title for all regular white pages.
    s.bg(NAVY)
    s.shape(0, 0, 0.26, 7.5, CYAN, CYAN)
    s.text(f"PART {part_number:02d}", 0.85, 0.92, 11.6, 0.28, 12, "A9D9E0", True, "center")
    short_title = title.replace("第一部分 ", "").replace("第二部分 ", "").replace("第三部分 ", "").replace("第四部分 ", "").replace("第五部分 ", "").replace("第六部分 ", "")
    s.text(short_title, 0.9, 2.45, 11.5, 0.72, 30, WHITE, True, "center")
    s.line(5.55, 3.48, 7.78, 3.48, CYAN, 2)
    s.text(question, 1.55, 3.82, 10.2, 0.45, 14, "D6E8F0", False, "center")
    x = 3.1
    for i, word in enumerate(keywords):
        width = 1.65 if i < 2 else 1.95
        pill(s, x, 5.05, width, word, "18364D", "C8E9EF")
        x += width + 0.2
    s.text(f"{number:02d}", 12.1, 7.05, 0.5, 0.2, 9, "89A9BA", True, "right")
    return s


def generate():
    global PRS
    PRS = Presentation()
    PRS.slide_width = Inches(13.333)
    PRS.slide_height = Inches(7.5)
    legacy = load_legacy_module()
    # Redirect the content builder to the standards-compliant adapter.
    legacy.Slide = Slide
    legacy.pill = pill
    legacy.metric = metric
    legacy.add_stage = add_stage
    legacy.section_slide = section_slide
    slides = legacy.build_slides()
    PRS.save(OUT)
    legacy.make_notes()
    print(f"generated {OUT} with {len(slides)} slides using python-pptx")


if __name__ == "__main__":
    generate()
