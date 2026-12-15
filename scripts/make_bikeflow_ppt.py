from __future__ import annotations

import json
import math
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "第11组-基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统.pptx"
NOTES = ROOT / "docs" / "BikeFlow_答辩讲稿.md"

P_W, P_H = 13.333, 7.5
EMU = 914400

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("a", A)
ET.register_namespace("p", P)
ET.register_namespace("r", R)

NAVY = "0B1F33"
INK = "1F2937"
MUTED = "64748B"
BG = "F6F9FC"
WHITE = "FFFFFF"
LINE = "D9E2EC"
CYAN = "16A6B6"
TEAL = "18B7A0"
BLUE = "3878D8"
YELLOW = "F4B942"
RED = "E56B6F"
PURPLE = "8067C7"
PALE_BLUE = "E9F2FF"
PALE_TEAL = "E8FAF6"
PALE_YELLOW = "FFF7DE"
PALE_RED = "FFF0F0"
FORMULA_DIR = ROOT / "images" / "formulas"
FORMULA_BACKGROUNDS = {
    "kmeans_x.png": WHITE,
    "kmeans_y.png": WHITE,
    "kmeans_objective.png": PALE_BLUE,
    "silhouette.png": PALE_BLUE,
    "davies_bouldin.png": PALE_TEAL,
    "wcss.png": PALE_YELLOW,
    "forecast_nonnegative.png": PALE_TEAL,
    "rf_prediction.png": PALE_TEAL,
    "rf_mse.png": PALE_TEAL,
    "mdi_decrease.png": PALE_BLUE,
    "mdi_importance_label.png": PALE_BLUE,
    "mdi_importance_sum.png": PALE_BLUE,
    "mae.png": PALE_TEAL,
    "rmse.png": PALE_BLUE,
    "r2.png": PALE_YELLOW,
    "dqn_state_inventory.png": WHITE,
    "dqn_state_demand.png": WHITE,
    "dqn_reward_1.png": PALE_YELLOW,
    "dqn_reward_2.png": PALE_YELLOW,
    "bellman_target.png": PALE_BLUE,
    "dqn_q_values.png": PALE_TEAL,
    "dqn_target_short.png": PALE_TEAL,
    "bellman_loss_line1.png": PALE_BLUE,
    "bellman_loss_line2.png": PALE_BLUE,
    "td_error.png": PALE_BLUE,
    "huber_loss_small.png": PALE_BLUE,
    "huber_loss_large.png": PALE_BLUE,
}


