"""Xuất đúng mẫu DOCX đã cung cấp, không tự điền trường không có nguồn."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn

TEMPLATE = Path(__file__).with_name("template.docx")

def set_text(p, value):
    if p.runs:
        p.runs[0].text = str(value)
        for run in p.runs[1:]:
            run.text = ""
    else:
        p.add_run(str(value))

def set_cell(cell, value, numbering=False):
    p = cell.paragraphs[0]
    if numbering:
        # Mẫu dùng danh sách đánh số tự động: bỏ numPr để không bị số kép.
        for prop in p._p.xpath("./w:pPr/w:numPr"):
            prop.getparent().remove(prop)
    set_text(p, value)
    for p2 in cell.paragraphs[1:]:
        p2.clear()

def fill_table(table, records):
    if len(table.rows) < 2 or len(table.rows[0].cells) < 5:
        raise ValueError("Mẫu Word không đúng cấu trúc bảng.")
    row_template = deepcopy(table.rows[1]._tr)
    for row in list(table.rows)[1:]:
        table._tbl.remove(row._tr)
    for i, r in enumerate(records, 1):
        table._tbl.append(deepcopy(row_template))
        row = table.rows[-1]
        raw_date = r.get("issue_date", "")
        date_text = "/".join(raw_date.split("-")[::-1]) if raw_date else ""
        values = [f"{i}.", r.get("agency", ""), r.get("number", ""),
                  date_text, r.get("summary", "")]
        for j, val in enumerate(values):
            set_cell(row.cells[j], val, numbering=j == 0)

def export_word(records, month, year):
    doc = Document(TEMPLATE)
    central = [r for r in records if r.get("group") == "Bộ / Trung ương"]
    local = [r for r in records if r.get("group") == "Địa phương"]
    def count_year(rows):
        return sum(r.get("issue_date", "")[:4] == str(year) for r in rows)
    lines = {
        "DANH MỤC VĂN BẢN KIỂM TRA THÁNG": f"DANH MỤC VĂN BẢN KIỂM TRA THÁNG {month:02d}/{year}",
        "Tổng:": f"Tổng:      {len(records)}  văn bản",
        "Bộ:": f"Bộ:   {len(central)} văn bản (ban hành năm {year}:  {count_year(central)}  văn bản)",
        "Địa phương:": f"Địa phương:  {len(local)} văn bản (ban hành năm {year}:  {count_year(local)} văn bản)",
    }
    for p in doc.paragraphs:
        for prefix, value in lines.items():
            if p.text.strip().startswith(prefix):
                set_text(p, value)
                break
    fill_table(doc.tables[0], central)
    fill_table(doc.tables[1], local)
    result = BytesIO()
    doc.save(result)
    return result.getvalue()
