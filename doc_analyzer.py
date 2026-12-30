"""
Engineering Document Analyzer & Auditor for Transformer Design.
Supports PDF, DOCX, XLSX, and CSV documents.
Extracts specifications, audits formulas, traces dependencies, detects inconsistencies,
and compares multiple documents for conflicts.
"""

import os
import re
import csv
import math
from typing import Dict, List, Any, Optional, Tuple

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import docx
except ImportError:
    docx = None

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    import xlrd
except ImportError:
    xlrd = None


PARAM_DEFINITIONS = {
    "kva": {
        "label": "Power Rating",
        "unit": "kVA",
        "aliases": ["power rating", "kva", "rated power", "rated capacity", "capacity", "rating (kva)", "power (kva)"],
        "patterns": [
            r"(?:power\s*rating|capacity|rated\s*kva|kva)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:kva|mva)?\b",
            r"\b([0-9]+(?:\.[0-9]+)?)\s*kVA\b",
        ],
        "default": 100.0,
        "valid_range": (1.0, 100000.0),
    },
    "num_phases": {
        "label": "Number of Phases",
        "unit": "phases",
        "aliases": ["number of phases", "phases", "no. of phases", "phase count", "no. of phase"],
        "patterns": [
            r"(?:number\s*of\s*phases|phases|phase\s*count|no\.\s*of\s*phase)\s*[:=,\t ]+([13])\b",
            r"\b([13])\s*[- ]?phase\b",
        ],
        "default": 3,
        "valid_range": (1, 3),
    },
    "hv_voltage": {
        "label": "HV Voltage",
        "unit": "V",
        "aliases": ["hv voltage", "primary voltage", "high voltage", "v1", "hv (v)", "hv kv", "rated hv"],
        "patterns": [
            r"(?:hv\s*voltage|primary\s*voltage|high\s*voltage|v1|rated\s*hv)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:v|kv)?\b",
            r"\b([0-9]+(?:\.[0-9]+)?)\s*kV\s*(?:HV|\/)",
        ],
        "default": 11000.0,
        "valid_range": (100.0, 765000.0),
    },
    "lv_voltage": {
        "label": "LV Voltage",
        "unit": "V",
        "aliases": ["lv voltage", "secondary voltage", "low voltage", "v2", "lv (v)", "lv v", "rated lv"],
        "patterns": [
            r"(?:lv\s*voltage|secondary\s*voltage|low\s*voltage|v2|rated\s*lv)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:v|kv)?\b",
            r"\/\s*([0-9]+(?:\.[0-9]+)?)\s*(?:V|kV)\s*(?:LV)?\b",
        ],
        "default": 433.0,
        "valid_range": (50.0, 33000.0),
    },
    "frequency": {
        "label": "Frequency",
        "unit": "Hz",
        "aliases": ["frequency", "freq", "system frequency", "freq (hz)", "frequency (hz)"],
        "patterns": [
            r"(?:frequency|system\s*frequency|freq)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:hz)?\b",
            r"\b([56]0)\s*Hz\b",
        ],
        "default": 50.0,
        "valid_range": (25.0, 400.0),
    },
    "flux_density": {
        "label": "Flux Density (Bm)",
        "unit": "T",
        "aliases": ["flux density", "bm", "max flux density", "magnetic flux density", "bm (t)", "flux density (t)"],
        "patterns": [
            r"(?:flux\s*density|max\s*flux\s*density|bm)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:t|tesla|wb\/m2)?\b",
        ],
        "default": 1.6,
        "valid_range": (0.8, 1.95),
    },
    "lv_turns": {
        "label": "LV Turns",
        "unit": "turns",
        "aliases": ["lv turns", "secondary turns", "n2", "lv winding turns", "turns (lv)"],
        "patterns": [
            r"(?:lv\s*turns|secondary\s*turns|n2|lv\s*winding\s*turns)\s*[:=,\t ]+([0-9]+)\b",
        ],
        "default": 76,
        "valid_range": (1, 10000),
    },
    "stack_factor": {
        "label": "Stacking Factor",
        "unit": "",
        "aliases": ["stacking factor", "stack factor", "ki", "core stacking factor"],
        "patterns": [
            r"(?:stacking\s*factor|stack\s*factor|ki)\s*[:=,\t ]+(0\.[0-9]+)\b",
        ],
        "default": 0.97,
        "valid_range": (0.85, 0.99),
    },
    "round_factor": {
        "label": "Rounding-off Factor",
        "unit": "",
        "aliases": ["rounding-off factor", "rounding factor", "round factor", "kd"],
        "patterns": [
            r"(?:rounding[\s-]*off\s*factor|round\s*factor|kd)\s*[:=,\t ]+(0\.[0-9]+)\b",
        ],
        "default": 0.935,
        "valid_range": (0.80, 0.98),
    },
    "num_steps": {
        "label": "Number of Core Steps",
        "unit": "steps",
        "aliases": ["number of steps", "core steps", "num steps", "steps count"],
        "patterns": [
            r"(?:number\s*of\s*steps|core\s*steps|step\s*count)\s*[:=,\t ]+([0-9]+)\b",
        ],
        "default": 9,
        "valid_range": (1, 15),
    },
    "hv_tapping": {
        "label": "HV Tapping Percentage",
        "unit": "%",
        "aliases": ["tapping", "tap range", "tapping percentage", "tappings"],
        "patterns": [
            r"(?:tapping|tap\s*range|tapping\s*percentage)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*%",
        ],
        "default": 5.0,
        "valid_range": (0.0, 20.0),
    },
    "lv_bare_w": {
        "label": "LV Bare Strip Width",
        "unit": "mm",
        "aliases": ["lv bare strip width", "lv strip width", "lv conductor width", "lv width"],
        "patterns": [
            r"(?:lv\s*bare\s*strip\s*width|lv\s*strip\s*width|lv\s*conductor\s*width)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:mm)?\b",
        ],
        "default": 11.0,
        "valid_range": (2.0, 50.0),
    },
    "lv_bare_t": {
        "label": "LV Bare Strip Thickness",
        "unit": "mm",
        "aliases": ["lv bare strip thick", "lv strip thickness", "lv conductor thickness", "lv thickness"],
        "patterns": [
            r"(?:lv\s*bare\s*strip\s*thick(?:ness)?|lv\s*strip\s*thick(?:ness)?)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:mm)?\b",
        ],
        "default": 4.5,
        "valid_range": (0.5, 20.0),
    },
    "hv_bare_d": {
        "label": "HV Bare Wire Diameter",
        "unit": "mm",
        "aliases": ["hv bare wire diameter", "hv wire dia", "hv wire diameter", "hv bare diameter"],
        "patterns": [
            r"(?:hv\s*bare\s*wire\s*dia(?:meter)?|hv\s*wire\s*dia(?:meter)?)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?)\s*(?:mm)?\b",
        ],
        "default": 1.7,
        "valid_range": (0.2, 10.0),
    },
    "resistivity": {
        "label": "Conductor Resistivity @ 75°C",
        "unit": "Ω·cm",
        "aliases": ["resistivity", "rho", "conductor resistivity", "aluminium resistivity", "copper resistivity"],
        "patterns": [
            r"(?:resistivity|rho)\s*[:=,\t ]+([0-9]+(?:\.[0-9]+)?(?:e[-+]?[0-9]+)?)\b",
        ],
        "default": 0.0345,
        "valid_range": (0.01, 0.1),
    },
}


