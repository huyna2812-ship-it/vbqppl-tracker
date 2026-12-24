
import streamlit as st
import streamlit.components.v1 as components
import uuid
import json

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

# Thông tin người sử dụng
st.subheader("1. Thông tin người sử dụng")

user_name = st.text_input(
    "Tên người sử dụng",
    placeholder="Nhập tên của bạn"
)

st.divider()

# Tiêu chí tìm kiếm
st.subheader("2. Tiêu chí tra cứu")

keyword = st.text_input(
    "Từ khóa tìm kiếm",
    placeholder="Nhập từ khóa văn bản cần tra cứu..."
)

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

# Địa phương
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

# Thực hiện tra cứu
st.subheader("4. Thực hiện tra cứu")

if st.button("🔎 BẮT ĐẦU TRA CỨU", type="primary"):
    if not user_name.strip():
        st.error("Vui lòng nhập tên người sử dụng.")
    elif not keyword.strip():
        st.error("Vui lòng nhập từ khóa tìm kiếm.")
    else:
        st.session_state.search_request = {
            "user_name": user_name,
            "user_token": token,
            "keyword": keyword,
            "central_count": central_count,
            "localities": st.session_state.localities
        }

        st.success("Đã ghi nhận tiêu chí tra cứu.")
        st.json(st.session_state.search_request)

        st.info(
            "Phần kết nối dữ liệu và tự động lấy văn bản "
            "sẽ được tích hợp ở bước tiếp theo."
        )

st.divider()

# Danh sách văn bản
st.subheader("5. Danh sách văn bản đã chọn")

st.info(
    "Danh sách văn bản, chức năng đánh dấu và xuất Word "
    "sẽ được bổ sung sau khi hoàn thiện kết nối nguồn dữ liệu."
)

st.caption("Phiên bản đang xây dựng.")
