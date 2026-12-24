
import streamlit as st
import streamlit.components.v1 as components
import uuid
import json
from datetime import date

st.set_page_config(
    page_title="Tra cứu văn bản pháp luật",
    page_icon="⚖️",
    layout="wide"
)

# Tạo mã sử dụng riêng cho mỗi trình duyệt
token = st.query_params.get("uid")

if not token:
    token = str(uuid.uuid4())
    st.query_params["uid"] = token

st.title("⚖️ HỆ THỐNG TRA CỨU VĂN BẢN PHÁP LUẬT")
st.caption("Tra cứu, quản lý danh mục và xuất văn bản kiểm tra")

st.divider()

# Danh mục 26 loại văn bản theo danh sách đã chốt
DOCUMENT_TYPES = [
    "Hiến pháp",
    "Bộ luật",
    "Luật",
    "Pháp lệnh",
    "Nghị định",
    "Thông tư",
    "Thông tư liên tịch",
    "Quyết định",
    "Lệnh",
    "Nghị quyết",
    "Nghị quyết liên tịch",
    "Văn bản hợp nhất",
    "Văn bản hành chính liên quan",
    "Bản dịch văn bản",
    "Chỉ thị",
    "Văn bản hệ thống hóa",
    "Chưa xác định",
    "Công văn",
    "Quy định",
    "Sắc luật",
    "Thông báo",
    "Công ước",
    "Văn bản khác",
    "Văn bản liên quan",
    "Thông tư liên bộ",
    "Sắc lệnh"
]

# 1. Thông tin người sử dụng
st.subheader("1. Thông tin người sử dụng")

user_name = st.text_input(
    "Tên người sử dụng",
    placeholder="Nhập tên của bạn"
)

st.divider()

# 2. Tiêu chí tìm kiếm
st.subheader("2. Tiêu chí tra cứu")

keyword = st.text_input(
    "Từ khóa tìm kiếm",
    placeholder="Nhập nội dung hoặc cơ quan ban hành..."
)

col1, col2 = st.columns(2)

with col1:
    document_type = st.selectbox(
        "Loại văn bản",
        ["Tất cả loại văn bản"] + DOCUMENT_TYPES
    )

with col2:
    status_filter = st.selectbox(
        "Tình trạng hiệu lực",
        [
            "Đang có hiệu lực",
            "Tất cả văn bản"
        ]
    )

# Thời gian ban hành
st.markdown("**Thời gian ban hành**")

date_col1, date_col2 = st.columns(2)

with date_col1:
    from_date = st.date_input(
        "Từ ngày",
        value=None,
        format="DD/MM/YYYY"
    )

with date_col2:
    to_date = st.date_input(
        "Đến ngày",
        value=None,
        format="DD/MM/YYYY"
    )

# Số lượng văn bản cấp Bộ và đường dẫn nguồn
col1, col2 = st.columns(2)

with col1:
    central_count = st.number_input(
        "Số lượng văn bản cấp Bộ cần lấy",
        min_value=0,
        value=10,
        step=1
    )

with col2:
    st.markdown("**Nguồn tra cứu**")
    st.write("Cổng thông tin pháp luật Việt Nam")
    st.link_button(
        "Mở trang tra cứu văn bản",
        "https://phapluat.gov.vn/danh-sach-van-ban-qppl"
    )

st.divider()

# 3. Địa phương
st.subheader("3. Phân bổ số lượng văn bản địa phương")

if "localities" not in st.session_state:
    st.session_state.localities = [
        {"province": "", "quantity": 5}
    ]

for i, item in enumerate(st.session_state.localities):
    c1, c2, c3 = st.columns([5, 2, 1])

    with c1:
        item["province"] = st.text_input(
            f"Tỉnh/thành phố {i+1}",
            value=item["province"],
            key=f"province_{i}"
        )

    with c2:
        item["quantity"] = st.number_input(
            f"Số lượng {i+1}",
            min_value=0,
            value=int(item["quantity"]),
            key=f"quantity_{i}"
        )

    with c3:
        st.write("")
        st.write("")
        if st.button("Xóa", key=f"delete_{i}"):
            st.session_state.localities.pop(i)
            st.rerun()

if st.button("＋ Thêm địa phương"):
    st.session_state.localities.append(
        {"province": "", "quantity": 5}
    )
    st.rerun()

st.divider()

# 4. Thực hiện tra cứu
st.subheader("4. Thực hiện tra cứu")

if st.button("🔎 BẮT ĐẦU TRA CỨU", type="primary"):

    if not user_name.strip():
        st.error("Vui lòng nhập tên người sử dụng.")

    elif not keyword.strip():
        st.error("Vui lòng nhập từ khóa tìm kiếm.")

    elif from_date and to_date and from_date > to_date:
        st.error("Ngày bắt đầu không được lớn hơn ngày kết thúc.")

    else:
        # Chuẩn hóa danh sách địa phương
        localities_clean = [
            {
                "province": item["province"].strip(),
                "quantity": int(item["quantity"])
            }
            for item in st.session_state.localities
            if item["province"].strip()
        ]

        st.session_state.search_request = {
            "user_name": user_name.strip(),
            "user_token": token,
            "keyword": keyword.strip(),

            "document_type": (
                None
                if document_type == "Tất cả loại văn bản"
                else document_type
            ),

            "status_filter": status_filter,

            "from_date": (
                from_date.isoformat()
                if from_date else None
            ),

            "to_date": (
                to_date.isoformat()
                if to_date else None
            ),

            "central_count": int(central_count),
            "localities": localities_clean
        }

        st.success("Đã ghi nhận tiêu chí tra cứu.")

st.divider()

# 5. Hiển thị điều kiện đã chọn
st.subheader("5. Điều kiện tra cứu đã ghi nhận")

if "search_request" in st.session_state:

    request = st.session_state.search_request

    st.write("**Người sử dụng:**", request["user_name"])
    st.write("**Từ khóa:**", request["keyword"])

    st.write(
        "**Loại văn bản:**",
        request["document_type"] or "Tất cả loại văn bản"
    )

    st.write(
        "**Tình trạng hiệu lực:**",
        request["status_filter"]
    )

    st.write(
        "**Thời gian ban hành:**",
        f"{request['from_date'] or 'Không giới hạn'}"
        f" đến {request['to_date'] or 'Không giới hạn'}"
    )

    st.write(
        "**Số lượng văn bản cấp Bộ:**",
        request["central_count"]
    )

    st.write("**Địa phương:**")

    if request["localities"]:
        st.dataframe(
            request["localities"],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.write("Chưa khai báo địa phương.")

    with st.expander("Xem dữ liệu kỹ thuật"):
        st.json(request)

else:
    st.info("Chưa có điều kiện tra cứu được ghi nhận.")

st.divider()

# 6. Danh sách văn bản
st.subheader("6. Danh sách văn bản đã chọn")

st.info(
    "Danh sách văn bản, chức năng tự động lấy dữ liệu, "
    "đánh dấu văn bản và xuất Word sẽ được tích hợp "
    "ở bước kết nối nguồn dữ liệu."
)

st.caption("Phiên bản đang xây dựng.")