class DocumentAnalyzer:
    """Parses, audits, and extracts data from engineering documents."""

    def __init__(self):
        pass

    def inspect_file(self, file_path: str) -> Dict[str, Any]:
        """Inspects file format and extracts text, tables, and formula data."""
        if not os.path.exists(file_path):
            return {"error": f"File not found: {file_path}"}

        ext = os.path.splitext(file_path)[1].lower()
        file_name = os.path.basename(file_path)

        res = {
            "file_name": file_name,
            "file_path": file_path,
            "ext": ext,
            "raw_text": "",
            "tables": [],
            "formulas": [],
            "extracted_specs": {},
            "audit_findings": [],
            "doc_types": [],
        }

        try:
            if ext == ".pdf":
                self._parse_pdf(file_path, res)
            elif ext in (".docx", ".doc"):
                self._parse_docx(file_path, res)
            elif ext == ".xlsx":
                self._parse_xlsx(file_path, res)
            elif ext == ".xls":
                self._parse_xls(file_path, res)
            elif ext == ".csv":
                self._parse_csv(file_path, res)
            else:
                res["error"] = f"Unsupported file format: {ext}"
                return res
        except Exception as e:
            res["error"] = f"Failed to parse {file_name}: {str(e)}"
            return res

        self._classify_and_extract(res)
        self._audit_engineering_rules(res)
        return res

    def _parse_pdf(self, file_path: str, res: Dict[str, Any]):
        if not pypdf:
            res["raw_text"] = "pypdf library not available."
            return

        text_pages = []
        with open(file_path, "rb") as f:
            reader = pypdf.PdfReader(f)
            for idx, page in enumerate(reader.pages):
                txt = page.extract_text() or ""
                if txt.strip():
                    text_pages.append(f"--- Page {idx+1} ---\n" + txt)
        res["raw_text"] = "\n\n".join(text_pages)

    def _parse_docx(self, file_path: str, res: Dict[str, Any]):
        if not docx:
            res["raw_text"] = "python-docx library not available."
            return

        doc = docx.Document(file_path)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]

        doc_tables = []
        for t_idx, table in enumerate(doc.tables):
            table_data = []
            for row in table.rows:
                row_vals = [cell.text.strip() for cell in row.cells]
                table_data.append(row_vals)
            doc_tables.append({"table_id": t_idx + 1, "rows": table_data})

        res["tables"] = doc_tables
        res["raw_text"] = "\n".join(paras)

    def _parse_csv(self, file_path: str, res: Dict[str, Any]):
        rows = []
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            for r in reader:
                if any(c.strip() for c in r):
                    rows.append([c.strip() for c in r])
        res["tables"] = [{"table_id": 1, "rows": rows}]

        lines = [", ".join(r) for r in rows]
        res["raw_text"] = "\n".join(lines)

    def _parse_xlsx(self, file_path: str, res: Dict[str, Any]):
        if not openpyxl:
            res["raw_text"] = "openpyxl library not available."
            return

        wb_formula = openpyxl.load_workbook(file_path, data_only=False)
        try:
            wb_values = openpyxl.load_workbook(file_path, data_only=True)
        except Exception:
            wb_values = wb_formula

        extracted_formulas = []
        all_text_lines = []
        tables = []

        for sheet_name in wb_formula.sheetnames:
            ws_f = wb_formula[sheet_name]
            ws_v = wb_values[sheet_name] if sheet_name in wb_values.sheetnames else ws_f

            sheet_rows = []
            for row_f, row_v in zip(ws_f.iter_rows(), ws_v.iter_rows()):
                row_data = []
                for cell_f, cell_v in zip(row_f, row_v):
                    c_coord = cell_f.coordinate
                    val_formula = str(cell_f.value) if cell_f.value is not None else ""
                    val_eval = str(cell_v.value) if cell_v.value is not None else ""

                    if val_formula.startswith("="):
                        extracted_formulas.append({
                            "sheet": sheet_name,
                            "cell": c_coord,
                            "formula": val_formula,
                            "evaluated_value": val_eval,
                        })
                        row_data.append(f"{val_eval} ({val_formula})")
                    else:
                        row_data.append(val_eval)

                if any(x.strip() for x in row_data):
                    sheet_rows.append(row_data)
                    all_text_lines.append(f"[{sheet_name}] " + " | ".join(row_data))

            tables.append({"sheet": sheet_name, "rows": sheet_rows})

        res["formulas"] = extracted_formulas
        res["tables"] = tables
        res["raw_text"] = "\n".join(all_text_lines)

    def _parse_xls(self, file_path: str, res: Dict[str, Any]):
        """Parses legacy Excel .xls files (BIFF8) with xlrd and fallback mechanisms."""
        if not xlrd:
            # Fallback to openpyxl if someone renamed xlsx to xls
            if openpyxl:
                try:
                    self._parse_xlsx(file_path, res)
                    if res.get("raw_text"):
                        return
                except Exception:
                    pass
            res["raw_text"] = "xlrd library not available for .xls files."
            return

        try:
            wb = xlrd.open_workbook(file_path, formatting_info=False)
            extracted_formulas = []
            all_text_lines = []
            tables = []

            for sheet_name in wb.sheet_names():
                sheet = wb.sheet_by_name(sheet_name)
                sheet_rows = []
                for r in range(sheet.nrows):
                    row_vals = []
                    for c in range(sheet.ncols):
                        cell = sheet.cell(r, c)
                        if cell.ctype == xlrd.XL_CELL_NUMBER:
                            val = cell.value
                            if isinstance(val, float) and val.is_integer():
                                val_str = str(int(val))
                            else:
                                val_str = f"{val:g}"
                        elif cell.ctype == xlrd.XL_CELL_DATE:
                            try:
                                val_str = str(xlrd.xldate.xldate_as_datetime(cell.value, wb.datemode))
                            except Exception:
                                val_str = str(cell.value)
                        elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                            val_str = "TRUE" if cell.value else "FALSE"
                        elif cell.ctype == xlrd.XL_CELL_ERROR:
                            err_name = xlrd.error_text_from_code.get(cell.value, f"#ERR{cell.value}")
                            val_str = err_name
                            coord = f"{xlrd.colname(c)}{r+1}"
                            extracted_formulas.append({
                                "sheet": sheet_name,
                                "cell": coord,
                                "formula": "CALCULATED_CELL",
                                "evaluated_value": err_name,
                            })
                        else:
                            val_str = str(cell.value).strip()

                        row_vals.append(val_str)

                    if any(x.strip() for x in row_vals):
                        sheet_rows.append(row_vals)
                        all_text_lines.append(f"[{sheet_name}] " + " | ".join(row_vals))

                tables.append({"sheet": sheet_name, "rows": sheet_rows})

            res["formulas"] = extracted_formulas
            res["tables"] = tables
            res["raw_text"] = "\n".join(all_text_lines)
            return
        except Exception as e_xlrd:
            # Fallback 1: openpyxl in case it's actually an openxml workbook
            if openpyxl:
                try:
                    self._parse_xlsx(file_path, res)
                    if res.get("raw_text"):
                        return
                except Exception:
                    pass
            # Fallback 2: CSV/TSV reader in case it was a text export saved as .xls
            try:
                self._parse_csv(file_path, res)
                if res.get("raw_text"):
                    return
            except Exception:
                pass
            raise e_xlrd

    def _classify_and_extract(self, res: Dict[str, Any]):
        """Extracts transformer parameters and classifies document type."""
        raw_text = res["raw_text"]
        has_formulas = len(res["formulas"]) > 0 or bool(re.search(r"[=]\s*[A-Za-z0-9_]+\s*[\+\-\*\/]", raw_text))

        extracted = {}

        # 1. Match from Key-Value Tables first (highest precision)
        for table in res["tables"]:
            rows = table.get("rows", [])
            sheet_ref = table.get("sheet") or f"Table {table.get('table_id')}"
            for r_idx, r in enumerate(rows):
                if len(r) >= 2:
                    k_cell = re.sub(r"[_\-:]", " ", r[0].strip().lower())
                    v_cell = r[1].strip()

                    for key, info in PARAM_DEFINITIONS.items():
                        if key in extracted:
                            continue
                        # Check exact alias match
                        matched_alias = False
                        for alias in info.get("aliases", []):
                            if alias in k_cell:
                                matched_alias = True
                                break

                        if matched_alias:
                            m = re.search(r"([0-9]+(?:\.[0-9]+)?)", v_cell)
                            if m:
                                try:
                                    val = float(m.group(1))
                                    vmin, vmax = info["valid_range"]
                                    if vmin <= val <= vmax:
                                        extracted[key] = {
                                            "key": key,
                                            "label": info["label"],
                                            "value": int(val) if val.is_integer() and key in ("num_phases", "lv_turns", "num_steps") else val,
                                            "unit": info["unit"],
                                            "source": f"{sheet_ref}, Row {r_idx+1}: '{r[0]} = {v_cell}'",
                                            "status": "Extracted",
                                        }
                                except ValueError:
                                    pass

        # 2. Regex search across raw text for remaining unextracted parameters
        for key, info in PARAM_DEFINITIONS.items():
            if key in extracted:
                continue
            for pat in info["patterns"]:
                match = re.search(pat, raw_text, re.IGNORECASE)
                if match:
                    val_str = match.group(1).replace(",", "")
                    try:
                        val = float(val_str)
                        vmin, vmax = info["valid_range"]
                        if vmin <= val <= vmax:
                            extracted[key] = {
                                "key": key,
                                "label": info["label"],
                                "value": int(val) if val.is_integer() and key in ("num_phases", "lv_turns", "num_steps") else val,
                                "unit": info["unit"],
                                "source": f"Matched pattern '{pat[:25]}...'",
                                "status": "Extracted",
                            }
                            break
                    except ValueError:
                        continue

        res["extracted_specs"] = extracted

        # Determine doc types
        has_specs = len(extracted) >= 2 or any(k in extracted for k in ("kva", "hv_voltage", "lv_voltage"))
        if has_specs and has_formulas:
            res["doc_types"] = ["specifications", "calculations", "hybrid"]
        elif has_formulas:
            res["doc_types"] = ["calculations"]
        elif has_specs:
            res["doc_types"] = ["specifications"]
        else:
            res["doc_types"] = ["general_engineering"]

    def _audit_engineering_rules(self, res: Dict[str, Any]):
        """Performs formula tracing and detects engineering inconsistencies or red flags."""
        findings = []
        specs = res.get("extracted_specs", {})
        formulas = res.get("formulas", [])

        # 1. Audit Excel formulas
        for f_entry in formulas:
            formula = f_entry["formula"]
            cell = f_entry["cell"]
            sheet = f_entry["sheet"]
            val = f_entry["evaluated_value"]

            deps = re.findall(r"\b([A-Z]+[0-9]+)\b", formula)
            f_entry["dependencies"] = deps

            if any(err in val for err in ["#DIV/0!", "#VALUE!", "#REF!", "#N/A", "#NAME?", "#NUM!"]):
                findings.append({
                    "severity": "CRITICAL",
                    "cell": f"{sheet}!{cell}",
                    "issue": f"Formula calculation error '{val}'",
                    "formula": formula,
                    "explanation": f"The formula in {cell} evaluated to an error: {val}. Check cell references: {', '.join(deps)}.",
                })

            if "/0" in formula.replace(" ", ""):
                findings.append({
                    "severity": "CRITICAL",
                    "cell": f"{sheet}!{cell}",
                    "issue": "Explicit division by zero detected in formula",
                    "formula": formula,
                    "explanation": "Formula contains direct division by zero.",
                })

        # 2. Physics & Engineering consistency checks on extracted values
        if "flux_density" in specs:
            bm = specs["flux_density"]["value"]
            if bm > 1.80:
                findings.append({
                    "severity": "WARNING",
                    "parameter": "flux_density",
                    "value": f"{bm} T",
                    "issue": "High magnetic flux density (Core Saturation Risk)",
                    "explanation": (
                        f"Specified flux density {bm} T exceeds standard CRGO limits (typically 1.55-1.72 T). "
                        "This will cause severe saturation, excessive magnetising current, core noise, and high no-load losses."
                    ),
                    "recommendation": "Reduce flux density to 1.60 T - 1.65 T for cold-rolled grain-oriented steel."
                })
            elif bm < 1.10:
                findings.append({
                    "severity": "INFO",
                    "parameter": "flux_density",
                    "value": f"{bm} T",
                    "issue": "Low flux density (Under-utilised Core)",
                    "explanation": f"Flux density {bm} T is unusually low. While core losses will be small, the transformer active weight and cost will increase significantly.",
                    "recommendation": "Consider operating around 1.50 - 1.65 T for optimum economy."
                })

        res["audit_findings"] = findings