def render_formula(filename: str, expression: str, fontsize: float = 22, color: str = NAVY) -> Path:
    """Render a tightly cropped, black LaTeX-style formula PNG."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import math_to_image
    from PIL import Image, ImageOps

    FORMULA_DIR.mkdir(parents=True, exist_ok=True)
    output = FORMULA_DIR / filename
    # The color argument is retained for call-site compatibility, but all
    # formulas are intentionally black for consistent contrast.
    math_to_image(
        f"${expression}$",
        output,
        prop=FontProperties(family="STIXGeneral", size=fontsize),
        dpi=240,
        format="png",
        color="#000000",
    )
    # Make the image background exactly match the card where it is placed.
    # This avoids a white rectangle if a viewer handles PNG transparency
    # differently from PowerPoint.
    background = FORMULA_BACKGROUNDS.get(filename, WHITE)
    # math_to_image may emit an opaque white canvas. Convert luminance into
    # alpha so only the black glyphs remain, then composite them onto the
    # exact card color.
    raw = Image.open(output).convert("RGB")
    alpha = ImageOps.invert(ImageOps.grayscale(raw))
    formula = Image.new("RGBA", raw.size, (0, 0, 0, 0))
    formula.putalpha(alpha)
    canvas = Image.new("RGBA", raw.size, f"#{background}")
    canvas.alpha_composite(formula)
    canvas.convert("RGB").save(output)
    raw.close()
    return output


def q(ns: str, name: str) -> str:
    return "{" + ns + "}" + name


def emu(v: float) -> int:
    return int(round(v * EMU))


def E(parent, ns: str, name: str, attrib: dict | None = None):
    return ET.SubElement(parent, q(ns, name), attrib or {})


def sp_tree(parent):
    """Create the required PowerPoint shape-tree boilerplate."""
    tree = E(parent, P, "spTree")
    nv = E(tree, P, "nvGrpSpPr")
    E(nv, P, "cNvPr", {"id": "1", "name": ""})
    E(nv, P, "cNvGrpSpPr")
    E(nv, P, "nvPr")
    E(tree, P, "grpSpPr")
    return tree


def solid_fill(parent, color: str):
    sf = E(parent, A, "solidFill")
    E(sf, A, "srgbClr", {"val": color})


def no_fill(parent):
    E(parent, A, "noFill")


def line_fill(parent, color: str, width: int = 1000):
    ln = E(parent, A, "ln", {"w": str(width)})
    sf = E(ln, A, "solidFill")
    E(sf, A, "srgbClr", {"val": color})
    E(ln, A, "prstDash", {"val": "solid"})
    return ln


class Slide:
    def __init__(self, number: int, title: str, section: str = ""):
        self.number = number
        self.title = title
        self.section = section
        self.root = ET.Element(q(P, "sld"), {"showMasterSp": "1", "showMasterPhAnim": "1"})
        self.bg(BG)
        cSld = E(self.root, P, "cSld")
        self.spTree = sp_tree(cSld)
        # id=1 is reserved by the root group shape in spTree.
        self.shape_id = 2

    def bg(self, color: str):
        old = self.root.find(q(P, "bg"))
        if old is not None:
            self.root.remove(old)
        bg = E(self.root, P, "bg")
        bgPr = E(bg, P, "bgPr")
        solid_fill(bgPr, color)
        E(bgPr, A, "effectLst")
        self.root.remove(bg)
        self.root.insert(0, bg)

    def _nv(self, sp, name: str):
        nv = E(sp, P, "nvSpPr")
        E(nv, P, "cNvPr", {"id": str(self.shape_id), "name": name})
        self.shape_id += 1
        E(nv, P, "cNvSpPr")
        E(nv, P, "nvPr")

    def _xfrm(self, spPr, x, y, w, h):
        xfrm = E(spPr, A, "xfrm")
        E(xfrm, A, "off", {"x": str(emu(x)), "y": str(emu(y))})
        E(xfrm, A, "ext", {"cx": str(emu(w)), "cy": str(emu(h))})

    def shape(self, x, y, w, h, fill=WHITE, line=LINE, kind="rect", radius=False):
        sp = E(self.spTree, P, "sp")
        self._nv(sp, f"shape-{self.shape_id}")
        spPr = E(sp, P, "spPr")
        self._xfrm(spPr, x, y, w, h)
        geom = E(spPr, A, "prstGeom", {"prst": "roundRect" if radius else kind})
        E(geom, A, "avLst")
        if fill is None:
            no_fill(spPr)
        else:
            solid_fill(spPr, fill)
        if line is None:
            ln = E(spPr, A, "ln")
            no_fill(ln)
        else:
            line_fill(spPr, line, 1000)
        return sp

    def text(self, text, x, y, w, h, size=16, color=INK, bold=False, align="left", valign="mid", font="Microsoft YaHei"):
        sp = E(self.spTree, P, "sp")
        self._nv(sp, f"text-{self.shape_id}")
        spPr = E(sp, P, "spPr")
        self._xfrm(spPr, x, y, w, h)
        geom = E(spPr, A, "prstGeom", {"prst": "rect"})
        E(geom, A, "avLst")
        no_fill(spPr)
        ln = E(spPr, A, "ln")
        no_fill(ln)
        tx = E(sp, P, "txBody")
        E(tx, A, "bodyPr", {"wrap": "square", "anchor": {"top": "t", "mid": "ctr", "bottom": "b"}.get(valign, "ctr"), "lIns": "0", "rIns": "0", "tIns": "0", "bIns": "0", "spAutoFit": "1"})
        E(tx, A, "lstStyle")
        lines = str(text).split("\n")
        for line in lines:
            p = E(tx, A, "p")
            pPr = E(p, A, "pPr", {"algn": {"left": "l", "center": "ctr", "right": "r"}.get(align, "l")})
            if line.startswith("• "):
                E(pPr, A, "buChar", {"char": "•"})
                line = line[2:]
            r = E(p, A, "r")
            rPr = E(r, A, "rPr", {"lang": "zh-CN", "sz": str(int(size * 100)), "b": "1" if bold else "0"})
            solid_fill(rPr, color)
            E(rPr, A, "latin", {"typeface": font})
            E(rPr, A, "ea", {"typeface": font})
            E(rPr, A, "cs", {"typeface": font})
            E(r, A, "t").text = line
            E(p, A, "endParaRPr", {"lang": "zh-CN", "sz": str(int(size * 100))})
        return sp

    def line(self, x1, y1, x2, y2, color=LINE, width=1.5, arrow=False, dash=False):
        sp = E(self.spTree, P, "sp")
        self._nv(sp, f"line-{self.shape_id}")
        spPr = E(sp, P, "spPr")
        self._xfrm(spPr, min(x1, x2), min(y1, y2), max(abs(x2 - x1), 0.01), max(abs(y2 - y1), 0.01))
        geom = E(spPr, A, "prstGeom", {"prst": "line"})
        E(geom, A, "avLst")
        ln = line_fill(spPr, color, int(width * 12700))
        if arrow:
            E(ln, A, "tailEnd", {"type": "none"})
            E(ln, A, "headEnd", {"type": "triangle"})
        if dash:
            for prst in ln.findall(q(A, "prstDash")):
                prst.set("val", "dash")
        return sp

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
    s.bg(NAVY)
    s.shape(0, 0, 0.26, P_H, CYAN, CYAN)
    s.text(f"PART {part_number:02d}", 0.85, 1.03, 2.4, 0.35, 14, CYAN, True)
    s.text(title, 0.82, 1.62, 11.5, 0.8, 32, WHITE, True)
    s.text(question, 0.85, 2.62, 9.9, 0.55, 17, "D6E8F0")
    x = 0.85
    for i, word in enumerate(keywords):
        pill(s, x, 4.25, 1.65 if i < 2 else 1.95, word, "18364D", "C8E9EF")
        x += 1.86 if i < 2 else 2.15
    s.text(slides, 0.85, 5.88, 11.2, 0.46, 12, "AFC8D5")
    s.text(f"{number:02d}", 12.1, 7.05, 0.5, 0.2, 9, "89A9BA", True, "right")
    return s


def load_data():
    def read(name):
        return json.loads((ROOT / "backend/data/processed" / name).read_text(encoding="utf-8"))
    loss_path = ROOT / "backend/data/processed" / "dqn_loss_curve.json"
    dqn_loss = json.loads(loss_path.read_text(encoding="utf-8")) if loss_path.exists() else {"points": []}
    return read("station_clusters.json"), read("forecast_results.json"), read("dqn_metrics.json"), read("dispatch_trajectory.json"), dqn_loss


def build_slides():
    clusters, forecast, dqn, trajectory, dqn_loss = load_data()
    rf_overall = forecast["metrics"]["overall"]
    slides = []
    n = 1

    # 01 cover
    s = Slide(n, "BikeFlow")
    s.bg(NAVY)
    s.shape(0.0, 0.0, 0.27, P_H, CYAN, CYAN)
    s.circle(10.75, 2.1, 1.48, "123752", "123752")
    s.circle(10.75, 2.1, 0.92, "173F60", "173F60")
    s.circle(10.75, 2.1, 0.28, CYAN, CYAN)
    s.line(9.22, 1.08, 12.32, 3.16, "2A5C77", 2)
    s.line(9.22, 3.16, 12.32, 1.08, "2A5C77", 2)
    s.text("机器学习基础与实践 · 结课项目", 0.9, 0.87, 6.2, 0.25, 12, CYAN, True)
    s.text("BikeFlow", 0.86, 1.58, 7.8, 0.72, 42, WHITE, True)
    s.text("基于聚类、随机森林与深度强化学习的\n共享单车供需预测及动态调度系统", 0.9, 2.55, 8.2, 1.0, 24, "DCEAF1", True)
    s.text("从真实骑行数据，到可视化、可交互、可复现的端到端系统", 0.9, 4.2, 8.5, 0.35, 14, "AFC8D5")
    pill(s, 0.9, 5.28, 1.75, "无监督学习", "18364D", "C8E9EF")
    pill(s, 2.82, 5.28, 1.75, "监督学习", "18364D", "C8E9EF")
    pill(s, 4.74, 5.28, 1.75, "强化学习", "18364D", "C8E9EF")
    s.text("汇报重点：代码模块 · 模型输入/输出 · 系统闭环 · 实测结果", 0.9, 6.32, 8.6, 0.3, 12, "AFC8D5")
    slides.append(s); n += 1

    # 02 contents
    s = Slide(n, "目录")
    s.header("ROADMAP", "汇报主线", "从业务问题出发，说明三种学习范式如何接力，最后落到完整系统的部署与评估。")
    items = [("01", "业务场景", "为什么需要“预测 + 调度”", CYAN), ("02", "数据与无监督", "如何从站点得到运营片区", BLUE), ("03", "监督学习", "如何预测下一小时需求", TEAL), ("04", "强化学习", "如何根据预测做动态调度", PURPLE), ("05", "系统工程", "如何通过前后端交互呈现", YELLOW), ("06", "结论与展望", "结果、局限与下一步", RED)]
    for i, (num, title, sub, color) in enumerate(items):
        x = 0.8 + (i % 3) * 4.15; y = 2.05 + (i // 3) * 1.8
        s.card(x, y, 3.55, 1.32, fill=WHITE, accent=color)
        s.text(num, x + 0.25, y + 0.22, 0.55, 0.28, 18, color, True)
        s.text(title, x + 0.95, y + 0.2, 2.2, 0.25, 14, NAVY, True)
        s.text(sub, x + 0.95, y + 0.62, 2.3, 0.35, 10.5, MUTED)
    s.text("建议讲法：每个算法模块都按“问题 → 输入 → 核心逻辑 → 输出 → 指标”展开。", 0.82, 6.25, 11.8, 0.34, 13, NAVY, True)
    s.footer(); slides.append(s); n += 1

    # Part 1
    slides.append(section_slide(n, "第一部分 业务场景介绍", "先把共享单车的运营问题抽象成一个可学习、可部署的决策链路。", ["场景", "目标", "闭环"], "对应后续：数据输入、三类模型、前后端交互与最终评测。", 1)); n += 1
    s = Slide(n, "业务问题")
    s.header("PART 01 · 场景", "需求潮汐失衡", "同一座城市中，不同片区的需求随时间迁移；静态平均分配会带来局部缺车。")
    add_stage(s, 0.8, 2.02, 2.65, 1.55, 1, "早高峰", "居住区 → 交通枢纽\n借车需求快速上升", CYAN)
    s.line(3.55, 2.8, 4.15, 2.8, CYAN, 2, True)
    add_stage(s, 4.2, 2.02, 2.65, 1.55, 2, "片区失衡", "一侧库存被借空\n另一侧车辆堆积", RED)
    s.line(6.95, 2.8, 7.55, 2.8, RED, 2, True)
    add_stage(s, 7.6, 2.02, 2.65, 1.55, 3, "用户流失", "需求未被满足\n服务率下降", YELLOW)
    s.line(10.35, 2.8, 10.95, 2.8, YELLOW, 2, True)
    add_stage(s, 11.0, 2.02, 1.55, 1.55, 4, "调度", "提前\n搬车", TEAL)
    s.card(0.8, 4.25, 11.75, 1.45, "项目目标", fill=PALE_BLUE, accent=BLUE)
    s.text("把“站点级空间结构、下一小时需求、跨片区搬车”串成一条闭环：", 1.1, 4.75, 5.8, 0.26, 15, NAVY, True)
    s.text("• 无监督学习：把 30 个站点聚合为 3 个运营片区\n• 监督学习：预测每个片区下一小时借车需求\n• 强化学习：根据库存与预测需求选择调度动作", 7.05, 4.55, 4.95, 0.85, 11, INK)
    s.text("系统约束：30 个核心站点 · 3 个运营片区 · 120 辆车 · 24 小时 episode；目标是形成可启动、可交互、可解释的闭环系统。", 0.9, 6.25, 11.2, 0.3, 10.8, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "端到端架构")
    s.header("PART 01 · 架构", "端到端系统架构", "每个脚本输出下一阶段所需的结构化数据或模型，FastAPI 启动时不重新训练。")
    stages = [("原始数据", "prepare_data.py", "CSV.ZIP → Parquet / CSV", CYAN), ("空间聚类", "clustering.py", "站点 → 片区标签", BLUE), ("需求预测", "forecasting.py", "历史特征 → 预测值", TEAL), ("调度智能体", "bike_env.py + train_dqn.py", "状态 → 动作", PURPLE), ("Web 平台", "app.py + App.vue", "JSON → 图表 / 交互", YELLOW)]
    for i, (a, b, c, color) in enumerate(stages):
        x = 0.85 + i * 2.43
        add_stage(s, x, 2.15, 1.95, 2.0, i + 1, a, b + "\n\n" + c, color)
        if i < 4: s.line(x + 1.97, 3.15, x + 2.35, 3.15, color, 1.5, True)
    s.card(0.85, 4.75, 11.5, 1.05, fill=PALE_YELLOW, accent=YELLOW)
    s.text("关键接口", 1.1, 5.02, 1.2, 0.25, 12, NAVY, True)
    s.text("station_clusters.json → forecast_results.json → forecast_all_dates.parquet → dqn_metrics.json / dispatch_trajectory.json → REST API", 2.35, 5.0, 9.5, 0.35, 11, INK)
    s.footer(); slides.append(s); n += 1

    # Part 2
    slides.append(section_slide(n, "第二部分 数据与无监督学习", "如何把真实骑行数据整理成稳定的空间单元，并让聚类结果能服务后续预测与调度？", ["数据", "K-means", "片区"], "本部分输出：3 个片区、站点标签、片区级小时需求序列。", 2)); n += 1
    s = Slide(n, "数据预处理与空间投影")
    s.header("PART 02 · 数据", "数据预处理与空间投影", "先筛选 Top30 站点、保留封闭行程并补齐小时序列，再把经纬度转换为千米坐标，形成 K-means 的二维输入。")
    s.card(0.85, 1.9, 5.5, 3.95, "输入 / 预处理", fill=WHITE, accent=BLUE)
    s.image(render_formula("kmeans_x.png", r"x=(\mathrm{lng}-\mathrm{lng}_0)\times111\cos(\mathrm{lat}_0)", 20), 1.05, 2.45, 4.9, 0.5)
    s.image(render_formula("kmeans_y.png", r"y=(\mathrm{lat}-\mathrm{lat}_0)\times111", 20), 1.05, 2.98, 4.9, 0.5)
    s.text("输入：X=[x_km, y_km] ∈ R²\n\n参考中心：(40.73°N, −74.035°W)\nK = 3 · random_state = 42", 1.15, 3.62, 4.7, 1.35, 14, INK)
    s.card(6.75, 1.9, 5.55, 3.95, "优化目标", fill=PALE_BLUE, accent=CYAN)
    s.text("最小化簇内平方和：", 7.1, 2.35, 4.5, 0.25, 14, NAVY, True)
    s.image(render_formula("kmeans_objective.png", r"J=\sum_{k=1}^{K}\sum_{\mathbf{x}\in C_k}\left\|\mathbf{x}-\boldsymbol{\mu}_k\right\|^2", 23), 7.05, 2.7, 4.8, 1.35)
    s.text("每次迭代：\n① 分配：样本归到最近中心\n② 更新：用簇内均值更新中心\n③ 收敛：中心变化足够小或达到上限", 7.1, 4.25, 4.6, 1.0, 12, INK)
    s.text("数据链路：CSV.ZIP → Top30 站点 → 封闭行程 → 小时序列；有效行程 121,974 条，连续时间轴 2,208 小时。", 0.9, 6.22, 11.2, 0.32, 10.8, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "K-means 算法流程")
    s.header("PART 02 · 原理", "分配—更新迭代", "算法不断让样本靠近所属中心，同时让中心移动到簇内均值，直到目标函数基本不再下降。")
    flow = [("初始化", "选择 K 个初始质心", CYAN), ("分配", "每个点归入最近质心", BLUE), ("更新", "用簇内均值更新质心", TEAL), ("收敛", "中心变化 / 目标下降足够小", PURPLE)]
    for i, (t, body, c) in enumerate(flow):
        x = 0.9 + i * 3.0; add_stage(s, x, 2.05, 2.45, 1.7, i + 1, t, body, c)
        if i < 3: s.line(x + 2.48, 2.9, x + 2.87, 2.9, c, 1.5, True)
    s.card(0.9, 4.45, 5.35, 1.25, "每轮计算的对象", fill=PALE_BLUE, accent=BLUE)
    s.text("Assignment：比较点到 K 个中心的欧氏距离\nUpdate：对每个簇的 x、y 分别求均值", 1.2, 4.82, 4.7, 0.55, 12, INK, True)
    s.card(6.55, 4.45, 5.55, 1.25, "为什么可能得到局部最优？", fill=PALE_YELLOW, accent=YELLOW)
    s.text("目标函数是非凸的；不同初始中心可能收敛到不同划分，因此需要多次初始化并比较结果。", 6.85, 4.82, 4.95, 0.55, 12, INK)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "K-means 库实现细节")
    s.header("PART 02 · sklearn", "初始化与多次重启", "本项目使用 `KMeans(n_clusters=3, n_init=10, random_state=42)`。")
    s.card(0.85, 1.95, 3.55, 3.95, "① 初始质心：K-means++", fill=PALE_BLUE, accent=BLUE)
    s.text("第一个中心：从样本中随机选\n\n后续中心：按“到最近已选中心的距离²”加权抽样\n\n距离越远，被选为新中心的概率越大，通常比纯随机初始化更稳定。", 1.2, 2.48, 2.85, 2.55, 12, INK)
    s.card(4.7, 1.95, 3.55, 3.95, "② n_init=10", fill=PALE_TEAL, accent=TEAL)
    s.text("完整运行 10 次：\n每次重新生成一组初始中心\n\n每次都执行完整的分配—更新迭代\n\n保留簇内平方和最小的一次，而不是按轮廓系数 / 戴维斯–鲍丁指数选择。", 5.05, 2.48, 2.85, 2.55, 12, INK)
    s.card(8.55, 1.95, 3.65, 3.95, "③ 本项目的确定性", fill=PALE_YELLOW, accent=YELLOW)
    s.text("random_state=42\n→ 多次运行可复现\n\nalgorithm 默认使用 Lloyd 迭代\n\n轮廓系数、戴维斯–鲍丁指数由项目额外计算，用于报告聚类质量，不参与 KMeans.fit 的内部选优。", 8.9, 2.48, 2.95, 2.55, 12, INK)
    s.text("重点：n_init 的内部选择依据是最低簇内平方和；本项目的轮廓系数 / 戴维斯–鲍丁指数属于外部评估。", 0.9, 6.25, 11.3, 0.3, 12, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "聚类结果")
    s.header("PART 02 · 结果", "片区聚类结果", "每个片区保留站点标签、几何中心与历史吞吐量，并为后续 groupby 聚合提供键。")
    # mini map
    s.card(0.8, 1.9, 5.4, 4.55, "30 个站点的局部平面分布", fill=WHITE, accent=BLUE)
    stations = clusters["stations"]
    xs = [st.get("x_km", 0) for st in stations]; ys = [st.get("y_km", 0) for st in stations]
    minx, maxx = min(xs) - .2, max(xs) + .2; miny, maxy = min(ys) - .2, max(ys) + .2
    def mapxy(xv, yv): return 1.15 + (xv - minx) / (maxx - minx) * 4.55, 2.45 + (maxy - yv) / (maxy - miny) * 3.25
    colors = [CYAN, BLUE, PURPLE]
    for st in stations:
        xx, yy = mapxy(st.get("x_km", 0), st.get("y_km", 0)); s.circle(xx, yy, 0.055, colors[st["cluster_id"]], colors[st["cluster_id"]])
    for c in clusters["cluster_centers"]:
        xx, yy = mapxy(c["center_x_km"], c["center_y_km"]); s.circle(xx, yy, 0.11, WHITE, colors[c["cluster_id"]]); s.circle(xx, yy, 0.035, colors[c["cluster_id"]], colors[c["cluster_id"]])
    s.text("x / km", 5.15, 5.88, 0.6, 0.18, 8, MUTED); s.text("y / km", 1.0, 2.28, 0.6, 0.18, 8, MUTED)
    for i, c in enumerate(clusters["cluster_stats"]):
        x = 6.55; y = 1.92 + i * 1.45
        s.card(x, y, 5.55, 1.18, fill=WHITE, accent=colors[i])
        s.text(c["name"], x + 0.25, y + 0.17, 4.85, 0.23, 11, NAVY, True)
        s.text(f"{c['station_count']} 站点   借车 {c['total_pickups']:,}   还车 {c['total_returns']:,}", x + 0.25, y + 0.61, 4.95, 0.22, 10.5, MUTED)
    s.text("质量评价：轮廓系数=0.4314（越大越好） · 戴维斯–鲍丁指数=0.7406（越小越好） · 簇内平方和=16.75；3 个片区可用于后续预测与调度。", 0.85, 6.62, 11.4, 0.25, 10.2, NAVY, True, "center")
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "三个聚类指标如何定义")
    s.header("PART 02 · 指标", "聚类指标定义", "三个指标方向不同，不能只看一个数；其中簇内平方和还会随 K 增大而单调下降。")
    s.card(0.8, 1.95, 3.8, 3.95, "轮廓系数 ↑", fill=PALE_BLUE, accent=BLUE)
    s.image(render_formula("silhouette.png", r"s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}", 22), 1.05, 2.55, 3.3, 0.72)
    s.text("a(i)：样本到本簇其他点的平均距离\nb(i)：样本到最近其他簇的平均距离\n\n范围 [−1, 1]；越接近 1 越好。", 1.15, 3.48, 3.1, 1.55, 12, INK)
    s.card(4.78, 1.95, 3.8, 3.95, "戴维斯–鲍丁指数 ↓", fill=PALE_TEAL, accent=TEAL)
    s.image(render_formula("davies_bouldin.png", r"\mathrm{DBI}=\frac{1}{K}\sum_{i=1}^{K}\max_{j\ne i}\frac{S_i+S_j}{M_{ij}}", 17), 5.05, 2.55, 3.25, 0.92)
    s.text("S：簇内离散程度\nM：两个簇中心距离\n\n越小表示簇内更紧、簇间更远。", 5.13, 3.65, 3.1, 1.35, 12, INK)
    s.card(8.76, 1.95, 3.8, 3.95, "簇内平方和 ↓", fill=PALE_YELLOW, accent=YELLOW)
    s.image(render_formula("wcss.png", r"\mathrm{WCSS}=\sum_{k=1}^{K}\sum_{\mathbf{x}\in C_k}\left\|\mathbf{x}-\boldsymbol{\mu}_k\right\|^2", 18), 9.05, 2.55, 3.25, 0.82)
    s.text("每个样本到所属中心的距离平方和。\n\nK 越大通常越小，因此更适合结合“肘部”或业务约束选择 K，不能单独证明 K=3 最优。", 9.11, 3.55, 3.1, 1.45, 12, INK)
    s.text("本项目结果：轮廓系数=0.4314 · 戴维斯–鲍丁指数=0.7406 · 簇内平方和=16.75。", 0.9, 6.25, 11.3, 0.3, 11.2, NAVY, True)
    s.footer(); slides.append(s); n += 1
    # Part 3
    slides.append(section_slide(n, "第三部分 监督学习：随机森林需求预测", "如何用历史规律预测每个片区下一小时的借车需求，并把预测结果交给调度智能体？", ["特征工程", "随机森林", "预测"], "本部分输出：3 个片区 × 每小时的预测需求、测试指标与特征重要性。", 3)); n += 1
    s = Slide(n, "时序特征工程")
    s.header("PART 03 · 输入", "需求预测目标", "关键不是堆特征，而是确保每个特征在预测时刻都已经可获得，避免未来信息泄露。")
    s.card(0.85, 1.9, 3.1, 4.2, "11 维输入特征", fill=WHITE, accent=TEAL)
    s.text("时间：hour / dayofweek / is_weekend / month\n\n片区：cluster_id\n\n短期滞后：lag_1h / lag_2h / lag_3h\n\n周期滞后：lag_24h / lag_168h\n\n平滑：rolling_mean_3h", 1.15, 2.3, 2.5, 3.2, 11.5, INK)
    s.card(4.35, 1.9, 3.1, 4.2, "防泄露的实现细节", fill=PALE_BLUE, accent=BLUE)
    s.text("df.sort_values([cluster_id, timestamp])\n\ngroupby(cluster_id).shift(lag)\n\nrolling 前先 shift(1)\n\n训练：06-07 月\n测试：08 月\n\n预测值 max(pred, 0)", 4.7, 2.3, 2.5, 3.2, 11.5, INK)
    s.card(7.85, 1.9, 4.35, 4.2, "输出", fill=PALE_TEAL, accent=CYAN)
    s.text("输入：\n[cluster_id, hour, …, lag_168h]\n\n模型：RandomForestRegressor\n\n输出：", 8.2, 2.38, 3.6, 1.75, 12, INK)
    s.image(render_formula("forecast_nonnegative.png", r"\hat{y}(t+1)\geq0", 20), 8.55, 4.15, 2.9, 0.55)
    s.text("单位：辆/小时\n\n同时保存：\nforecast_results.json\nforecast_all_dates.parquet", 8.2, 4.72, 3.6, 1.0, 12, INK)
    s.text("代码落点：forecasting.py → build_forecasting_features() → train_forecasting_model()", 0.9, 6.3, 11.2, 0.3, 11.5, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "随机森林结构")
    s.header("PART 03 · 模型", "随机森林集成结构", "模型适合当前任务：特征是混合的时间/类别编码与滞后数值，不要求标准化，且可导出特征重要性。")
    s.card(0.85, 2.05, 3.15, 3.8, "输入 X", fill=WHITE, accent=TEAL)
    s.text("1 个片区时刻\n↓\n11 维特征向量\n\n[0, 8, 2, 0, 8,\n25, 20, 15, 28, 26, 20]", 1.25, 2.6, 2.3, 2.35, 16, INK, True, "center")
    s.line(4.2, 3.95, 4.95, 3.95, TEAL, 2, True)
    s.card(5.05, 2.05, 3.35, 3.8, "100 棵 CART 回归树", fill=PALE_BLUE, accent=BLUE)
    for i in range(5):
        x = 5.45 + (i % 3) * 0.86; y = 2.9 + (i // 3) * 0.82
        s.shape(x, y, 0.62, 0.46, WHITE, BLUE, radius=True); s.text(f"T{i+1}", x, y + 0.11, 0.62, 0.16, 10, BLUE, True, "center")
    s.text("Bootstrap 样本\nmax_features=sqrt(p)\n每次切分约 3 个候选特征", 5.38, 4.58, 2.7, 0.62, 10.5, MUTED, True)
    s.line(8.6, 3.95, 9.35, 3.95, BLUE, 2, True)
    s.card(9.45, 2.05, 2.75, 3.8, "输出 ŷ", fill=PALE_TEAL, accent=CYAN)
    s.image(render_formula("rf_prediction.png", r"\hat{y}=\frac{1}{M}\sum_{m=1}^{M}T_m(\mathbf{X})", 22), 9.5, 2.68, 2.5, 1.0)
    s.text("下一小时\n借车需求量\n\nMAE / RMSE / R²", 9.82, 3.8, 2.0, 1.05, 16, NAVY, True, "center")
    s.text("核心配置：n_estimators=100 · max_depth=12 · n_jobs=-1 · random_state=42", 0.9, 6.25, 11.3, 0.3, 11.5, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "随机森林的切分与防过拟合")
    s.header("PART 03 · 原理", "切分准则与防过拟合", "这里区分三个容易混淆的概念：树之间的随机性、节点切分的评价指标、树深度控制。")
    s.card(0.85, 1.95, 3.55, 3.95, "候选特征数", fill=PALE_BLUE, accent=BLUE)
    s.text("总特征数 p = 11\n\n本项目显式设置 max_features=\"sqrt\"，因此每个节点从约 √11≈3 个候选特征中寻找切分。\n\n这增加树之间的差异，通常有助于降低集成方差；并不意味着每棵树只训练 3 个特征。", 1.2, 2.48, 2.85, 2.65, 12, INK)
    s.card(4.7, 1.95, 3.55, 3.95, "切分评价指标", fill=PALE_TEAL, accent=TEAL)
    s.text("回归树默认 criterion='squared_error'。\n\n枚举候选特征与阈值，选择让切分后加权均方误差最小的方案：", 5.05, 2.48, 2.85, 1.7, 12, INK)
    s.image(render_formula("rf_mse.png", r"\mathrm{MSE}=\frac{1}{n}\sum_{i=1}^{n}(y_i-\bar{y})^2", 21), 4.95, 4.35, 3.05, 0.72)
    s.card(8.55, 1.95, 3.65, 3.95, "预剪枝，而非后剪枝", fill=PALE_YELLOW, accent=YELLOW)
    s.text("本项目通过 max_depth=12 限制树深度，这是预剪枝。\n\n没有额外执行训练后再回溯删枝的后剪枝流程。\n\nBootstrap 让树之间样本不同；深度限制让单棵树不过度记忆训练集。", 8.9, 2.48, 2.95, 2.65, 12, INK)
    s.text("补充：特征重要性使用 MDI，即各节点 impurity decrease 按样本权重累加并在树之间平均。", 0.9, 6.25, 11.3, 0.3, 11.5, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "特征重要性定义")
    s.header("PART 03 · 解释", "特征重要性定义", "模型训练完成后，使用 MDI 回顾每个特征对森林中节点纯度提升的平均贡献；它不是额外的训练目标。")
    s.card(0.85, 1.9, 7.25, 4.45, "MDI：Mean Decrease in Impurity", fill=PALE_BLUE, accent=BLUE)
    s.image(render_formula("mdi_decrease.png", r"\Delta I_m=\frac{N_m}{N}\left[H_m-\frac{N_L}{N_m}H_L-\frac{N_R}{N_m}H_R\right]", 20, NAVY), 1.2, 2.35, 6.5, 0.62)
    s.image(render_formula("mdi_importance_label.png", r"\mathrm{Importance}(j)=\mathrm{Normalize}", 19), 1.2, 3.02, 4.1, 0.58)
    s.image(render_formula("mdi_importance_sum.png", r"\left[\frac{1}{T}\sum_{t=1}^{T}\sum_{m:\,f_m=j}\Delta I_m\right]", 21), 1.2, 3.58, 5.9, 1.45)
    s.text("对特征 j：遍历所有树中由 j 完成的节点切分，累加该切分带来的加权不纯度下降；再对 T 棵树平均，最后归一化，使所有特征重要性之和为 1。", 1.2, 5.22, 6.45, 0.58, 11.2, INK)
    s.card(8.4, 1.9, 3.8, 2.05, "公式中的变量", fill=PALE_TEAL, accent=TEAL)
    s.text("j：特征编号\nT：树的数量\nm：当前切分节点\nN：该树样本总数\nNₘ：节点样本数\nNᴸ / Nᴿ：左右子节点样本数\nHₘ / Hᴸ / Hᴿ：父、左右子节点不纯度", 8.75, 2.35, 3.0, 1.35, 10.5, INK)
    s.card(8.4, 4.2, 3.8, 2.15, "本项目的 H 与解释", fill=PALE_YELLOW, accent=YELLOW)
    s.text("H：节点不纯度\n当前 criterion='squared_error'，因此 H 是节点内 MSE。\n\nΔI 越大，说明该切分让预测误差下降越多。", 8.75, 4.65, 3.0, 1.3, 11.5, INK)
    s.text("实现落点：训练结束后读取 rf.feature_importances_，作为对已训练森林的事后解释，不参与模型参数更新。", 0.9, 6.55, 11.3, 0.25, 10.8, NAVY, True, "center")
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "回归指标定义")
    s.header("PART 03 · 指标", "回归指标定义", "三个指标从不同角度衡量预测质量：平均偏差、对大误差的敏感性，以及相对均值基线的解释度。")
    s.card(0.85, 1.95, 3.65, 3.95, "MAE · 平均绝对误差", fill=PALE_TEAL, accent=TEAL)
    s.image(render_formula("mae.png", r"\mathrm{MAE}=\frac{1}{n}\sum_{i=1}^{n}\left|y_i-\hat{y}_i\right|", 22), 1.0, 2.55, 3.3, 0.95)
    s.text("对每个样本取预测误差的绝对值，再求平均。\n\n含义：平均每个“片区—小时”预测偏离真实需求多少辆；单位与原始需求相同。", 1.2, 3.75, 2.95, 1.45, 13, INK)
    s.card(4.75, 1.95, 3.65, 3.95, "RMSE · 均方根误差", fill=PALE_BLUE, accent=BLUE)
    s.image(render_formula("rmse.png", r"\mathrm{RMSE}=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}", 22), 4.55, 2.55, 3.45, 0.86)
    s.text("先平方再平均、最后开根号。\n\n大误差会被放大惩罚，因此适合观察高峰期预测失准。", 5.1, 3.75, 2.95, 1.45, 13, INK)
    s.card(8.65, 1.95, 3.55, 3.95, "R² · 决定系数", fill=PALE_YELLOW, accent=YELLOW)
    s.image(render_formula("r2.png", r"R^2=1-\frac{\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}{\sum_{i=1}^{n}(y_i-\bar{y})^2}", 21), 8.82, 2.55, 3.25, 1.35)
    s.text("分子是模型残差平方和，分母是“永远预测均值 ȳ”的误差。\n\n越接近 1 越好；R²=0 表示不优于均值基线。", 9.0, 4.05, 2.85, 1.15, 12.5, INK)
    s.card(0.85, 6.12, 11.35, 0.55, fill=WHITE, accent=CYAN)
    s.text("本项目测试集：MAE=4.817 辆/小时 · RMSE=7.042 辆/小时 · R²=0.7855。", 1.15, 6.29, 10.75, 0.18, 11.5, NAVY, True, "center")
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "预测结果")
    s.header("PART 03 · 结果", "预测指标与特征重要性", f"8 月测试集整体 R² = {rf_overall['r2']:.4f}；同时观察误差指标与特征贡献。")
    metric(s, 0.85, 1.9, 2.55, "MAE", f"{rf_overall['mae']:.3f}", "辆/小时", TEAL)
    metric(s, 3.7, 1.9, 2.55, "RMSE", f"{rf_overall['rmse']:.3f}", "辆/小时", BLUE)
    metric(s, 6.55, 1.9, 2.55, "R²", f"{rf_overall['r2']:.4f}", "测试集", PURPLE)
    s.card(9.4, 1.9, 2.75, 0.98, fill=PALE_YELLOW, accent=YELLOW)
    s.text("时间切分\n06–07 训练 / 08 测试", 9.68, 2.17, 2.2, 0.45, 11, NAVY, True, "center")
    s.card(0.85, 3.35, 5.25, 2.5, "特征重要性 Top 5", fill=WHITE, accent=TEAL)
    imps = forecast["feature_importances"][:5]; maxv = imps[0]["importance"]
    for i, item in enumerate(imps):
        y = 3.88 + i * 0.34; val = item["importance"]
        s.text(item["feature"], 1.15, y, 1.35, 0.18, 9.5, INK, True)
        s.shape(2.55, y + 0.015, 2.65 * val / maxv, 0.18, TEAL if i < 2 else "8DCFC8", TEAL)
        s.text(f"{val * 100:.2f}%", 5.25, y, 0.55, 0.18, 9, MUTED, True, "right")
    s.card(6.45, 3.35, 5.7, 2.5, "按片区看误差", fill=WHITE, accent=BLUE)
    for i, cid in enumerate(["0", "1", "2"]):
        m = forecast["metrics"]["by_cluster"][cid]; y = 3.93 + i * 0.55
        s.text(f"片区 {cid}", 6.8, y, 0.9, 0.2, 11, NAVY, True)
        s.text(f"MAE {m['mae']:.3f}", 7.95, y, 1.3, 0.2, 10, INK)
        s.text(f"RMSE {m['rmse']:.3f}", 9.28, y, 1.3, 0.2, 10, INK)
        s.text(f"R² {m['r2']:.4f}", 10.62, y, 1.1, 0.2, 10, BLUE, True)
    s.text("MAE=mean|y−ŷ|：平均绝对误差；RMSE=√mean(y−ŷ)²：更惩罚大误差；R²=1−SSE/SST：相对均值基线的解释度。", 6.8, 5.12, 4.8, 0.42, 9.3, MUTED)
    top_feature = forecast["feature_importances"][0]
    s.text(f"解释：{top_feature['feature']} 占 {top_feature['importance'] * 100:.2f}%，说明周周期性在共享单车需求中非常明显。", 6.8, 5.58, 4.8, 0.22, 10.2, MUTED)
    s.text("系统接入：forecast_results.json → 前端实际/预测曲线；forecast_all_dates.parquet → BikeRebalancingEnv 的 7 维状态。", 0.9, 6.25, 11.2, 0.3, 10.8, NAVY, True)
    s.footer(); slides.append(s); n += 1

    # Part 4
    slides.append(section_slide(n, "第四部分 强化学习：DQN 动态调度", "把“库存 + 预测需求”转成状态，让智能体学习什么时候、从哪里、向哪里搬车。", ["MDP", "DQN", "调度"], "本部分输出：24 小时调度轨迹、满足率、缺车量、调运成本与奖励。", 4)); n += 1
    s = Slide(n, "MDP 定义")
    s.header("PART 04 · MDP", "MDP 输入与输出", "环境每次推进一个小时；智能体只看到当前库存、预测需求与时间，不直接读取未来真实需求。")
    s.card(0.85, 1.95, 4.0, 3.95, "状态空间 S = Box(7)", fill=WHITE, accent=PURPLE)
    s.image(render_formula("dqn_state_inventory.png", r"s_t=[\mathrm{inv}_0,\mathrm{inv}_1,\mathrm{inv}_2,", 18), 1.12, 2.45, 3.45, 0.58)
    s.image(render_formula("dqn_state_demand.png", r"\hat{d}_0,\hat{d}_1,\hat{d}_2,\mathrm{hour}]", 18), 1.12, 3.02, 3.45, 0.58)
    s.text("库存 3 维\n预测需求 3 维\n当前小时 1 维\n\n初始：40 / 40 / 40 辆", 1.45, 3.75, 2.8, 1.25, 13, INK, True, "center")
    s.card(5.1, 1.95, 3.25, 3.95, "动作空间 A = Discrete(7)", fill=PALE_BLUE, accent=BLUE)
    s.text("0：不调度\n1：0 → 1    2：0 → 2\n3：1 → 0    4：1 → 2\n5：2 → 0    6：2 → 1\n\n每次期望搬运 5 辆", 5.55, 2.65, 2.35, 2.35, 14, NAVY, True, "center")
    s.card(8.6, 1.95, 3.55, 3.95, "奖励 R(s,a)", fill=PALE_YELLOW, accent=YELLOW)
    s.image(render_formula("dqn_reward_1.png", r"r_t=1.0\,\mathrm{fulfilled}", 19), 8.9, 2.52, 2.95, 0.48)
    s.image(render_formula("dqn_reward_2.png", r"-2.0\,\mathrm{lost}-0.5\,\mathrm{dispatched}", 18), 8.9, 3.02, 2.95, 0.48)
    s.text("目标：最大化折扣累计回报\nγ = 0.99", 9.05, 4.3, 2.6, 0.5, 13, INK, True, "center")
    s.text("代码落点：bike_env.py → observation_space / action_space / step()", 0.9, 6.25, 11.0, 0.3, 11.5, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "DQN 算法流程")
    s.header("PART 04 · 原理", "DQN Bellman 更新", "每一步并不是直接得到最优标签，而是用即时奖励和下一状态的最大 Q 值构造目标。")
    flow = [("观察", "得到 sₜ", PURPLE), ("选择", "ε-greedy 选 aₜ", BLUE), ("交互", "env.step → rₜ, sₜ₊₁", TEAL), ("回放", "存入 (s,a,r,s′,done)", CYAN), ("更新", "最小化 TD 误差", YELLOW)]
    for i, (t, body, c) in enumerate(flow):
        x = 0.55 + i * 2.55; add_stage(s, x, 2.0, 2.05, 1.65, i + 1, t, body, c)
        if i < 4: s.line(x + 2.07, 2.83, x + 2.42, 2.83, c, 1.4, True)
    s.card(0.85, 4.35, 5.45, 1.35, "Bellman 目标", fill=PALE_BLUE, accent=BLUE)
    s.image(render_formula("bellman_target.png", r"y_t=r_t+\gamma(1-\mathrm{done})\max_{a'}Q_{\mathrm{target}}(s_{t+1},a')", 19), 1.0, 4.93, 5.15, 0.66)
    s.text("在线网络拟合 Q_online(sₜ,aₜ)，目标网络只提供相对稳定的 yₜ。", 1.15, 5.53, 4.8, 0.12, 9.2, NAVY, True)
    s.card(6.65, 4.35, 5.45, 1.35, "为什么要经验回放？", fill=PALE_TEAL, accent=TEAL)
    s.text("连续小时样本高度相关；随机抽 mini-batch 可以打破时间相关性，让梯度更新更接近独立同分布。", 6.95, 4.77, 4.8, 0.55, 12, INK)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "环境 step 与守恒")
    s.header("PART 04 · 环境", "环境状态转移", "环境不是抽象黑盒：真实行程目的地和时长决定未来归还，库存始终满足守恒。")
    steps = [("1", "执行调度", "ACTION_MAP\n来源库存不足则少搬", CYAN), ("2", "处理归还", "pending_returns\n按目的地入库", BLUE), ("3", "模拟需求", "库存足则满足\n不足则产生 lost", TEAL), ("4", "计算奖励", "fulfilled − lost − cost", PURPLE)]
    for i, (num, t, body, c) in enumerate(steps):
        x = 0.83 + i * 3.0; add_stage(s, x, 2.0, 2.45, 1.65, num, t, body, c)
        if i < 3: s.line(x + 2.47, 2.83, x + 2.87, 2.83, c, 1.5, True)
    s.card(0.85, 4.35, 5.25, 1.45, "车辆守恒检查", fill=PALE_TEAL, accent=TEAL)
    s.text("各片区库存 + 所有在途车辆 = 120\n成功借出的车辆才会进入 pending_returns，杜绝“凭空生成 / 凭空消失”。", 1.15, 4.77, 4.6, 0.65, 12, NAVY, True)
    s.card(6.45, 4.35, 5.65, 1.45, "还车数量由环境反事实模拟", fill=PALE_RED, accent=RED)
    s.text("不直接读取 hourly_cluster_demand.returns：那是历史真实统计，不能代表当前调度策略下的未来还车。环境只对本次成功借出的行程，按目的地与骑行时长计算 return_hour，再写入 pending_returns；未满足订单不会产生还车。", 6.75, 4.68, 4.95, 0.88, 10.1, INK)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "DQN 网络与训练")
    s.header("PART 04 · DQN", "DQN 网络结构", "Stable-Baselines3 负责训练循环；项目代码重点在环境设计、状态构造、奖励定义与评测。")
    s.card(0.75, 2.0, 2.2, 3.6, "状态输入", fill=WHITE, accent=PURPLE)
    s.text("7 维\nfloat32\n\n库存\n预测需求\n小时", 1.2, 2.78, 1.3, 1.65, 17, PURPLE, True, "center")
    s.line(3.1, 3.8, 3.85, 3.8, PURPLE, 2, True)
    s.card(3.95, 2.0, 3.35, 3.6, "MlpPolicy [64, 64]", fill=PALE_BLUE, accent=BLUE)
    for i, txt in enumerate(["Linear 7→64", "ReLU", "Linear 64→64", "ReLU"]):
        y = 2.55 + i * 0.52; s.shape(4.55, y, 2.2, 0.32, WHITE, BLUE, radius=True); s.text(txt, 4.62, y + 0.07, 2.05, 0.16, 10.5, BLUE, True, "center")
    s.line(7.5, 3.8, 8.2, 3.8, BLUE, 2, True)
    s.card(8.3, 2.0, 3.85, 3.6, "Q(s,a) 输出", fill=PALE_TEAL, accent=TEAL)
    s.image(render_formula("dqn_q_values.png", r"[Q_0,Q_1,\ldots,Q_6]", 23), 8.65, 2.45, 3.15, 0.7)
    s.text("动作 = argmax Q\n\n训练目标：", 8.75, 3.3, 2.9, 0.72, 15, NAVY, True, "center")
    s.image(render_formula("dqn_target_short.png", r"y=r+\gamma\max_{a'}Q^{-}(s',a')", 19), 8.65, 4.12, 3.15, 0.7)
    s.text("训练配置：Replay Buffer 50,000 · learning_starts=500 · batch=64 · train_freq=1 · gradient_steps=1 · target_update_interval=250 · γ=0.99 · ε: 1.0 → 0.05 · total_timesteps=25,000", 0.8, 6.25, 11.8, 0.3, 10.2, NAVY, True)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "DQN Loss 曲线")
    s.header("PART 04 · 训练诊断", "DQN Loss 与经验回放", "前 500 步只与环境交互并填充经验池；之后每前进一步，执行 1 次、batch=64 的梯度更新。")
    points = dqn_loss.get("points", [])
    s.card(0.85, 1.9, 7.2, 4.3, "DQN 训练 loss（采样显示）", fill=WHITE, accent=PURPLE)
    loss_image_path = ROOT / "images" / "dqn_loss_curve.png"
    if loss_image_path.exists():
        s.image(loss_image_path, 1.1, 2.22, 6.7, 3.68)
    elif points:
        s.text("Loss 图片尚未生成，请先运行 scripts/run_pipeline.sh。", 1.55, 3.75, 5.8, 0.35, 13, RED, True, "center")
    else:
        s.text("尚未生成 dqn_loss_curve.json，请先运行完整训练流程。", 1.6, 3.75, 5.6, 0.35, 13, RED, True, "center")
    s.card(8.35, 1.9, 3.85, 4.3, "TD 目标与 Huber Loss", fill=PALE_BLUE, accent=BLUE)
    s.image(render_formula("bellman_loss_line1.png", r"y_t=r_t+\gamma(1-\mathrm{done})", 18), 8.55, 2.4, 3.25, 0.5)
    s.image(render_formula("bellman_loss_line2.png", r"\max_{a'}Q_{\mathrm{target}}(s_{t+1},a')", 18), 8.55, 2.84, 3.25, 0.5)
    s.image(render_formula("td_error.png", r"\delta_t=y_t-Q_{\mathrm{online}}(s_t,a_t)", 21), 8.55, 3.42, 3.25, 0.62)
    s.image(render_formula("huber_loss_small.png", r"L(\delta)=\frac{1}{2}\delta^2,\quad|\delta|\leq1", 18), 8.55, 4.14, 3.25, 0.5)
    s.image(render_formula("huber_loss_large.png", r"L(\delta)=|\delta|-\frac{1}{2},\quad|\delta|>1", 18), 8.55, 4.64, 3.25, 0.5)
    s.text("• 0–500 步只填充经验池；之后每个环境步用 batch=64 更新一次。\n• Huber 在小误差区间平滑、在大误差区间降低异常值影响。曲线抖动是在线 RL 的常见现象。", 8.65, 5.25, 3.12, 0.62, 9.2, INK)
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "DQN 评测结果")
    m = dqn["dqn"]; b = dqn["baseline"]
    s.header("PART 04 · 结果", "DQN 测试表现", f"测试期 {dqn['num_days']} 天；同时观察满足率、缺车量、调运成本与累计奖励。")
    metric(s, 0.85, 1.9, 2.55, "DQN 满足率", f"{m['avg_fulfillment_rate']:.2f}%", "", TEAL)
    metric(s, 3.7, 1.9, 2.55, "基线满足率", f"{b['avg_fulfillment_rate']:.2f}%", "", BLUE)
    metric(s, 6.55, 1.9, 2.55, "减少缺车", f"{dqn['improvement']['reduced_lost_orders']}", "单", RED)
    metric(s, 9.4, 1.9, 2.55, "调运成本", f"{m['total_dispatch_cost']:.1f}", "", YELLOW)
    s.card(0.85, 3.42, 6.1, 2.45, "DQN vs No-Dispatch", fill=WHITE, accent=TEAL)
    metrics = [("满足骑行订单", b["total_fulfilled"], m["total_fulfilled"], BLUE), ("未满足订单", b["total_lost"], m["total_lost"], RED), ("平均满足率", b["avg_fulfillment_rate"], m["avg_fulfillment_rate"], TEAL)]
    for i, (lab, bv, mv, c) in enumerate(metrics):
        y = 3.94 + i * 0.56; s.text(lab, 1.2, y, 1.35, 0.2, 10.5, INK, True)
        maxv = max(bv, mv) or 1
        s.shape(2.75, y + 0.02, 2.05 * bv / maxv, 0.16, "B8C8D6", "B8C8D6"); s.text(f"基线 {bv}", 4.9, y - 0.02, 0.75, 0.2, 8.5, MUTED)
        s.shape(5.7, y + 0.02, 2.05 * mv / maxv, 0.16, c, c); s.text(f"DQN {mv}", 7.85, y - 0.02, 0.8, 0.2, 8.5, c, True)
    reward_relation = "高于" if m["total_reward"] >= b["total_reward"] else "低于"
    s.card(7.35, 3.42, 4.8, 2.45, "服务率、成本与净奖励的权衡", fill=PALE_YELLOW, accent=YELLOW)
    s.text(f"DQN：满足率 {m['avg_fulfillment_rate']:.2f}%\n基线：满足率 {b['avg_fulfillment_rate']:.2f}%\n\nDQN 调运成本：{m['total_dispatch_cost']:.1f}\n累计净奖励：{m['total_reward']:.1f}，{reward_relation}基线 {b['total_reward']:.1f}\n\n服务收益是否覆盖调运成本取决于奖励权重。", 7.7, 3.78, 4.1, 1.82, 10.7, INK)
    s.footer(); slides.append(s); n += 1

    # Part 5
    slides.append(section_slide(n, "第五部分 前后端系统与部署", "模型产物如何通过 REST API 进入 Vue 页面，形成可演示、可回放、可交互的完整系统？", ["FastAPI", "Vue 3", "ECharts"], "本部分输出：接口清单、页面交互逻辑、启动方式与演示路径。", 5)); n += 1
    s = Slide(n, "FastAPI 后端")
    s.header("PART 05 · Backend", "后端服务职责", "app.py 保持轻量：不在请求过程中训练模型，避免演示时等待并保证结果稳定。")
    endpoints = [("GET /api/overview", "概览指标\npipeline + summary", CYAN), ("GET /api/clusters", "站点/中心/指标\n散点图数据", BLUE), ("GET /api/forecast", "date + cluster_id\n预测曲线与重要性", TEAL), ("GET /api/dispatch", "24 小时轨迹\n评测指标", PURPLE), ("POST /api/forecast/predict", "Pydantic 11 维输入\n实时 RF 推理", YELLOW)]
    for i, (ep, body, c) in enumerate(endpoints):
        x = 0.82 + (i % 3) * 4.0; y = 1.95 + (i // 3) * 1.75
        s.card(x, y, 3.55, 1.33, fill=WHITE, accent=c)
        s.text(ep, x + 0.22, y + 0.19, 3.1, 0.24, 10.5, c, True)
        s.text(body, x + 0.22, y + 0.64, 3.0, 0.4, 11, INK)
    s.card(0.82, 5.55, 11.45, 0.78, fill=PALE_BLUE, accent=BLUE)
    s.text("请求路径：浏览器 → /api/* → app.py → JSON / rf_model.joblib → 前端图表或预测结果\n部署路径：setup_env → run_pipeline → start_backend；开发模式前端 5173，答辩模式 FastAPI 静态托管 dist", 1.08, 5.72, 10.9, 0.45, 10.2, NAVY, True, "center")
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "Vue 3 + ECharts 前端")
    s.header("PART 05 · Frontend", "前端交互结构", "核心不是页面装饰，而是让模型输入输出在 UI 上可观察、可切换、可回放。")
    # browser mockup
    s.card(0.82, 1.9, 7.05, 4.4, "App.vue 页面结构", fill=WHITE, accent=CYAN)
    s.shape(1.15, 2.4, 6.4, 0.45, NAVY, NAVY, radius=True)
    s.text("🚲  BikeFlow", 1.35, 2.52, 2.0, 0.16, 10, WHITE, True)
    tabs = [("K-means", CYAN), ("Random Forest", TEAL), ("DQN 调度", PURPLE)]
    for i, (t, c) in enumerate(tabs):
        s.shape(1.15 + i * 2.1, 3.02, 1.9, 0.38, PALE_BLUE if i == 0 else "F3F6F9", c, radius=True); s.text(t, 1.2 + i * 2.1, 3.13, 1.8, 0.14, 9.5, c if i == 0 else MUTED, True, "center")
    s.shape(1.15, 3.62, 3.05, 1.9, "F8FBFD", LINE, radius=True); s.text("scatter\n站点 / 聚类中心", 1.5, 4.23, 2.35, 0.4, 14, BLUE, True, "center")
    s.shape(4.42, 3.62, 3.13, 1.9, "F8FBFD", LINE, radius=True); s.text("line / bar\n实际-预测 / 重要性", 4.77, 4.23, 2.45, 0.4, 14, TEAL, True, "center")
    s.card(8.25, 1.9, 3.95, 4.4, "系统实现要点", fill=PALE_TEAL, accent=TEAL)
    s.text("api.js：统一封装 GET / POST 请求\n\nApp.vue：\n• 维护当前标签页、日期、片区和回放小时\n• 接口返回 JSON 后驱动响应式页面\n• ECharts 绘制 scatter / line / bar\n• DQN 轨迹由 JSON + 定时器 + 滑块回放\n\n工程取舍：离线训练、在线加载，保证演示响应快且结果可复现。", 8.65, 2.38, 3.1, 3.3, 11.5, INK)
    s.footer(); slides.append(s); n += 1
    # Part 6
    slides.append(section_slide(n, "第六部分 总结、局限与展望", "项目是否真正完成了“监督学习 + 无监督学习 + RL + 前后端”的完整闭环？", ["结论", "局限", "展望"], "最后回到课程要求：模型不是孤立展示，而是共同服务一个可运行的业务系统。", 6)); n += 1
    s = Slide(n, "项目结论")
    s.header("PART 06 · 结论", "三种范式的分工", "它们通过中间产物和 Gymnasium 环境连接起来，最终以 Web 页面呈现结果。")
    cols = [("无监督 K-means", f"30 站点 → 3 片区\n轮廓系数 {clusters['metrics']['silhouette_score']:.4f}", BLUE), ("监督 RF", f"11 维时序特征\nMAE {rf_overall['mae']:.3f} / R² {rf_overall['r2']:.4f}", TEAL), ("强化学习 DQN", f"7 维状态 / 7 动作\n满足率 +{dqn['improvement']['fulfillment_rate_gain']:.2f} 个百分点", PURPLE), ("完整系统", "FastAPI + Vue3\n接口、图表、回放、在线推理", YELLOW)]
    for i, (t, body, c) in enumerate(cols):
        x = 0.78 + i * 3.0
        s.card(x, 2.15, 2.55, 2.25, fill=WHITE, accent=c)
        s.circle(x + 1.28, 2.64, 0.22, c, c)
        s.text(str(i + 1), x + 1.11, 2.51, 0.34, 0.24, 12, WHITE, True, "center")
        s.text(t, x + 0.2, 3.12, 2.15, 0.28, 13, NAVY, True, "center")
        s.text(body, x + 0.24, 3.62, 2.05, 0.5, 11, MUTED, True, "center")
    s.card(0.9, 4.75, 5.45, 1.25, "边界", fill=PALE_RED, accent=RED)
    s.text("K=3 为业务设定；DQN 在封闭片区仿真环境中训练；季节泛化仍需验证。", 1.2, 5.17, 4.7, 0.48, 11.5, INK)
    s.card(6.65, 4.75, 5.55, 1.25, "下一步", fill=PALE_TEAL, accent=TEAL)
    s.text("引入天气、路网与容量约束，开展多种子、多季节和奖励敏感性分析。", 6.95, 5.17, 4.95, 0.48, 11.5, INK)
    s.text("一句话总结：BikeFlow 不是三个算法的拼盘，而是一个由真实数据驱动、能预测并能执行调度决策的闭环原型。", 1.0, 6.25, 11.0, 0.25, 12.5, NAVY, True, "center")
    s.footer(); slides.append(s); n += 1
    s = Slide(n, "组内贡献")
    s.header("PROJECT · TEAM", "组内贡献", "围绕“方案设计—算法实现—系统集成”协同完成端到端项目。")
    s.card(0.85, 1.95, 5.45, 4.45, "SA26225218  刘俊卓", fill=PALE_BLUE, accent=BLUE)
    s.text("系统方案与架构设计\n\n• 负责业务场景抽象、系统总体方案设计及三类学习范式的协同流程设计\n• 负责 DQN 动态调度模块：环境建模、状态/动作/奖励设计、训练与评估流程实现\n• 负责前后端系统实现与集成：FastAPI 接口、Vue 3 + ECharts 页面、模型产物加载及交互回放", 1.2, 2.48, 4.7, 3.25, 12, INK)
    s.card(6.65, 1.95, 5.45, 4.45, "SA26225219  刘凯旋", fill=PALE_TEAL, accent=TEAL)
    s.text("数据与监督学习模块\n\n• 负责原始骑行数据清洗、封闭运营网络构建、异常行程处理与小时级时序聚合\n• 负责 K-means 空间聚类、片区标签生成及聚类质量指标分析\n• 负责随机森林需求预测：时序特征工程、模型训练、指标评估、特征重要性分析与预测产物导出", 7.0, 2.48, 4.7, 3.25, 12, INK)
    s.text("分工边界清晰，模块之间通过结构化数据、模型文件和 API 接口衔接，最终共同完成可运行系统。", 0.9, 6.65, 11.2, 0.25, 11.5, NAVY, True, "center")
    s.footer(); slides.append(s)
    n += 1
    s = Slide(n, "Q&A")
    s.bg(NAVY)
    s.shape(0.0, 0.0, 0.27, P_H, CYAN, CYAN)
    s.text("THANK YOU", 0.9, 1.05, 4.0, 0.35, 14, CYAN, True)
    s.text("谢谢老师\n欢迎提问", 0.9, 1.85, 6.5, 1.2, 34, WHITE, True)
    s.text("BikeFlow · 共享单车供需预测与动态调度系统", 0.92, 3.55, 7.8, 0.3, 15, "D6E8F0")
    s.text("可继续展开：\n1. 时序特征如何防止泄露\n2. DQN 环境如何保证 120 辆车守恒\n3. 为什么满足率提高但净奖励下降\n4. 前端如何实现 24 小时轨迹回放", 0.95, 4.45, 7.2, 1.35, 14, "AFC8D5")
    s.circle(10.65, 2.15, 1.35, "123752", "123752"); s.circle(10.65, 2.15, 0.82, "173F60", "173F60"); s.circle(10.65, 2.15, 0.25, CYAN, CYAN)
    slides.append(s)
    return slides


def theme_xml():
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="{A}" name="BikeFlow"><a:themeElements><a:clrScheme name="BikeFlow"><a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="0B1F33"/></a:dk2><a:lt2><a:srgbClr val="F6F9FC"/></a:lt2><a:accent1><a:srgbClr val="16A6B6"/></a:accent1><a:accent2><a:srgbClr val="3878D8"/></a:accent2><a:accent3><a:srgbClr val="18B7A0"/></a:accent3><a:accent4><a:srgbClr val="8067C7"/></a:accent4><a:accent5><a:srgbClr val="F4B942"/></a:accent5><a:accent6><a:srgbClr val="E56B6F"/></a:accent6><a:hlink><a:srgbClr val="3878D8"/></a:hlink><a:folHlink><a:srgbClr val="8067C7"/></a:folHlink></a:clrScheme><a:fontScheme name="BikeFlow"><a:majorFont><a:latin typeface="Aptos Display"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Microsoft YaHei"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Microsoft YaHei"/></a:minorFont></a:fontScheme><a:fmtScheme name="BikeFlow"><a:fillStyleLst><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525"><a:solidFill><a:srgbClr val="D9E2EC"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme></a:themeElements></a:theme>'''


def package(slides: list[Slide]):
    # Presentation parts
    pres = ET.Element(q(P, "presentation"), {"saveSubsetFonts": "1"})
    sldMasterIdLst = E(pres, P, "sldMasterIdLst")
    E(sldMasterIdLst, P, "sldMasterId", {"id": "2147483648", q(R, "id"): "rId1"})
    sldIdLst = E(pres, P, "sldIdLst")
    for i in range(len(slides)):
        E(sldIdLst, P, "sldId", {"id": str(256 + i), q(R, "id"): f"rId{i + 2}"})
    E(pres, P, "sldSz", {"cx": str(emu(P_W)), "cy": str(emu(P_H)), "type": "screen16x9"})
    E(pres, P, "notesSz", {"cx": str(emu(10)), "cy": str(emu(7.5))})
    default_text = E(pres, P, "defaultTextStyle")
    def_ppr = E(default_text, A, "defPPr")
    E(def_ppr, A, "defRPr")

    master = ET.Element(q(P, "sldMaster"), {"preserve": "1"})
    cSld = E(master, P, "cSld"); sp_tree(cSld)
    E(master, P, "clrMap", {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2", "accent1": "accent1", "accent2": "accent2", "accent3": "accent3", "accent4": "accent4", "accent5": "accent5", "accent6": "accent6", "hlink": "hlink", "folHlink": "folHlink"})
    E(master, P, "sldLayoutIdLst")
    tx_styles = E(master, P, "txStyles")
    E(tx_styles, P, "titleStyle")
    E(tx_styles, P, "bodyStyle")
    E(tx_styles, P, "otherStyle")
    layout = ET.Element(q(P, "sldLayout"), {"type": "blank", "preserve": "1"})
    lc = E(layout, P, "cSld"); sp_tree(lc)
    E(layout, P, "clrMapOvr"); E(layout.find(q(P, "clrMapOvr")), P, "masterClrMapping")

    root_rels = ET.Element(q(PKG, "Relationships"))
    E(root_rels, PKG, "Relationship", {"Id": "rId1", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument", "Target": "ppt/presentation.xml"})
    pres_rels = ET.Element(q(PKG, "Relationships"))
    E(pres_rels, PKG, "Relationship", {"Id": "rId1", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster", "Target": "slideMasters/slideMaster1.xml"})
    for i in range(len(slides)):
        E(pres_rels, PKG, "Relationship", {"Id": f"rId{i + 2}", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide", "Target": f"slides/slide{i + 1}.xml"})
    master_rels = ET.Element(q(PKG, "Relationships"))
    E(master_rels, PKG, "Relationship", {"Id": "rId1", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout", "Target": "../slideLayouts/slideLayout1.xml"})
    E(master_rels, PKG, "Relationship", {"Id": "rId2", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme", "Target": "../theme/theme1.xml"})
    layout_rels = ET.Element(q(PKG, "Relationships"))
    E(layout_rels, PKG, "Relationship", {"Id": "rId1", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster", "Target": "../slideMasters/slideMaster1.xml"})
    content = ET.Element(q(CT, "Types"))
    E(content, CT, "Default", {"Extension": "rels", "ContentType": "application/vnd.openxmlformats-package.relationships+xml"})
    E(content, CT, "Default", {"Extension": "xml", "ContentType": "application/xml"})
    E(content, CT, "Override", {"PartName": "/ppt/presentation.xml", "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"})
    E(content, CT, "Override", {"PartName": "/ppt/slideMasters/slideMaster1.xml", "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"})
    E(content, CT, "Override", {"PartName": "/ppt/slideLayouts/slideLayout1.xml", "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"})
    E(content, CT, "Override", {"PartName": "/ppt/theme/theme1.xml", "ContentType": "application/vnd.openxmlformats-officedocument.theme+xml"})
    for i in range(len(slides)):
        E(content, CT, "Override", {"PartName": f"/ppt/slides/slide{i + 1}.xml", "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"})
    core = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>BikeFlow 共享单车供需预测及动态调度系统</dc:title><dc:subject>机器学习基础与实践结课汇报</dc:subject><dc:creator>BikeFlow Project</dc:creator></cp:coreProperties>'''
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ET.tostring(content, encoding="utf-8", xml_declaration=True))
        z.writestr("_rels/.rels", ET.tostring(root_rels, encoding="utf-8", xml_declaration=True))
        z.writestr("docProps/core.xml", core)
        z.writestr("ppt/presentation.xml", ET.tostring(pres, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/_rels/presentation.xml.rels", ET.tostring(pres_rels, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/slideMasters/slideMaster1.xml", ET.tostring(master, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", ET.tostring(master_rels, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/slideLayouts/slideLayout1.xml", ET.tostring(layout, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", ET.tostring(layout_rels, encoding="utf-8", xml_declaration=True))
        z.writestr("ppt/theme/theme1.xml", theme_xml())
        for i, slide in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", ET.tostring(slide.root, encoding="utf-8", xml_declaration=True))
            rels = ET.Element(q(PKG, "Relationships"))
            E(rels, PKG, "Relationship", {"Id": "rId1", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout", "Target": "../slideLayouts/slideLayout1.xml"})
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", ET.tostring(rels, encoding="utf-8", xml_declaration=True))


def make_notes():
    notes = [
        ("01", "封面", "一句话介绍：BikeFlow 把共享单车的空间分区、需求预测和动态调度串成一个可运行的 Web 系统。"),
        ("02", "目录", "强调每个 part 都按问题、原理、库机制、系统落地和结果讲，系统实现与算法原理并重。"),
        ("03", "第一部分 业务场景介绍", "提出潮汐失衡：早高峰需求转移导致局部缺车，项目目标是预测后提前调度。"),
        ("04", "业务问题与系统约束", "用早高峰—片区失衡—用户流失—调度的链路说明为什么三种学习方法需要协作，并交代 30 个站点、3 个片区、120 辆车、24 小时 episode 的系统规模。"),
        ("05", "端到端架构", "按文件接力讲 prepare_data、clustering、forecasting、bike_env/train_dqn、app/App.vue。"),
        ("06", "第二部分 数据与无监督学习", "本部分要得到可复用的 3 个运营片区。"),
        ("07", "数据预处理与空间投影", "说明 Top30、封闭网络、时长过滤、连续 2208 小时、121974 条有效记录，以及经纬度到局部千米坐标的转换。"),
        ("08", "K-means 算法流程", "讲清初始化、分配、更新、收敛四步，并说明目标函数为什么可能落入局部最优。"),
        ("09", "K-means 库实现细节", "重点讲 K-means++、n_init=10 的含义，以及内部按最低簇内平方和选最优重启，而不是按轮廓系数/戴维斯–鲍丁指数。"),
        ("10", "聚类结果与质量评价", "展示三个片区的站点数、历史吞吐量和轮廓系数/戴维斯–鲍丁指数/簇内平方和结果，并说明 cluster_id 将成为后续聚合键。"),
        ("11", "三个聚类指标如何定义", "解释轮廓系数、戴维斯–鲍丁指数、簇内平方和各自衡量什么、方向如何判断，以及为什么簇内平方和不能单独选 K。"),
        ("12", "第三部分 监督学习：随机森林需求预测", "目标是预测每片区下一小时借车量，并把预测给 DQN 使用。"),
        ("13", "时序特征工程", "重点讲 groupby+shift、rolling 前 shift(1)、严格按时间切分，防止未来信息泄露。"),
        ("14", "随机森林结构", "说明 Bagging、100 棵回归树、输入 11 维和树的平均输出。"),
        ("15", "随机森林的切分与防过拟合", "说明候选特征、平方误差切分准则和 max_depth=12 预剪枝。"),
        ("16", "特征重要性定义", "讲清训练完成后如何用 MDI 评估特征贡献：切分带来的不纯度下降、样本权重、跨树平均与归一化。"),
        ("17", "回归指标定义", "逐一讲 MAE、RMSE、R² 的公式、物理含义和评价方向，避免只报结果不解释指标。"),
        ("18", "预测指标与特征重要性", "报告 MAE/RMSE/R² 实测结果与特征贡献；lag_168h 仍然是最重要的周期特征，并说明预测产物进入前端和 DQN 状态。"),
        ("19", "第四部分 强化学习：DQN 动态调度", "本部分从模型变成决策：什么时候从哪个片区向哪个片区搬车。"),
        ("20", "MDP 输入与输出", "逐项说明 state、action、reward，确保老师能看出环境输入输出是明确的。"),
        ("21", "DQN Bellman 更新", "讲 Bellman 目标、ε-greedy、环境交互、经验回放和 TD 更新的完整循环。"),
        ("22", "环境状态转移", "按 step 顺序讲调度、归还、借车、奖励；重点说明库存加在途车辆始终为 120。还车数量不是直接读取 hourly_cluster_demand.returns，而是对本次成功借出的行程按目的地与骑行时长计算 return_hour 后写入 pending_returns；未满足订单不会产生还车。"),
        ("23", "DQN 网络结构与训练配置", "说明 MLP [64,64]、7 个 Q 值，以及 learning_starts=500、batch=64、每步一次更新、目标网络和 ε-greedy 等关键配置。"),
        ("24", "DQN Loss 与经验回放", "强调前 500 步只填充经验池；500 步后每个环境步执行一次 batch=64 更新，并解释 Bellman 目标、TD 误差与 Huber loss。"),
        ("25", "DQN 测试表现", "本次重训后 DQN 满足率 90.83%，比基线高 2.47 个百分点，减少 986 笔缺车，净奖励也高于基线。"),
        ("26", "第五部分 前后端系统与部署", "本部分说明如何把离线产物通过 API 变成可演示的系统。"),
        ("27", "后端服务职责与部署", "从服务职责、接口输入输出、离线产物加载和 setup/pipeline/start_backend 启动路径说明后端如何承接模型。"),
        ("28", "前端交互结构", "说明三个标签页、接口请求、图表呈现和 DQN 轨迹播放器如何组成可交互界面。"),
        ("29", "第六部分 总结、局限与展望", "回到课程要求，判断是否完成三种学习 + 前后端的完整闭环。"),
        ("30", "项目结论与展望", "用四个模块总结空间组织、需求预测、动作决策、工程系统，同时主动说明 K=3、封闭仿真和季节泛化等边界。"),
        ("31", "组内贡献", "说明两位成员的模块分工：刘俊卓负责方案与架构、DQN、前后端系统；刘凯旋负责数据预处理、K-means 与随机森林。"),
        ("32", "Q&A", "准备回答：K-means++ 与 n_init、随机森林切分准则与 MDI 特征重要性、回归指标公式、DQN loss 与经验回放、车辆守恒和前端轨迹回放。"),
    ]
    text = "# BikeFlow 结课汇报讲稿\n\n> PPT：`第11组-基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统.pptx`。每页建议控制在 30–60 秒，算法页优先讲输入/输出和代码落点。\n\n"
    for num, title, body in notes:
        text += f"## {num}｜{title}\n\n{body}\n\n"
    NOTES.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    # Use the standards-compliant generator for future reruns. The old
    # hand-written OOXML path is kept above only as historical content source.
    from make_bikeflow_ppt_standard import generate
    generate()
