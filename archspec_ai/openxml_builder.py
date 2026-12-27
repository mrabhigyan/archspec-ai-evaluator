"""Zero-dependency ECMA-376 OpenXML (.docx, .xlsx, .pptx) builders for Enterprise Deliverables.

Generates valid Microsoft Office 365 & Google Workspace compatible:
1. Word Technical Specifications (.docx) with styled headings and engineering SLO tables.
2. Excel Financial TCO & Throughput Capacity Workbooks (.xlsx) with live SpreadsheetML <f> formulas.
3. PowerPoint Executive Slide Decks (.pptx, 16:9 widescreen) with DrawingML banners, KPI cards,
   data-visualization bar exhibits, and conclusion-driven executive Action Titles.

Also generates realistic 'flawed AI-drafted' baseline bundles so the auditor and reconstructor
can be benchmarked deterministically end-to-end.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xe


# ==============================================================================
# 1. WORD (.DOCX) BUILDER
# ==============================================================================

def write_docx_spec(
    out_path: Path,
    *,
    title: str,
    subtitle: str,
    sections: list[tuple[str, list[str]]],
    slo_table: list[list[str]] | None = None,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    def run(txt: str, bold: bool = False, sz_hp: int = 21, color: str = "1E293B") -> str:
        b_tag = "<w:b/>" if bold else ""
        return (
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'{b_tag}<w:color w:val="{color}"/><w:sz w:val="{sz_hp}"/></w:rPr>'
            f'<w:t xml:space="preserve">{xe(txt)}</w:t></w:r>'
        )

    paras: list[str] = [
        f'<w:p><w:pPr><w:pStyle w:val="Title"/><w:spacing w:after="80"/></w:pPr>{run(title, bold=True, sz_hp=36, color="0F172A")}</w:p>',
        f'<w:p><w:pPr><w:spacing w:after="180"/></w:pPr>{run(subtitle, bold=True, sz_hp=22, color="1E3A8A")}</w:p>',
    ]

    for heading, items in sections:
        paras.append(
            f'<w:p><w:pPr><w:pStyle w:val="Heading1"/><w:spacing w:before="180" w:after="80"/>'
            '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="1E3A8A"/></w:pBdr></w:pPr>'
            f'{run(heading, bold=True, sz_hp=25, color="0F172A")}</w:p>'
        )
        for item in items:
            paras.append(
                f'<w:p><w:pPr><w:spacing w:after="90"/></w:pPr>{run(item, bold=False, sz_hp=21)}</w:p>'
            )

    if slo_table:
        rows_xml: list[str] = []
        for r_idx, row in enumerate(slo_table):
            cells_xml: list[str] = []
            for cell in row:
                fill = "0F172A" if r_idx == 0 else ("F8FAFC" if r_idx % 2 == 1 else "FFFFFF")
                col = "FFFFFF" if r_idx == 0 else "1E293B"
                cells_xml.append(
                    f'<w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/></w:tcPr>'
                    f'<w:p><w:pPr><w:spacing w:before="40" w:after="40"/></w:pPr>'
                    f'{run(cell, bold=(r_idx == 0), sz_hp=19, color=col)}</w:p></w:tc>'
                )
            rows_xml.append(f'<w:tr>{"".join(cells_xml)}</w:tr>')
        paras.append(
            '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '</w:tblBorders></w:tblPr>'
            f'{"".join(rows_xml)}</w:tbl>'
        )

    sect_pr = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(paras)}{sect_pr}</w:body></w:document>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>'
        '</w:styles>'
    )
    ctypes = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ctypes)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)


# ==============================================================================
# 2. EXCEL (.XLSX) SPREADSHEETML BUILDER (WITH LIVE <f> FORMULAS!)
# ==============================================================================

CellSpec = dict[str, Any]  # {"type": "s"|"n"|"f"|"e", "val": ..., "formula": ...}


def _col_letter(col_idx_1: int) -> str:
    out = ""
    n = col_idx_1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def write_xlsx_workbook(out_path: Path, sheets: list[tuple[str, list[list[CellSpec]]]]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shared_strings: list[str] = []
    ss_index: dict[str, int] = {}

    def intern_str(s: str) -> int:
        if s not in ss_index:
            ss_index[s] = len(shared_strings)
            shared_strings.append(s)
        return ss_index[s]

    sheet_xmls: list[tuple[str, str]] = []
    for s_name, rows in sheets:
        row_nodes: list[str] = []
        for r_idx, row in enumerate(rows, start=1):
            c_nodes: list[str] = []
            style_attr = ' s="1"' if r_idx == 1 else ""
            for c_idx, cell in enumerate(row, start=1):
                ref = f"{_col_letter(c_idx)}{r_idx}"
                ctype = cell["type"]
                if ctype == "s":
                    sid = intern_str(str(cell["val"]))
                    c_nodes.append(f'<c r="{ref}" t="s"{style_attr}><v>{sid}</v></c>')
                elif ctype == "n":
                    c_nodes.append(f'<c r="{ref}"{style_attr}><v>{cell["val"]}</v></c>')
                elif ctype == "f":
                    c_nodes.append(
                        f'<c r="{ref}"{style_attr}><f>{xe(str(cell["formula"]))}</f><v>{cell["val"]}</v></c>'
                    )
                elif ctype == "e":
                    f_part = f'<f>{xe(str(cell["formula"]))}</f>' if cell.get("formula") else ""
                    c_nodes.append(f'<c r="{ref}" t="e"{style_attr}>{f_part}<v>{xe(str(cell["val"]))}</v></c>')
            row_nodes.append(f'<row r="{r_idx}">{"".join(c_nodes)}</row>')
        s_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_nodes)}</sheetData></worksheet>'
        )
        sheet_xmls.append((s_name, s_xml))

    ss_items = "".join(f"<si><t>{xe(s)}</t></si>" for s in shared_strings)
    ss_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">'
        f"{ss_items}</sst>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF0F172A"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '</cellXfs></styleSheet>'
    )
    wb_sheets = "".join(
        f'<sheet name="{xe(name)}" sheetId="{idx}" r:id="rId{idx}"/>'
        for idx, (name, _) in enumerate(sheet_xmls, start=1)
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{wb_sheets}</sheets></workbook>'
    )
    wb_rels_items = [
        f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
        for idx in range(1, len(sheet_xmls) + 1)
    ]
    wb_rels_items.append(
        f'<Relationship Id="rId{len(sheet_xmls) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    wb_rels_items.append(
        f'<Relationship Id="rId{len(sheet_xmls) + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
    )
    wb_rels = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(wb_rels_items)}</Relationships>'

    sheet_overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for idx in range(1, len(sheet_xmls) + 1)
    )
    ctypes = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        f"{sheet_overrides}</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ctypes)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/sharedStrings.xml", ss_xml)
        for idx, (_, sxml) in enumerate(sheet_xmls, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", sxml)


# ==============================================================================
# 3. POWERPOINT (.PPTX) WIDESCREEN PRESENTATIONML BUILDER
# ==============================================================================

def _pptx_shape(
    sp_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    paragraphs: list[tuple[str, int, bool, str]],
    *,
    fill_rgb: str | None = None,
    border_rgb: str | None = None,
) -> str:
    """Create a PresentationML <p:sp> rectangle with positioned EMU geometry and styled paragraphs."""
    fill_xml = (
        f'<a:solidFill><a:srgbClr val="{fill_rgb}"/></a:solidFill>'
        if fill_rgb
        else "<a:noFill/>"
    )
    ln_xml = (
        f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_rgb}"/></a:solidFill></a:ln>'
        if border_rgb
        else ""
    )
    p_nodes: list[str] = []
    for txt, sz_hundredths, is_bold, rgb in paragraphs:
        b_attr = ' b="1"' if is_bold else ""
        p_nodes.append(
            f'<a:p><a:r><a:rPr lang="en-US" sz="{sz_hundredths}"{b_attr} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{rgb}"/></a:solidFill>'
            f'<a:latin typeface="Calibri"/></a:rPr>'
            f'<a:t>{xe(txt)}</a:t></a:r></a:p>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{xe(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill_xml}{ln_xml}</p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" lIns="91440" tIns="68580" rIns="91440" bIns="68580"/>'
        f'<a:lstStyle/>{"".join(p_nodes)}</p:txBody></p:sp>'
    )


def write_pptx_deck(out_path: Path, slides_spec: list[dict[str, Any]]) -> None:
    """Write a native 16:9 widescreen (13.333in x 7.5in = 12192000 x 6858000 EMU) .pptx deck."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    SLIDE_W, SLIDE_H = 12192000, 6858000

    slide_xmls: list[str] = []
    for idx, sl in enumerate(slides_spec, start=1):
        shapes: list[str] = []
        next_id = 2

        # Top Action-Title Header Band
        action_title = sl["title"]
        eyebrow = sl.get("eyebrow", f"EXECUTIVE ARCHITECTURE BRIEF  |  SLIDE {idx}")
        shapes.append(
            _pptx_shape(
                next_id,
                "TitleBanner",
                0,
                0,
                SLIDE_W,
                1180000,
                [
                    (eyebrow, 1100, True, "38BDF8"),
                    (action_title, 2200, True, "FFFFFF"),
                ],
                fill_rgb="0F172A",
            )
        )
        next_id += 1

        # Optional 3-KPI Metric Strip
        kpis: list[tuple[str, str]] = sl.get("kpis", [])
        body_top = 1360000
        if kpis:
            card_w = 3650000
            gap = 260000
            start_x = 360000
            for k_idx, (k_num, k_lbl) in enumerate(kpis[:3]):
                kx = start_x + k_idx * (card_w + gap)
                shapes.append(
                    _pptx_shape(
                        next_id,
                        f"KPICard_{k_idx + 1}",
                        kx,
                        1340000,
                        card_w,
                        1080000,
                        [
                            (k_num, 2600, True, "1E3A8A"),
                            (k_lbl, 1250, False, "334155"),
                        ],
                        fill_rgb="F0F9FF",
                        border_rgb="38BDF8",
                    )
                )
                next_id += 1
            body_top = 2620000

        # Main Bullets Box (Left or Full Width depending on visual bar exhibit)
        bars: list[tuple[str, float, float, str]] = sl.get("bars", [])
        bullets: list[str] = sl.get("bullets", [])
        bullet_w = 5700000 if bars else 11470000
        bullet_y = sl.get("force_bullet_y", body_top)
        if bullets:
            b_paras = [(f"• {b}", 1450, False, "1E293B") for b in bullets]
            shapes.append(
                _pptx_shape(
                    next_id,
                    "KeyFindingsBox",
                    360000,
                    bullet_y,
                    bullet_w,
                    3750000,
                    b_paras,
                    fill_rgb="FFFFFF",
                    border_rgb="CBD5E1",
                )
            )
            next_id += 1

        # Optional Right-Side Quantitative Bar Chart Exhibit (Data Visualization!)
        if bars:
            chart_x = 6320000
            shapes.append(
                _pptx_shape(
                    next_id,
                    "ExhibitContainer",
                    chart_x,
                    body_top,
                    5510000,
                    3750000,
                    [(sl.get("exhibit_title", "QUANTITATIVE BENCHMARK EXHIBIT"), 1300, True, "0F172A")],
                    fill_rgb="F8FAFC",
                    border_rgb="CBD5E1",
                )
            )
            next_id += 1
            for b_idx, (lbl, val, max_val, bar_rgb) in enumerate(bars[:4]):
                row_y = body_top + 620000 + b_idx * 740000
                shapes.append(
                    _pptx_shape(
                        next_id,
                        f"BarLabel_{b_idx}",
                        chart_x + 140000,
                        row_y,
                        2150000,
                        500000,
                        [(lbl, 1150, True, "1E293B")],
                    )
                )
                next_id += 1
                ratio = max(0.08, min(1.0, val / max(1e-6, max_val)))
                bar_w = int(2950000 * ratio)
                shapes.append(
                    _pptx_shape(
                        next_id,
                        f"BarFill_{b_idx}",
                        chart_x + 2320000,
                        row_y + 60000,
                        bar_w,
                        380000,
                        [(f"{val:g}", 1100, True, "FFFFFF")],
                        fill_rgb=bar_rgb,
                    )
                )
                next_id += 1

        slide_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree>'
            '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            f'{"".join(shapes)}</p:spTree></p:cSld></p:sld>'
        )
        slide_xmls.append(slide_xml)

    sld_id_lst = "".join(
        f'<p:sldId id="{256 + idx}" r:id="rId{idx + 1}"/>'
        for idx in range(len(slide_xmls))
    )
    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{sld_id_lst}</p:sldIdLst>'
        f'<p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
        'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'
    )
    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="ArchSpecExecutive">'
        '<a:themeElements>'
        '<a:clrScheme name="Executive">'
        '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        '<a:dk2><a:srgbClr val="1E293B"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        '<a:accent1><a:srgbClr val="1E3A8A"/></a:accent1><a:accent2><a:srgbClr val="0284C7"/></a:accent2>'
        '<a:accent3><a:srgbClr val="059669"/></a:accent3><a:accent4><a:srgbClr val="D97706"/></a:accent4>'
        '<a:accent5><a:srgbClr val="4F46E5"/></a:accent5><a:accent6><a:srgbClr val="DC2626"/></a:accent6>'
        '<a:hlink><a:srgbClr val="2563EB"/></a:hlink><a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink>'
        '</a:clrScheme>'
        '<a:fontScheme name="Calibri"><a:majorFont><a:latin typeface="Calibri"/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Calibri"/></a:minorFont></a:fontScheme>'
        '<a:fmtScheme name="Default"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>'
        '</a:themeElements></a:theme>'
    )

    pres_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        *[
            f'<Relationship Id="rId{idx + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx + 1}.xml"/>'
            for idx in range(len(slide_xmls))
        ],
        f'<Relationship Id="rId{len(slide_xmls) + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
    ]
    slide_overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{idx + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for idx in range(len(slide_xmls))
    )
    ctypes = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        f"{slide_overrides}</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        '</Relationships>'
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        '</Relationships>'
    )
    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        '</Relationships>'
    )
    slide_rel_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '</Relationships>'
    )

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ctypes)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(pres_rels)}</Relationships>')
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        for idx, sxml in enumerate(slide_xmls, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", sxml)
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rel_xml)