def compare_documents(doc_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compares multiple analyzed documents to detect discrepancies and conflicts."""
    comparison = {
        "files_analyzed": [d.get("file_name") for d in doc_results],
        "shared_parameters": {},
        "conflicts": [],
        "consistent_values": [],
    }

    if len(doc_results) < 2:
        return comparison

    param_map = {}
    for doc in doc_results:
        f_name = doc.get("file_name", "unknown")
        for k, item in doc.get("extracted_specs", {}).items():
            if not isinstance(item, dict) or "value" not in item:
                continue
            if k not in param_map:
                param_map[k] = []
            param_map[k].append({
                "file": f_name,
                "label": item.get("label", k),
                "value": item["value"],
                "unit": item.get("unit", ""),
                "source": item.get("source", ""),
            })

    comparison["shared_parameters"] = param_map

    for k, occurrences in param_map.items():
        if len(occurrences) > 1:
            vals = [o["value"] for o in occurrences]
            first_val = vals[0]
            is_consistent = True
            for v in vals[1:]:
                if isinstance(first_val, (int, float)) and isinstance(v, (int, float)):
                    if abs(first_val - v) > 0.005 * max(abs(first_val), abs(v), 1e-6):
                        is_consistent = False
                        break
                elif str(first_val).strip().lower() != str(v).strip().lower():
                    is_consistent = False
                    break

            label = occurrences[0]["label"]
            unit = occurrences[0]["unit"]
            if is_consistent:
                comparison["consistent_values"].append({
                    "parameter": k,
                    "label": label,
                    "value": f"{first_val} {unit}".strip(),
                    "files": [o["file"] for o in occurrences],
                })
            else:
                conflict_details = " vs ".join([f"{o['file']}: {o['value']} {unit}".strip() for o in occurrences])
                comparison["conflicts"].append({
                    "parameter": k,
                    "label": label,
                    "details": conflict_details,
                    "occurrences": occurrences,
                    "warning": f"Discrepancy in {label} between uploaded documents: {conflict_details}",
                })

    return comparison
