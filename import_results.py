"""Đọc dữ liệu JSON người dùng đã lấy được từ nguồn chính thức."""
import json

def parse_results(payloads):
    docs = []
    for content in payloads:
        if isinstance(content, bytes):
            content = content.decode("utf-8-sig")
        if len(content) > 5_000_000:
            raise ValueError("Một tệp dữ liệu vượt 5 MB.")
        obj = json.loads(content)
        if not isinstance(obj, dict) or not isinstance(obj.get("data"), dict):
            raise ValueError("Cần JSON có cấu trúc data.docs từ Cổng Pháp luật.")
        rows = obj["data"].get("docs")
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Danh sách data.docs không hợp lệ.")
        if any(not isinstance(row.get("docGUId"), str) or not row["docGUId"].strip() for row in rows):
            raise ValueError("Có văn bản thiếu mã docGUId.")
        docs.extend(rows)
        if len(docs) > 10000:
            raise ValueError("Tối đa 10.000 kết quả nguồn mỗi lượt nhập.")
    if not docs:
        raise ValueError("Dữ liệu không có văn bản.")
    return docs

def imported_page_loader(docs):
    # Phân trang cục bộ, giữ thứ tự các trang/tệp mà người dùng cung cấp.
    return lambda page: (docs[page * 10:page * 10 + 10], len(docs))
