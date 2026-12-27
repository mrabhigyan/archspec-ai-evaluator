"""Rubric-Scored Evaluator for AI-Generated Word (.docx), Excel (.xlsx), and PowerPoint (.pptx) Deliverables.

Audits structural OpenXML quality, engineering depth, live spreadsheet formula integrity,
executive PowerPoint Action-Title & cognitive-load visual design, and cross-artifact numerical
consistency across all three deliverables.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}

WEAK_TOPIC_TITLES = {
    "overview",
    "agenda",
    "introduction",
    "architecture",
    "migration plan",
    "summary",
    "next steps",
    "conclusion",
    "background",
    "tco",
    "financials",
}

AI_FLUFF_PATTERNS = [
    r"\bseamlessly\b",
    r"\bsynergy\b",
    r"\bholistic\b",
    r"\btransformative\b",
    r"\bnext-generation\b",
    r"\brobustly\b",
]

ACTION_VERBS = {
    "cuts", "cut", "reduces", "reduce", "eliminates", "eliminate", "enforces", "enforce",
    "delivers", "deliver", "saves", "save", "prevents", "prevent", "achieves", "achieve",
    "accelerates", "guarantees", "guarantee", "unlocks", "lowers", "caps", "proves", "reaches",
}


@dataclass
class DeliverableScore:
    artifact_type: str
    file_name: str
    overall_score: float
    passed: bool
    subscores: dict[str, float]
    extracted_claims: dict[str, float | None]
    defects: list[str] = field(default_factory=list)
    strengths_to_preserve: list[str] = field(default_factory=list)


@dataclass
class BundleAuditReport:
    bundle_score: float
    cross_artifact_consistency_score: float
    all_passed: bool
    docx: DeliverableScore
    xlsx: DeliverableScore
    pptx: DeliverableScore
    cross_artifact_defects: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _extract_3yr_tco_usd(text: str) -> float | None:
    # Match e.g. "$1,422,000" or "$1.422M" near TCO / savings
    m_exact = re.search(r"\$\s*([0-9]{1,3}(?:,[0-9]{3})+)", text)
    if m_exact:
        return float(m_exact.group(1).replace(",", ""))
    m_mil = re.search(r"\$\s*([0-9]+\.[0-9]+)\s*M\b", text, re.IGNORECASE)
    if m_mil:
        return round(float(m_mil.group(1)) * 1_000_000, 2)
    return None


def _extract_p99_ms(text: str) -> float | None:
    m = re.search(r"p99[^0-9]{0,25}([0-9]+(?:\.[0-9]+)?)\s*ms", text, re.IGNORECASE)
    if m:
        return float(m.group(1))
    return None


# ==============================================================================
# 1. WORD (.DOCX) ENGINEERING SPECIFICATION AUDITOR
# ==============================================================================

def audit_docx(docx_path: Path) -> DeliverableScore:
    with zipfile.ZipFile(docx_path, "r") as zf:
        root = ET.fromstring(zf.read("word/document.xml"))

    paragraphs = [
        "".join(t.text or "" for t in p.findall(".//w:t", NS)).strip()
        for p in root.findall(".//w:p", NS)
    ]
    paragraphs = [p for p in paragraphs if p]
    full_text = "\n".join(paragraphs)
    tables = root.findall(".//w:tbl", NS)
    headings = [
        p for p in root.findall(".//w:p", NS)
        if any(s.attrib.get(f"{{{NS['w']}}}val", "").startswith("Heading") for s in p.findall(".//w:pStyle", NS))
    ]

    defects: list[str] = []
    strengths: list[str] = []

    # Axis 1: Architectural pillars (idempotency, dual-write/strangler, rollback gate, security/auth, SLO)
    pillars = {
        "strangler_or_dual_write": bool(re.search(r"dual-write|strangler", full_text, re.I)),
        "idempotency": bool(re.search(r"idempoten", full_text, re.I)),
        "automated_rollback": bool(re.search(r"rollback|circuit[- ]breaker", full_text, re.I)),
        "shadow_parity": bool(re.search(r"shadow[- ]read|parity", full_text, re.I)),
        "security_boundary": bool(re.search(r"hmac|sha-256|rbac|oidc|encryption|tenant", full_text, re.I)),
    }
    arch_score = round((sum(pillars.values()) / len(pillars)) * 100.0, 1)
    for k, ok in pillars.items():
        if not ok:
            defects.append(f"DOCX missing core engineering architecture pillar: {k.replace('_', ' ')}.")
        else:
            strengths.append(f"DOCX explicitly specifies {k.replace('_', ' ')}.")

    # Axis 2: Quantitative SLO Table & Structure
    struct_score = 40.0
    if len(headings) >= 3:
        struct_score += 30.0
    else:
        defects.append(f"DOCX has insufficient section hierarchy ({len(headings)} headings; expected >= 3).")
    if len(tables) >= 1:
        struct_score += 30.0
        strengths.append("DOCX includes structured OpenXML SLO / migration phase specification table.")
    else:
        defects.append("DOCX lacks a structured SLO / phase acceptance criteria table.")

    # Axis 3: Executive Prose Precision (penalize AI fluff words)
    fluff_hits = sum(len(re.findall(pat, full_text, re.I)) for pat in AI_FLUFF_PATTERNS)
    prose_score = max(20.0, 100.0 - fluff_hits * 18.0)
    if fluff_hits > 0:
        defects.append(f"DOCX contains {fluff_hits} vague AI filler buzzwords ('seamlessly', 'synergy', 'holistic', etc.).")

    overall = round(0.50 * arch_score + 0.25 * struct_score + 0.25 * prose_score, 1)
    claims = {
        "tco_3yr_savings_usd": _extract_3yr_tco_usd(full_text),
        "p99_slo_ms": _extract_p99_ms(full_text),
    }
    return DeliverableScore(
        artifact_type="docx",
        file_name=docx_path.name,
        overall_score=overall,
        passed=overall >= 85.0 and not any("missing core" in d for d in defects),
        subscores={"architecture_completeness": arch_score, "document_structure": struct_score, "prose_precision": prose_score},
        extracted_claims=claims,
        defects=defects,
        strengths_to_preserve=strengths[:3],
    )


# ==============================================================================
# 2. EXCEL (.XLSX) FINANCIAL & CAPACITY WORKBOOK AUDITOR
# ==============================================================================

def audit_xlsx(xlsx_path: Path) -> DeliverableScore:
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        ss_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            ss_strings = ["".join(t.text or "" for t in si.findall(".//x:t", NS)) for si in ss_root.findall(".//x:si", NS)]

        sheet_files = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        formula_count = 0
        numeric_count = 0
        error_cells: list[str] = []
        dead_total_rows: list[str] = []
        extracted_3yr_tco: float | None = None
        extracted_p99: float | None = None
        preserved_line_items = 0

        for sf in sheet_files:
            sroot = ET.fromstring(zf.read(sf))
            for row in sroot.findall(".//x:row", NS):
                row_texts: list[str] = []
                row_has_formula = False
                row_numbers: list[float] = []
                for c in row.findall("x:c", NS):
                    ref = c.attrib.get("r", "")
                    ctype = c.attrib.get("t", "")
                    f_el = c.find("x:f", NS)
                    v_el = c.find("x:v", NS)
                    val_raw = v_el.text if v_el is not None and v_el.text is not None else ""
                    if f_el is not None and (f_el.text or "").strip():
                        formula_count += 1
                        row_has_formula = True
                    if ctype == "e" or val_raw.startswith("#"):
                        error_cells.append(f"{sf}:{ref}={val_raw}")
                    elif ctype == "s" and val_raw.isdigit():
                        idx = int(val_raw)
                        if 0 <= idx < len(ss_strings):
                            row_texts.append(ss_strings[idx])
                    else:
                        try:
                            num = float(val_raw)
                            numeric_count += 1
                            row_numbers.append(num)
                        except ValueError:
                            pass

                joined_lbl = " ".join(row_texts).lower()
                if any(k in joined_lbl for k in ("database compute", "app nodes", "reconciliation ops")):
                    preserved_line_items += 1
                if ("total" in joined_lbl or "cumulative" in joined_lbl or "savings" in joined_lbl) and row_numbers and not row_has_formula:
                    dead_total_rows.append(" ".join(row_texts))
                if "3-year cumulative savings" in joined_lbl and row_numbers:
                    extracted_3yr_tco = max(row_numbers)
                if "target p99 latency slo (ms)" in joined_lbl and row_numbers:
                    extracted_p99 = row_numbers[0]

    defects: list[str] = []
    strengths: list[str] = []

    if preserved_line_items >= 3:
        strengths.append(f"XLSX preserves all {preserved_line_items} core unit-cost baseline line items ($797K -> $323K/yr).")

    # Axis 1: Dynamic Formula Coverage (<f> tags vs hardcoded totals)
    if formula_count == 0 or dead_total_rows:
        formula_score = max(15.0, min(60.0, formula_count * 12.0 - len(dead_total_rows) * 15.0))
        defects.append(
            f"XLSX contains {len(dead_total_rows)} hardcoded summary/total rows without live Excel <f> formulas ({formula_count} formulas found)."
        )
    else:
        formula_score = min(100.0, 70.0 + formula_count * 4.0)
        strengths.append(f"XLSX uses {formula_count} live SpreadsheetML <f> formulas with zero hardcoded totals.")

    # Axis 2: Formula Error Hygiene (#DIV/0!, #REF!, #VALUE!)
    if error_cells:
        err_score = max(0.0, 100.0 - len(error_cells) * 45.0)
        defects.append(f"XLSX contains {len(error_cells)} broken Excel formula error cell(s): {', '.join(error_cells)}.")
    else:
        err_score = 100.0

    # Axis 3: Multi-Sheet Financial + Capacity Coverage
    structure_score = 100.0 if len(sheet_files) >= 2 else 55.0
    if len(sheet_files) < 2:
        defects.append("XLSX has only 1 worksheet; missing dedicated Throughput & SLO Capacity Sizing tab.")
    else:
        strengths.append(f"XLSX separates TCO Financial Model and SLO Capacity Sizing across {len(sheet_files)} tabs.")

    overall = round(0.45 * formula_score + 0.35 * err_score + 0.20 * structure_score, 1)
    return DeliverableScore(
        artifact_type="xlsx",
        file_name=xlsx_path.name,
        overall_score=overall,
        passed=overall >= 88.0 and not error_cells and not dead_total_rows,
        subscores={"dynamic_formula_integrity": round(formula_score, 1), "zero_error_hygiene": err_score, "workbook_structure": structure_score},
        extracted_claims={"tco_3yr_savings_usd": extracted_3yr_tco, "p99_slo_ms": extracted_p99},
        defects=defects,
        strengths_to_preserve=strengths,
    )


# ==============================================================================
# 3. POWERPOINT (.PPTX) EXECUTIVE VISUAL STORYTELLING AUDITOR
# ==============================================================================

def _boxes_overlap(b1: tuple[int, int, int, int], b2: tuple[int, int, int, int]) -> bool:
    x1, y1, w1, h1 = b1
    x2, y2, w2, h2 = b2
    # Ignore if one container intentionally encloses a sub-bar inside ExhibitContainer
    if x1 <= x2 and y1 <= y2 and x1 + w1 >= x2 + w2 and y1 + h1 >= y2 + h2:
        return False
    if x2 <= x1 and y2 <= y1 and x2 + w2 >= x1 + w1 and y2 + h2 >= y1 + h1:
        return False
    overlap_x = max(0, min(x1 + w1, x2 + w2) - max(x1, x2))
    overlap_y = max(0, min(y1 + h1, y2 + h2) - max(y1, y2))
    return overlap_x > 45000 and overlap_y > 45000


def audit_pptx(pptx_path: Path) -> DeliverableScore:
    with zipfile.ZipFile(pptx_path, "r") as zf:
        slide_files = sorted(n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n))
        action_title_passes = 0
        wall_of_text_slides = 0
        overlap_collisions = 0
        visual_exhibit_slides = 0
        all_text_parts: list[str] = []
        defects: list[str] = []
        strengths: list[str] = []

        for sf in slide_files:
            sroot = ET.fromstring(zf.read(sf))
            boxes: list[tuple[str, tuple[int, int, int, int]]] = []
            slide_title = ""
            slide_word_count = 0
            max_para_words = 0
            has_exhibit = False

            for sp in sroot.findall(".//p:sp", NS):
                nv = sp.find("p:nvSpPr/p:cNvPr", NS)
                sp_name = nv.attrib.get("name", "") if nv is not None else ""
                xfrm = sp.find("p:spPr/a:xfrm", NS)
                if xfrm is not None:
                    off = xfrm.find("a:off", NS)
                    ext = xfrm.find("a:ext", NS)
                    if off is not None and ext is not None:
                        b = (
                            int(off.attrib.get("x", "0")),
                            int(off.attrib.get("y", "0")),
                            int(ext.attrib.get("cx", "0")),
                            int(ext.attrib.get("cy", "0")),
                        )
                        boxes.append((sp_name, b))
                if sp_name.startswith(("BarFill_", "KPICard_")):
                    has_exhibit = True

                paras = ["".join(t.text or "" for t in p.findall(".//a:t", NS)).strip() for p in sp.findall(".//a:p", NS)]
                paras = [p for p in paras if p]
                all_text_parts.extend(paras)
                if sp_name == "TitleBanner" and paras:
                    slide_title = paras[-1]
                else:
                    for p_txt in paras:
                        wc = len(p_txt.split())
                        slide_word_count += wc
                        max_para_words = max(max_para_words, wc)

            if has_exhibit:
                visual_exhibit_slides += 1

            # Check Action Title quality: >= 6 words, not a bare topic label, includes a verb or metric
            t_low = slide_title.strip().lower()
            t_words = [w.strip(".,:%$()-") for w in t_low.split()]
            has_metric_or_verb = bool(re.search(r"\d", slide_title)) or any(w in ACTION_VERBS for w in t_words)
            if t_low in WEAK_TOPIC_TITLES or len(t_words) < 5 or not has_metric_or_verb:
                defects.append(f"{sf}: Weak topic title {slide_title!r} lacks executive conclusion/metric Action Title.")
            else:
                action_title_passes += 1

            # Check cognitive load / wall-of-text bullets
            if max_para_words > 36 or slide_word_count > 135:
                wall_of_text_slides += 1
                defects.append(f"{sf}: Cognitive overload (max bullet={max_para_words} words, slide={slide_word_count} words).")

            # Check EMU bounding-box collisions
            for i in range(len(boxes)):
                for j in range(i + 1, len(boxes)):
                    if _boxes_overlap(boxes[i][1], boxes[j][1]):
                        overlap_collisions += 1
                        defects.append(f"{sf}: Visual EMU overlap between {boxes[i][0]!r} and {boxes[j][0]!r}.")

    n_slides = max(1, len(slide_files))
    title_score = round((action_title_passes / n_slides) * 100.0, 1)
    density_score = max(15.0, round(100.0 - (wall_of_text_slides / n_slides) * 80.0, 1))
    layout_score = max(0.0, 100.0 - overlap_collisions * 40.0)
    exhibit_score = min(100.0, round((visual_exhibit_slides / max(1, min(3, n_slides))) * 100.0, 1))
    if visual_exhibit_slides == 0:
        defects.append("PPTX has zero quantitative KPI cards or bar-chart data visualizations.")
    else:
        strengths.append(f"PPTX embeds {visual_exhibit_slides} slides with structured KPI cards and DrawingML bar exhibits.")
    if action_title_passes == len(slide_files) and len(slide_files) >= 4:
        strengths.append(f"All {len(slide_files)} slides lead with metric-backed executive Action Titles.")

    full_txt = "\n".join(all_text_parts)
    if "42 ms" in full_txt:
        strengths.append("PPTX accurately anchors the 42 ms p99 latency SLO target.")

    overall = round(0.35 * title_score + 0.25 * density_score + 0.20 * layout_score + 0.20 * exhibit_score, 1)
    return DeliverableScore(
        artifact_type="pptx",
        file_name=pptx_path.name,
        overall_score=overall,
        passed=overall >= 88.0 and overlap_collisions == 0 and wall_of_text_slides == 0,
        subscores={
            "action_title_hierarchy": title_score,
            "cognitive_load_discipline": density_score,
            "emu_visual_geometry": layout_score,
            "data_visualization_exhibits": exhibit_score,
        },
        extracted_claims={
            "tco_3yr_savings_usd": _extract_3yr_tco_usd(full_txt),
            "p99_slo_ms": _extract_p99_ms(full_txt),
        },
        defects=defects,
        strengths_to_preserve=strengths,
    )


# ==============================================================================
# 4. CROSS-ARTIFACT BUNDLE CONSISTENCY AUDITOR
# ==============================================================================

def audit_deliverable_bundle(docx_path: Path, xlsx_path: Path, pptx_path: Path) -> BundleAuditReport:
    d_res = audit_docx(docx_path)
    x_res = audit_xlsx(xlsx_path)
    p_res = audit_pptx(pptx_path)

    cross_defects: list[str] = []
    tcos = {
        k: v
        for k, v in (
            ("DOCX", d_res.extracted_claims.get("tco_3yr_savings_usd")),
            ("XLSX", x_res.extracted_claims.get("tco_3yr_savings_usd")),
            ("PPTX", p_res.extracted_claims.get("tco_3yr_savings_usd")),
        )
        if v is not None
    }
    p99s = {
        k: v
        for k, v in (
            ("DOCX", d_res.extracted_claims.get("p99_slo_ms")),
            ("XLSX", x_res.extracted_claims.get("p99_slo_ms")),
            ("PPTX", p_res.extracted_claims.get("p99_slo_ms")),
        )
        if v is not None
    }

    consistency = 100.0
    if len(set(tcos.values())) > 1:
        consistency -= 50.0
        cross_defects.append(f"Cross-artifact 3-Year TCO hallucination/mismatch: {tcos}.")
    elif len(tcos) < 3:
        consistency -= 20.0
        cross_defects.append(f"3-Year TCO figure missing in one or more artifacts (found in {list(tcos.keys())}).")

    if len(set(p99s.values())) > 1:
        consistency -= 50.0
        cross_defects.append(f"Cross-artifact p99 latency SLO mismatch: {p99s}.")
    elif len(p99s) < 3:
        consistency -= 20.0
        cross_defects.append(f"p99 latency SLO missing in one or more artifacts (found in {list(p99s.keys())}).")

    consistency = max(0.0, consistency)
    bundle_score = round(
        0.28 * d_res.overall_score + 0.28 * x_res.overall_score + 0.28 * p_res.overall_score + 0.16 * consistency,
        1,
    )
    all_ok = d_res.passed and x_res.passed and p_res.passed and consistency == 100.0
    return BundleAuditReport(
        bundle_score=bundle_score,
        cross_artifact_consistency_score=consistency,
        all_passed=all_ok,
        docx=d_res,
        xlsx=x_res,
        pptx=p_res,
        cross_artifact_defects=cross_defects,
    )
