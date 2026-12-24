"""Kết nối Cổng Pháp luật quốc gia; giữ nguyên thứ tự API."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
import time
import unicodedata
import re

API_URL = "https://phapluat.gov.vn/api/legal-documents"
SOURCE_URL = "https://phapluat.gov.vn/danh-sach-van-ban-qppl"
DOCUMENT_TYPES = [
    "Hiến pháp", "Bộ luật", "Luật", "Pháp lệnh", "Nghị định",
    "Thông tư", "Thông tư liên tịch", "Quyết định", "Lệnh",
    "Nghị quyết", "Nghị quyết liên tịch", "Văn bản hợp nhất",
    "Văn bản hành chính liên quan", "Bản dịch văn bản", "Chỉ thị",
    "Văn bản hệ thống hóa", "Chưa xác định", "Công văn", "Quy định",
    "Sắc luật", "Thông báo", "Công ước", "Văn bản khác",
    "Văn bản liên quan", "Thông tư liên bộ", "Sắc lệnh",
]
HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Origin": "https://phapluat.gov.vn",
    "Referer": SOURCE_URL,
    "User-Agent": "Mozilla/5.0",
}

def normal(text):
    text = unicodedata.normalize("NFC", str(text or ""))
    return " ".join(text.casefold().split())

def parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value.date() if isinstance(value, datetime) else value
    for fmt, size in [("%Y-%m-%d", 10), ("%d/%m/%Y", 10)]:
        try:
            return datetime.strptime(str(value)[:size], fmt).date()
        except ValueError:
            pass
    return None

def api_date(value):
    return value.strftime("%d/%m/%Y") if value else ""

def fetch_page(keyword, from_date, to_date, page_index, session):
    payload = {
        "keywords": keyword, "isSearchExact": 0,
        "issueDateFrom": api_date(from_date), "issueDateTo": api_date(to_date),
        "docGroupIds": [], "docTypeIds": [], "effectStatusIds": [],
        "fieldIds": [], "languageId": 1, "organIds": [],
        "pageIndex": page_index, "provinceIds": [],
        "qtdcListFilter": "all", "qtdcListScope": "all", "rowAmount": 10,
        "searchByDate": "issueDate", "searchOptions": 1, "signerIds": [],
        "sortBy": "issueDate", "sortOrder": "desc", "wardIds": [],
    }
    response = session.post(API_URL, json=payload, headers=HEADERS, timeout=(8, 20))
    response.raise_for_status()
    body = response.json()
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict) or not isinstance(data.get("docs"), list):
        raise ValueError("API không trả về data.docs như mẫu đã kiểm tra.")
    return data["docs"], data.get("rowCount")

def infer_type(doc):
    # Mã docTypeId trong dữ liệu mẫu bằng 0; nhận diện từ đầu tên.
    # Không suy diễn các loại chung 'Văn bản khác', 'Chưa xác định'.
    for field in ("docTypeName", "documentTypeName"):
        value = normal(doc.get(field))
        for t in DOCUMENT_TYPES:
            if value == normal(t):
                return t
    title = normal(doc.get("docName") or doc.get("docNameClear"))
    for t in sorted(DOCUMENT_TYPES, key=len, reverse=True):
        if t in {"Văn bản khác", "Chưa xác định"}:
            continue
        if re.match(r"^" + re.escape(normal(t)) + r"(?=$|[\s:,.\-–(])", title):
            return t
    return None

def is_effective(doc, today):
    # Ưu tiên trạng thái nguồn, nhưng loại trường hợp ngày hiệu lực còn ở tương lai.
    status = normal(doc.get("effectStatusName"))
    code = str(doc.get("effectStatusCode") or "").upper()
    if status not in {"còn hiệu lực", "đang có hiệu lực"} and code != "CHL":
        return False
    if status and status not in {"còn hiệu lực", "đang có hiệu lực"}:
        return False
    if code and code != "CHL":
        return False
    start, end = parse_date(doc.get("effectDate")), parse_date(doc.get("expireDate"))
    if doc.get("effectDate") and start is None:
        return False
    if doc.get("expireDate") and end is None:
        return False
    return not ((start and start > today) or (end and end <= today))

def to_record(doc, group):
    issued = parse_date(doc.get("issueDate"))
    title = str(doc.get("docName") or doc.get("docNameClear") or "").strip()
    # Dữ liệu mẫu không có cơ quan ban hành; không tự suy đoán.
    summary = str(doc.get("docSummary") or "").strip()
    return {
        "id": str(doc["docGUId"]).strip(),
        "group": group,
        "agency": "",
        "number": str(doc.get("docIdentity") or ""),
        "issue_date": issued.isoformat() if issued else "",
        "summary": summary or title,
        "type": infer_type(doc) or "",
        "status": str(doc.get("effectStatusName") or doc.get("effectStatusCode") or ""),
        "selected": True,
    }

def collect(keyword, quantity, group, document_types, only_effective,
            from_date=None, to_date=None, existing_ids=(), progress=None,
            max_pages=100, max_seconds=55, page_loader=None, today=None):
    """Trả về (danh sách mới, thống kê), dừng khi đủ hoặc chạm giới hạn.
    page_loader là điểm tiêm dữ liệu cho kiểm thử, không dùng khi chạy thật.
    """
    today = today or datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    known = set(existing_ids)
    found, seen_pages = [], set()
    stats = {"pages": 0, "scanned": 0, "duplicates": 0, "unknown_types": 0,
             "reason": "Đã hết kết quả", "error": ""}
    start = time.monotonic()
    if not 1 <= quantity <= 200:
        raise ValueError("Số lượng cần lấy phải từ 1 đến 200.")
    if from_date and to_date and from_date > to_date:
        raise ValueError("Khoảng ngày không hợp lệ.")
    session = None
    try:
        if page_loader is None:
            import requests
            session = requests.Session()
        for page in range(max_pages):
            if time.monotonic() - start > max_seconds:
                stats["reason"] = "Đạt giới hạn thời gian; hãy tìm với bộ lọc hẹp hơn."
                break
            try:
                docs, total = (page_loader(page) if page_loader else
                               fetch_page(keyword, from_date, to_date, page, session))
            except Exception as exc:
                stats["reason"] = "Lỗi kết nối hoặc đọc API."
                stats["error"] = str(exc)[:400]
                break
            stats["pages"] += 1
            if not docs:
                break
            signature = tuple(str(d.get("docGUId") or "") for d in docs if isinstance(d, dict))
            if signature in seen_pages:
                stats["reason"] = "API lặp lại trang; đã dừng để tránh lấy trùng."
                break
            seen_pages.add(signature)
            for d in docs:
                if not isinstance(d, dict):
                    continue
                stats["scanned"] += 1
                doc_id = str(d.get("docGUId") or "").strip()
                if not doc_id:
                    continue
                if doc_id in known:
                    stats["duplicates"] += 1
                    continue
                issued = parse_date(d.get("issueDate"))
                if (from_date or to_date) and not issued:
                    continue
                if from_date and issued < from_date:
                    continue
                if to_date and issued > to_date:
                    continue
                if only_effective and not is_effective(d, today):
                    continue
                kind = infer_type(d)
                if document_types and kind not in document_types:
                    if kind is None:
                        stats["unknown_types"] += 1
                    continue
                if not (d.get("docName") or d.get("docNameClear") or d.get("docSummary")):
                    continue
                found.append(to_record(d, group))
                known.add(doc_id)
                if len(found) >= quantity:
                    stats["reason"] = "Đã đủ số lượng yêu cầu."
                    break
            if progress:
                progress(len(found), stats["pages"])
            if len(found) >= quantity:
                break
            try:
                total = int(total)
            except (TypeError, ValueError):
                total = None
            if total is not None and (page + 1) * 10 >= total:
                break
            if page_loader is None:
                time.sleep(0.2)
        else:
            stats["reason"] = "Đạt giới hạn số trang; hãy tìm với bộ lọc hẹp hơn."
    finally:
        if session:
            session.close()
    return found, stats