# ==============================================================================
# 4. FLAWED AI DRAFT GENERATOR (REALISTIC DEFECT BENCHMARK FIXTURE)
# ==============================================================================

def create_flawed_ai_bundle(bundle_dir: Path) -> dict[str, Path]:
    """Generate a realistic flawed AI-drafted 3-file deliverable set for evaluation benchmarking."""
    bundle_dir.mkdir(parents=True, exist_ok=True)
    docx_p = bundle_dir / "ai_draft_migration_spec.docx"
    xlsx_p = bundle_dir / "ai_draft_tco_model.xlsx"
    pptx_p = bundle_dir / "ai_draft_exec_deck.pptx"

    # Flawed DOCX: vague AI buzzwords, no rollback plan, no idempotency, claims $1,850,000 savings & 95ms p99
    write_docx_spec(
        docx_p,
        title="Billing Migration Document",
        subtitle="AI-Generated Draft Overview",
        sections=[
            (
                "Overview",
                [
                    "We will seamlessly leverage next-generation cloud synergy to robustly modernize the billing monolith into holistic microservices.",
                    "Expected 3-year TCO savings are approximately $1,850,000 with target p99 latency under 95 ms during peak traffic.",
                    "Traffic will be switched over during a weekend window once testing looks good.",
                ],
            ),
        ],
        slo_table=None,
    )

    # Flawed XLSX: hardcoded dead totals (no <f> formulas!), #DIV/0! error, and $1,422,000 total (contradicting DOCX $1,850,000!)
    tco_rows: list[list[CellSpec]] = [
        [{"type": "s", "val": "Cost Category"}, {"type": "s", "val": "Legacy Annual USD"}, {"type": "s", "val": "Target Annual USD"}, {"type": "s", "val": "Annual Savings USD"}],
        [{"type": "s", "val": "Database Compute & Licensing"}, {"type": "n", "val": 420000}, {"type": "n", "val": 168000}, {"type": "n", "val": 252000}],
        [{"type": "s", "val": "Over-Provisioned App Nodes"}, {"type": "n", "val": 265000}, {"type": "n", "val": 115000}, {"type": "n", "val": 150000}],
        [{"type": "s", "val": "Incident & Manual Reconciliation Ops"}, {"type": "n", "val": 112000}, {"type": "n", "val": 40000}, {"type": "n", "val": 72000}],
        [{"type": "s", "val": "Total Annual"}, {"type": "n", "val": 797000}, {"type": "n", "val": 323000}, {"type": "n", "val": 474000}],
        [{"type": "s", "val": "3-Year Cumulative Savings"}, {"type": "s", "val": ""}, {"type": "s", "val": ""}, {"type": "n", "val": 1422000}],
        [{"type": "s", "val": "ROI Ratio"}, {"type": "s", "val": ""}, {"type": "s", "val": ""}, {"type": "e", "val": "#DIV/0!", "formula": "D5/0"}],
    ]
    write_xlsx_workbook(xlsx_p, [("TCO_Summary", tco_rows)])

    # Flawed PPTX: lazy topic-only titles ("Overview", "Migration Plan"), wall-of-text 68-word bullet, overlapping y=950000 box, no bar chart, claims $2,100,000 savings & 42ms p99!
    write_pptx_deck(
        pptx_p,
        [
            {
                "title": "Overview",
                "bullets": [
                    "This presentation covers our billing system migration strategy where we plan to move from our old database to a new cloud architecture that will seamlessly unlock transformative scalability across all global enterprise customer segments while reducing operational overhead and improving developer velocity across multiple engineering squads without requiring major manual intervention or downtime.",
                    "Projected 3-year TCO savings of $2,100,000 with p99 latency under 42 ms.",
                ],
                "force_bullet_y": 950000,  # Overlaps 1,180,000 EMU TitleBanner!
            },
            {
                "title": "Migration Plan",
                "bullets": [
                    "Step 1: Build new service.",
                    "Step 2: Copy database tables.",
                    "Step 3: Switch DNS traffic.",
                ],
            },
        ],
    )
    return {"docx": docx_p, "xlsx": xlsx_p, "pptx": pptx_p}
