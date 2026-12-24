
import re
import shutil
import threading
import time
from urllib.parse import urlsplit

import streamlit as st

URL = "https://phapluat.gov.vn/danh-sach-van-ban-qppl"
HOST = "phapluat.gov.vn"
BLOCK_CODES = {401, 403, 429}

st.set_page_config(
    page_title="Kiểm tra Playwright",
    page_icon="🔎",
    layout="wide"
)

st.title("KIỂM TRA KẾT NỐI PLAYWRIGHT")
st.caption("Kiểm tra khả năng tra cứu qua giao diện Cổng Pháp luật")


@st.cache_resource
def get_guard():
    return {
        "lock": threading.Lock(),
        "last": 0.0
    }


def visible(locator):
    return [
        locator.nth(i)
        for i in range(min(locator.count(), 40))
        if locator.nth(i).is_visible()
    ]


def check_blocked(page, blocked):
    if blocked:
        return f"Nguồn từ chối truy cập: HTTP {blocked[0]}."

    if urlsplit(page.url).hostname != HOST:
        return "Trang chuyển sang tên miền khác. Đã dừng."

    title = page.title().lower()
    content = page.locator("body").inner_text(
        timeout=5000
    ).lower()

    indicators = [
        "403 forbidden",
        "access denied",
        "verify you are human",
        "checking your browser",
        "too many requests",
        "just a moment",
        "truy cập bị từ chối",
        "xác minh bạn là con người"
    ]

    if any(
        word in title or word in content
        for word in indicators
    ):
        return "Website đang hạn chế truy cập hoặc yêu cầu xác minh."

    if visible(
        page.locator(
            "iframe[src*='captcha'], "
            "iframe[src*='challenge']"
        )
    ):
        return "Website yêu cầu CAPTCHA. Đã dừng."

    return None


def run_test(keyword):

    from playwright.sync_api import sync_playwright

    chromium_path = (
        shutil.which("chromium")
        or shutil.which("chromium-browser")
        or shutil.which("google-chrome")
    )

    if not chromium_path:
        st.error(
            "Không tìm thấy Chromium. "
            "Kiểm tra file packages.txt."
        )
        return

    blocked = []

    with sync_playwright() as p:

        browser = p.chromium.launch(
            executable_path=chromium_path,
            headless=True,
            timeout=20000
        )

        try:
            page = browser.new_page(
                viewport={
                    "width": 1440,
                    "height": 1000
                },
                locale="vi-VN"
            )

            def on_response(response):
                if (
                    urlsplit(response.url).hostname == HOST
                    and response.status in BLOCK_CODES
                    and response.request.resource_type
                    in {"document", "xhr", "fetch"}
                ):
                    blocked.append(response.status)

            page.on("response", on_response)

            st.info("Đang mở Cổng Pháp luật...")

            response = page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=25000
            )

            if response:
                st.write(
                    "HTTP Status:",
                    response.status
                )

                if response.status in BLOCK_CODES:
                    st.error("Nguồn từ chối truy cập. Đã dừng.")
                    return

            page.wait_for_timeout(2500)

            error = check_blocked(page, blocked)

            if error:
                st.error(error)
                return

            st.success("Đã mở được website.")
            st.write("Tiêu đề trang:", page.title())

            before = page.locator("body").inner_text(
                timeout=8000
            )

            inputs = visible(
                page.locator(
                    "input:not([type=hidden]), textarea"
                )
            )

            search_inputs = []

            for item in inputs:

                labels = " ".join(
                    item.get_attribute(key) or ""
                    for key in (
                        "placeholder",
                        "aria-label",
                        "name"
                    )
                ).lower()

                if any(
                    word in labels
                    for word in (
                        "tìm kiếm",
                        "từ khóa",
                        "keyword",
                        "search"
                    )
                ):
                    if item.is_editable():
                        search_inputs.append(item)

            buttons = visible(
                page.get_by_role(
                    "button",
                    name=re.compile(
                        r"^\s*(tìm kiếm|tra cứu)\s*$",
                        re.I
                    )
                )
            )

            if (
                len(search_inputs) != 1
                or len(buttons) != 1
            ):
                st.warning(
                    "Đã mở được trang nhưng chưa xác định "
                    "chính xác ô tìm kiếm hoặc nút tìm kiếm."
                )

                st.image(
                    page.screenshot(),
                    caption="Giao diện website hiện tại"
                )

                return

            search_inputs[0].fill(keyword)

            st.success("Đã nhập từ khóa: " + keyword)

            buttons[0].click(timeout=7000)

            page.wait_for_timeout(4000)

            error = check_blocked(page, blocked)

            if error:
                st.error(error)
                return

            after = page.locator("body").inner_text(
                timeout=8000
            )

            st.subheader("Kết quả kiểm tra")

            pattern = re.compile(
                r"(?:luật|nghị định|thông tư|quyết định|"
                r"nghị quyết|chỉ thị|pháp lệnh)"
                r".{0,50}(?:\d+\s*/|số\s+\d+)",
                re.I
            )

            before_lines = {
                line.strip()
                for line in before.splitlines()
            }

            results = [
                line.strip()
                for line in after.splitlines()
                if pattern.search(line)
                and line.strip() not in before_lines
            ]

            if results:
                st.success(
                    "Đã tìm thấy nội dung văn bản mới. "
                    "Cần đối chiếu kết quả thực tế."
                )

                for item in results[:5]:
                    st.write(item)

            else:
                st.warning(
                    "Chưa xác nhận được văn bản mới "
                    "sau khi tìm kiếm."
                )

            st.image(
                page.screenshot(),
                caption="Giao diện sau khi tìm kiếm"
            )

        finally:
            browser.close()


keyword = st.text_input(
    "Nhập từ khóa tìm kiếm",
    value="Ngân hàng",
    max_chars=100
)

if st.button(
    "CHẠY THỬ PLAYWRIGHT",
    type="primary"
):
    if not keyword.strip():

        st.warning("Vui lòng nhập từ khóa.")

    else:

        guard = get_guard()

        if not guard["lock"].acquire(blocking=False):

            st.warning("Đang có lượt kiểm tra khác.")

        else:

            try:

                if time.monotonic() - guard["last"] < 30:

                    st.warning(
                        "Vui lòng chờ 30 giây giữa các lần thử."
                    )

                else:

                    guard["last"] = time.monotonic()

                    with st.spinner("Đang chạy thử..."):

                        try:
                            run_test(keyword.strip())

                        except Exception as e:
                            st.error(
                                "Lỗi kiểm tra: "
                                + type(e).__name__
                            )

                            st.info(
                                "Xem log Streamlit để kiểm tra."
                            )

            finally:

                guard["lock"].release()

st.caption(
    "Bản thử nghiệm kết nối, chưa tích hợp xuất Word."
)
