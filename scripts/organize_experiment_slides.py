"""Move the experiment pages into their corresponding parts of the deck.

This edits the already customized PPTX package directly. It removes the
appendix divider, keeps the five experiment pages, places each page beside the
algorithm it explains, and updates visible page numbers. It does not run the
PPT generator.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
PPT = ROOT / "docs" / "第11组-基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统.pptx"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"


def update_footer(xml: bytes, page_number: int) -> bytes:
    root = ET.fromstring(xml)
    for shape in root.findall(".//" + P + "sp"):
        xfrm = shape.find(P + "spPr/" + A + "xfrm")
        off = xfrm.find(A + "off") if xfrm is not None else None
        if off is None or int(off.attrib.get("y", "0")) / 914400 < 6.8:
            continue
        for t in shape.iter(A + "t"):
            if t.text and t.text.strip().isdigit():
                t.text = str(page_number)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    with zipfile.ZipFile(PPT, "r") as zin:
        files = {name: zin.read(name) for name in zin.namelist()}

    pres = ET.fromstring(files["ppt/presentation.xml"])
    pres_rels = ET.fromstring(files["ppt/_rels/presentation.xml.rels"])
    content = ET.fromstring(files["[Content_Types].xml"])

    rel_by_id = {rel.attrib["Id"]: rel for rel in pres_rels}
    target_by_rid = {rid: rel.attrib["Target"] for rid, rel in rel_by_id.items()}
    sld_id_lst = pres.find(P + "sldIdLst")
    if sld_id_lst is None:
        raise ValueError("presentation has no slide list")
    node_by_target = {
        target_by_rid[item.attrib[R + "id"]]: item
        for item in sld_id_lst
    }

    # Existing files are kept intact; only the five new experiment pages move.
    order = (
        [f"slides/slide{i}.xml" for i in range(1, 12)]
        + ["slides/slide34.xml"]
        + [f"slides/slide{i}.xml" for i in range(12, 19)]
        + ["slides/slide35.xml", "slides/slide36.xml"]
        + [f"slides/slide{i}.xml" for i in range(19, 26)]
        + ["slides/slide37.xml", "slides/slide38.xml"]
        + [f"slides/slide{i}.xml" for i in range(26, 32)]
        + ["slides/slide32.xml"]
    )
    if len(order) != 37 or any(target not in node_by_target for target in order):
        raise ValueError("unexpected slide structure; refusing to reorder")
    sld_id_lst[:] = [node_by_target[target] for target in order]

    # Remove the former appendix divider slide and its presentation relationship.
    removed_rid = next(rid for rid, target in target_by_rid.items() if target == "slides/slide33.xml")
    pres_rels.remove(rel_by_id[removed_rid])
    files.pop("ppt/slides/slide33.xml", None)
    files.pop("ppt/slides/_rels/slide33.xml.rels", None)
    for override in list(content):
        if override.attrib.get("PartName") == "/ppt/slides/slide33.xml":
            content.remove(override)

    # These are the visible page numbers after moving five pages into the deck.
    new_position = {target: index for index, target in enumerate(order, start=1)}
    for target, position in new_position.items():
        if target == "slides/slide32.xml":  # final Q&A slide has no page number
            continue
        files[f"ppt/{target}"] = update_footer(files[f"ppt/{target}"], position)

    # Make the new pages read as part of their algorithm sections rather than
    # as an appendix. The page layout and images remain unchanged.
    kicker_updates = {
        "ppt/slides/slide34.xml": "PART 02 · 思考实验",
        "ppt/slides/slide35.xml": "PART 03 · 参数选择",
        "ppt/slides/slide36.xml": "PART 03 · 参数选择",
        "ppt/slides/slide37.xml": "PART 04 · 轨迹分析",
        "ppt/slides/slide38.xml": "PART 04 · 动作空间",
    }
    for filename, new_text in kicker_updates.items():
        root = ET.fromstring(files[filename])
        for t in root.iter(A + "t"):
            if t.text and ("附录" in t.text or "APPENDIX" in t.text):
                t.text = new_text
                break
        files[filename] = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    files["ppt/presentation.xml"] = ET.tostring(pres, encoding="utf-8", xml_declaration=True)
    files["ppt/_rels/presentation.xml.rels"] = ET.tostring(pres_rels, encoding="utf-8", xml_declaration=True)
    files["[Content_Types].xml"] = ET.tostring(content, encoding="utf-8", xml_declaration=True)

    tmp = PPT.with_suffix(".organized.tmp.pptx")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)
    tmp.replace(PPT)
    print(f"organized experiment pages in {PPT}")


if __name__ == "__main__":
    main()
