import hashlib
import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from api import DOCUMENT_TYPES, SOURCE_URL, collect
from word_export import export_word
from import_results import parse_results, imported_page_loader

st.set_page_config(page_title="Tra cứu văn bản pháp luật", page_icon="⚖️", layout="wide")
MAX_RECORDS = 1000

# Giữ tương thích với UID trong đường dẫn của phiên bản trước.
# Đây là mã truy cập bí mật, không phải tên người dùng hay xác thực danh tính.
uid = st.query_params.get("uid", "")
if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", uid):
    uid = secrets.token_urlsafe(32)
    st.query_params["uid"] = uid
owner = hashlib.sha256(uid.encode("utf-8")).hexdigest()

def config():
    try:
        return (str(st.secrets["SUPABASE_URL"]).rstrip("/"),
                str(st.secrets["SUPABASE_SERVICE_ROLE_KEY"]))
    except (KeyError, FileNotFoundError):
        return None
    except Exception as exc:
        # Streamlit báo lỗi riêng khi chưa tạo file Secrets.
        if exc.__class__.__name__ == "StreamlitSecretNotFoundError":
            return None
        raise

DB = config()

def db_request(method, params, body=None):
    import requests
    url, key = DB
    response = requests.request(
        method, url + "/rest/v1/vbqppl_workspaces", params=params, json=body,
        headers={"apikey": key, "Authorization": "Bearer " + key,
                 "Accept": "application/json", "Content-Type": "application/json",
                 "Prefer": "return=representation"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()

def load_workspace():
    if not DB:
        return {"name": "", "records": []}, None
    rows = db_request("GET", {"owner_hash": "eq." + owner, "select": "state,revision"})
    if not rows:
        return {"name": "", "records": []}, None
    return rows[0]["state"], rows[0]["revision"]

def save_workspace(state):
    """Không ghi đè khi cùng mã đang sử dụng ở hai tab."""
    if DB:
        rev = st.session_state.revision
        if rev is None:
            rows = db_request("POST", {}, {"owner_hash": owner, "state": state, "revision": 1})
        else:
            rows = db_request("PATCH", {"owner_hash": "eq." + owner, "revision": "eq." + str(rev)},
                              {"state": state, "revision": rev + 1})
        if not rows:
            raise RuntimeError("Dữ liệu đã thay đổi ở tab khác. Hãy tải lại trang trước khi tiếp tục.")
        st.session_state.revision = rows[0]["revision"]
    st.session_state.workspace = state

def try_save(name, rows):
    try:
        save_workspace({"name": name.strip(), "records": rows})
        return True
    except Exception:
        st.error("Không lưu được dữ liệu. Kiểm tra Supabase hoặc tải lại trang nếu đang dùng nhiều tab.")
        return False

st.title("Tra cứu văn bản pháp luật")
st.caption("Cổng Pháp luật quốc gia · Lập danh mục văn bản kiểm tra")
if st.session_state.get("owner") != owner:
    try:
        state, revision = load_workspace()
    except Exception:
        st.error("Không tải được dữ liệu Supabase. Kiểm tra Secrets và bảng cơ sở dữ liệu rồi tải lại trang.")
        st.stop()
    for key in ("person_name", "record_editor", "last_search", "flash"):
        st.session_state.pop(key, None)
    st.session_state.owner = owner
    st.session_state.workspace = state
    st.session_state.revision = revision
    st.session_state.editor_version = 0

if st.session_state.pop("flash", False):
    st.success("Đã lưu thay đổi danh sách.")

if DB:
    st.caption("Lưu tiến độ riêng trên Supabase. Hãy lưu dấu trang đường dẫn cá nhân đang mở và không chia sẻ đường dẫn có uid.")
else:
    st.warning("Chưa cấu hình Supabase: dữ liệu chỉ giữ trong phiên hiện tại, có thể mất khi tải lại hoặc tắt trang.")

user_name = st.text_input("Tên người sử dụng", value=st.session_state.workspace["name"],
                          key="person_name", placeholder="Nhập tên của bạn")

st.subheader("Điều kiện tra cứu")
mode = st.radio("Nguồn kết quả", ["Nhập kết quả từ Cổng Pháp luật", "Tra cứu API trực tiếp"],
                horizontal=True, help="Dùng nhập kết quả nếu nguồn từ chối kết nối API từ máy chủ.")
manual = mode == "Nhập kết quả từ Cổng Pháp luật"
if manual:
    st.info("Tìm trên Cổng Pháp luật bằng bộ lọc của trang. Sau đó dán nội dung Response JSON đã nhận được hoặc tải các tệp JSON kết quả lên đây. Không dán Cookie, Authorization hoặc request headers.")
    st.link_button("Mở Cổng Pháp luật", SOURCE_URL)
    pasted = st.text_area("Dán Response JSON (một trang kết quả)", height=130)
    uploaded = st.file_uploader("Hoặc tải tệp JSON (có thể nhiều trang, đúng thứ tự)", type=["json"], accept_multiple_files=True)
with st.form("search_form"):
    keyword = st.text_input("Từ khóa", placeholder="Nội dung, cơ quan ban hành hoặc địa phương",
                            help="Ở chế độ nhập JSON, hãy tìm từ khóa trên Cổng Pháp luật trước; ô này chỉ để ghi nhận.")
    left, right = st.columns(2)
    with left:
        types = st.multiselect("Loại văn bản", DOCUMENT_TYPES,
                               placeholder="Không chọn = tất cả")
    with right:
        status = st.selectbox("Tình trạng hiệu lực", ["Đang có hiệu lực", "Tất cả văn bản"])
    left, right = st.columns(2)
    with left:
        from_date = st.date_input("Ban hành từ ngày", value=None, format="DD/MM/YYYY")
    with right:
        to_date = st.date_input("Ban hành đến ngày", value=None, format="DD/MM/YYYY")
    left, right = st.columns(2)
    with left:
        quantity = st.number_input("Số lượng văn bản mới cần lấy", min_value=1,
                                   max_value=200, value=10, step=1)
    with right:
        group = st.radio("Đưa kết quả vào mục Word", ["Bộ / Trung ương", "Địa phương"],
                         horizontal=True,
                         help="Chỉ phân nhóm trong Word; không lọc cơ quan hay địa phương trên API.")
    submitted = st.form_submit_button("Nhập kết quả" if manual else "Bắt đầu tra cứu", type="primary")

st.link_button("Mở nguồn tra cứu chính thức", SOURCE_URL)
st.caption("Loại văn bản được nhận diện từ tên hoặc trường loại nếu có. Với JSON, từ khóa do người dùng tìm trên nguồn, app không xác minh lại nội dung tìm kiếm.")

if submitted:
    records = st.session_state.workspace["records"]
    if not user_name.strip():
        st.error("Vui lòng nhập tên người sử dụng.")
    elif not keyword.strip() and not manual:
        st.error("Vui lòng nhập từ khóa tìm kiếm.")
    elif from_date and to_date and from_date > to_date:
        st.error("Ngày bắt đầu không được lớn hơn ngày kết thúc.")
    elif len(records) + quantity > MAX_RECORDS:
        st.error(f"Danh sách giới hạn {MAX_RECORDS} văn bản. Hãy xóa bớt hoặc giảm số lượng.")
    else:
        page_loader = None
        if manual:
            try:
                if pasted.strip() and uploaded:
                    raise ValueError("Chỉ chọn một cách nhập: dán JSON hoặc tải tệp.")
                docs = parse_results([pasted] if pasted.strip() else [f.getvalue() for f in uploaded])
                page_loader = imported_page_loader(docs)
            except (ValueError, UnicodeError) as exc:
                st.error(f"Không đọc được dữ liệu JSON: {exc}")
        if not manual or page_loader is not None:
            tick = st.progress(0, text="Đang đọc kết quả..." if manual else "Đang kết nối Cổng Pháp luật...")
            def update(n, pages):
                tick.progress(min(n / int(quantity), 1.0),
                              text=f"Đã tìm {n}/{quantity} văn bản mới · {pages} trang")
            new_docs, stats = collect(
                keyword.strip(), int(quantity), group, types, status == "Đang có hiệu lực",
                from_date, to_date, existing_ids=[r["id"] for r in records], progress=update,
                page_loader=page_loader, max_pages=1000 if manual else 100,
            )
            tick.empty()
            if try_save(user_name, records + new_docs):
                st.session_state.editor_version += 1
                st.session_state.last_search = (len(new_docs), int(quantity), stats)
            else:
                st.warning("Kết quả mới chưa được thêm vào danh sách vì chưa lưu thành công.")

if "last_search" in st.session_state:
    n, target, stats = st.session_state.last_search
    msg = f"Đã lấy {n}/{target} văn bản mới. {stats['reason']} Đã đọc {stats['pages']} trang."
    (st.success if n == target else st.warning)(msg)
    if stats["duplicates"]:
        st.caption(f"Bỏ qua {stats['duplicates']} lượt kết quả trùng mã docGUId.")
    if stats["unknown_types"]:
        st.caption(f"Bỏ qua {stats['unknown_types']} văn bản không nhận diện được loại.")
    if stats["error"]:
        if "403" in stats["error"]:
            st.error("Cổng Pháp luật từ chối truy cập API (403). Chuyển sang Nhập kết quả từ Cổng Pháp luật, hoặc liên hệ đơn vị quản lý nguồn để được cấp quyền API chính thức.")
        else:
            st.error("API không phản hồi đúng hoặc bị từ chối. Kiểm tra kết nối máy chủ; không có dữ liệu giả.")
        st.code(stats["error"], language=None)

st.divider()
st.subheader("Danh sách văn bản đã lấy")

records = st.session_state.workspace["records"]
if not records:
    st.info("Chưa có văn bản. Nhập từ khóa và bắt đầu tra cứu.")
    st.stop()

st.metric("Tổng số văn bản đã lấy", len(records))
st.caption("Văn bản mới tự được tích chọn để xuất. Có thể sửa nhóm, cơ quan ban hành hoặc trích yếu nếu cần; bấm Lưu thay đổi trước khi tìm tiếp. Cơ quan ban hành không có trong phản hồi API mẫu nên để trống.")
columns = ["selected", "group", "agency", "number", "issue_date", "type", "status", "summary", "id"]
frame = pd.DataFrame(records, columns=columns)
edited = st.data_editor(
    frame, key=f"record_editor_{owner[:16]}_{st.session_state.editor_version}",
    hide_index=True, use_container_width=True, num_rows="fixed",
    disabled=["id", "number", "issue_date", "type", "status"],
    column_config={
        "id": None,
        "selected": st.column_config.CheckboxColumn("Xuất Word"),
        "group": st.column_config.SelectboxColumn("Nhóm", options=["Bộ / Trung ương", "Địa phương"], required=True),
        "agency": st.column_config.TextColumn("Cơ quan ban hành"),
        "number": st.column_config.TextColumn("Số văn bản"),
        "issue_date": st.column_config.TextColumn("Ngày ban hành"),
        "type": st.column_config.TextColumn("Loại (nhận diện)"),
        "status": st.column_config.TextColumn("Hiệu lực (nguồn)"),
        "summary": st.column_config.TextColumn("Trích yếu / tên văn bản", width="large"),
    },
)
updated = edited.fillna("").to_dict("records")
selected = [r for r in updated if r["selected"] is True or r["selected"] == True]
st.write(f"Đang chọn {len(selected)} văn bản để xuất Word.")

a, b = st.columns(2)
with a:
    if st.button("Lưu thay đổi danh sách"):
        if try_save(user_name, updated):
            st.session_state.editor_version += 1
            st.session_state.flash = True
            st.rerun()
with b:
    with st.popover("Xóa văn bản bỏ chọn"):
        st.write("Các văn bản không tích chọn sẽ bị xóa khỏi danh sách và có thể được lấy lại ở lần tìm kiếm sau.")
        if st.button("Xác nhận xóa", disabled=len(selected) == len(updated)):
            if try_save(user_name, selected):
                st.session_state.editor_version += 1
                st.session_state.flash = True
                st.rerun()

st.subheader("Xuất danh mục Word")
today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
a, b = st.columns(2)
with a:
    month = st.number_input("Tháng kiểm tra", 1, 12, today.month)
with b:
    year = st.number_input("Năm kiểm tra", 1900, 2100, today.year)

if selected:
    try:
        word = export_word(selected, int(month), int(year))
        st.download_button("Tải danh mục Word", data=word,
                           file_name=f"Danh_muc_van_ban_{int(month):02d}_{int(year)}.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           type="primary")
    except Exception:
        st.error("Không tạo được Word. Kiểm tra file template.docx đã được tải cùng mã nguồn.")
else:
    st.info("Tích chọn ít nhất một văn bản để xuất Word.")
