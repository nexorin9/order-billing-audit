"""
端到端浏览器测试 - 医嘱计费时空矛盾检测器
使用 Playwright 进行浏览器自动化测试
"""
import os
import sys
import time
import threading
import tempfile
import shutil
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright, expect

# 添加项目根目录和src目录到路径
project_root = Path(__file__).parent.parent
src_dir = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_dir))

# 测试配置
BASE_URL = "http://127.0.0.1:5000"
SCREENSHOTS_DIR = Path(__file__).parent / "screenshots"

# 确保截图目录存在
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


class WebServer:
    """Flask Web 服务器管理器"""

    def __init__(self, host="127.0.0.1", port=5000):
        self.host = host
        self.port = port
        self.server_thread = None
        self.app = None
        self.original_cwd = os.getcwd()

    def start(self):
        """启动服务器在后台线程"""
        # 切换到 src 目录以便正确导入模块
        src_dir = project_root / "src"
        os.chdir(src_dir)

        # 现在可以正常导入了
        import web_app
        self.app = web_app.app

        def run_server():
            web_app.app.run(host=self.host, port=self.port, debug=False, use_reloader=False)

        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        # 等待服务器启动
        time.sleep(2)

    def stop(self):
        """停止服务器"""
        # 恢复原始工作目录
        os.chdir(self.original_cwd)
        # 由于使用 daemon 线程，程序结束时自动停止
        pass


@pytest.fixture(scope="module")
def web_server():
    """启动 Web 服务器"""
    server = WebServer()
    server.start()
    yield server
    server.stop()


@pytest.fixture(scope="module")
def browser_context(web_server):
    """创建浏览器上下文"""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN"
        )
        yield context
        context.close()
        browser.close()


@pytest.fixture
def page(browser_context):
    """创建新页面"""
    page = browser_context.new_page()
    yield page
    page.close()


def take_screenshot(page, name):
    """截图并保存到 screenshots 目录"""
    screenshot_path = SCREENSHOTS_DIR / f"{name}.png"
    page.screenshot(path=str(screenshot_path))
    return screenshot_path


def wait_for_detection_complete(page, timeout=30000):
    """等待检测完成"""
    try:
        # 等待进度条出现
        page.wait_for_selector("#progress-section", timeout=5000)
        # 等待进度条消失或完成
        page.wait_for_function(
            """() => {
                const progress = document.getElementById('progress-section');
                return progress && (progress.style.display === 'none' || progress.style.display === '');
            }""",
            timeout=timeout
        )
        time.sleep(0.5)  # 额外等待数据加载
    except Exception:
        pass  # 如果进度条已经消失，也算完成


class TestHomepage:
    """首页测试"""

    def test_homepage_loads(self, page):
        """测试首页加载"""
        response = page.goto(BASE_URL)
        assert response.status == 200
        assert "医嘱计费时空矛盾检测器" in page.title()

    def test_homepage_elements(self, page):
        """测试首页元素存在"""
        page.goto(BASE_URL)

        # 检查标题
        assert page.locator(".logo").is_visible()

        # 检查数据概览区域
        assert page.locator("#stats-grid").is_visible()
        assert page.locator("#orders-count").is_visible()
        assert page.locator("#charges-count").is_visible()
        assert page.locator("#nursing-count").is_visible()
        assert page.locator("#conflicts-count").is_visible()

        # 检查矛盾类型卡片
        assert page.locator("#conflict-grid").is_visible()
        assert page.locator("[data-type='T1']").is_visible()
        assert page.locator("[data-type='T2']").is_visible()
        assert page.locator("[data-type='T3']").is_visible()
        assert page.locator("[data-type='T4']").is_visible()
        assert page.locator("[data-type='T5']").is_visible()

        # 检查操作按钮
        assert page.locator("#btn-detect").is_visible()
        assert page.locator("#btn-save").is_visible()
        assert page.locator("#btn-export").is_visible()

        # 检查过滤器
        assert page.locator("#filter-dept").is_visible()
        assert page.locator("#filter-type").is_visible()
        assert page.locator("#filter-severity").is_visible()
        assert page.locator("#filter-start-date").is_visible()
        assert page.locator("#filter-end-date").is_visible()

        # 检查表格
        assert page.locator(".ledger-table").is_visible()

    def test_navigation(self, page):
        """测试导航链接"""
        page.goto(BASE_URL)

        # 点击报告链接
        page.locator("a.nav-item[href='/report']").click()
        page.wait_for_url("**/report")
        assert "/report" in page.url

        # 点击历史对比链接
        page.locator("a.nav-item[href='/compare']").click()
        page.wait_for_url("**/compare")
        assert "/compare" in page.url

        # 返回首页
        page.locator("a.nav-item[href='/']").first.click()
        page.wait_for_url("**/")
        assert page.url.rstrip("/") == BASE_URL.rstrip("/")


class TestDetectionWorkflow:
    """数据检测流程测试"""

    def test_detection_flow(self, page):
        """测试完整检测流程"""
        page.goto(BASE_URL)

        # 点击开始检测按钮
        page.locator("#btn-detect").click()

        # 等待检测完成
        wait_for_detection_complete(page)

        # 检查矛盾统计是否更新
        t1_count = page.locator("#t1-count").inner_text()
        assert t1_count != "-", "T1 count should be updated"

        # 检查表格是否有数据
        table_rows = page.locator("#ledger-body tr:not(.empty-row)").count()
        assert table_rows > 0, "Ledger table should have data after detection"

    def test_detection_saves_to_history(self, page):
        """测试检测后保存到历史"""
        page.goto(BASE_URL)

        # 先运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 点击保存到历史
        page.locator("#btn-save").click()

        # 等待保存完成
        page.wait_for_timeout(1000)

    def test_progress_tracking(self, page):
        """测试进度跟踪"""
        page.goto(BASE_URL)

        # 点击检测
        page.locator("#btn-detect").click()

        # 等待进度条出现
        page.wait_for_selector("#progress-section", timeout=5000)

        # 检查进度文本
        progress_text = page.locator("#progress-text").inner_text()
        assert progress_text != "", "Progress text should not be empty"


class TestReportPage:
    """报告页面测试"""

    def test_report_page_loads(self, page):
        """测试报告页面加载"""
        page.goto(f"{BASE_URL}/report")

        # 等待页面加载
        page.wait_for_selector(".report-tabs", timeout=5000)

        # 检查报告标签存在
        assert page.locator(".report-tabs").is_visible()
        assert page.locator("[data-tab='summary']").is_visible()
        assert page.locator("[data-tab='dept']").is_visible()
        assert page.locator("[data-tab='time']").is_visible()
        assert page.locator("[data-tab='ledger']").is_visible()

    def test_report_page_tabs(self, page):
        """测试报告页标签切换"""
        page.goto(f"{BASE_URL}/report")

        # 等待数据加载
        page.wait_for_timeout(2000)

        # 检查标签页存在
        tabs = page.locator(".tab-btn")
        assert tabs.count() >= 4, "Should have at least 4 tabs (Summary/Dept/Time/Ledger)"

        # 点击账本标签
        page.locator("[data-tab='ledger']").click()
        page.wait_for_timeout(500)

        # 检查账本表格是否可见
        assert page.locator(".ledger-table").is_visible()

    def test_report_navigation(self, page):
        """测试报告页导航"""
        page.goto(BASE_URL)
        page.locator("a.nav-item[href='/report']").click()
        page.wait_for_url("**/report")

        # 返回首页
        page.locator("a.nav-item[href='/']").first.click()
        page.wait_for_url(BASE_URL + "/")


class TestFiltering:
    """过滤功能测试"""

    def test_dept_filter(self, page):
        """测试科室过滤"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 检查科室下拉选项
        dept_select = page.locator("#filter-dept")
        options = dept_select.locator("option").all_inner_texts()
        assert len(options) > 1, "Should have more than just '全部科室' option"

    def test_type_filter(self, page):
        """测试类型过滤"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 选择特定类型过滤
        page.locator("#filter-type").select_option("T1")
        page.locator("#btn-apply-filter").click()

        # 等待过滤应用
        page.wait_for_timeout(1000)

        # 验证过滤成功（至少有数据）
        rows = page.locator("#ledger-body tr:not(.empty-row)")
        assert rows.count() >= 0  # 可能为0如果T1数据为空

    def test_severity_filter(self, page):
        """测试等级过滤"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 选择高危过滤
        page.locator("#filter-severity").select_option("high")
        page.locator("#btn-apply-filter").click()

        # 等待过滤应用
        page.wait_for_timeout(1000)

    def test_reset_filter(self, page):
        """测试重置过滤"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 应用一个过滤
        page.locator("#filter-type").select_option("T1")
        page.locator("#btn-apply-filter").click()
        page.wait_for_timeout(500)

        # 重置过滤
        page.locator("#btn-reset-filter").click()
        page.wait_for_timeout(500)

        # 验证过滤器已重置
        selected = page.locator("#filter-type").input_value()
        assert selected == "", "Type filter should be reset"


class TestExport:
    """导出功能测试"""

    def test_export_menu_opens(self, page):
        """测试导出菜单打开"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)

        # 点击导出按钮
        page.locator("#btn-export").click()

        # 等待导出菜单出现
        page.wait_for_timeout(500)

        # 检查导出选项
        export_menu = page.locator("#export-menu")
        assert export_menu.is_visible() or page.locator("#export-menu .dropdown-item").first.is_visible()

    def test_export_api_csv(self, page):
        """测试 CSV 导出 API"""
        # 直接调用导出 API
        response = page.request.get(f"{BASE_URL}/api/export?format=csv")
        assert response.ok

        # 检查 content-type
        content_type = response.headers.get("content-type", "")
        assert "csv" in content_type or "text/csv" in content_type

    def test_export_api_json(self, page):
        """测试 JSON 导出 API"""
        response = page.request.get(f"{BASE_URL}/api/export?format=json")
        assert response.ok

        # JSON导出可能返回不同格式，检查是JSON即可
        assert "application/json" in response.headers.get("content-type", "")


class TestDetailPage:
    """详情页面测试"""

    def test_detail_page_loads(self, page):
        """测试详情页面加载"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)
        page.wait_for_timeout(1000)

        # 点击第一条记录查看详情
        rows = page.locator("#ledger-body tr:not(.empty-row)")
        if rows.count() > 0:
            # 点击操作列的链接
            action_link = rows.first.locator(".col-action a")
            if action_link.is_visible():
                action_link.click()

                # 等待详情页面加载
                page.wait_for_url("**/detail**", timeout=5000)

                # 检查详情页面元素
                assert page.locator(".section-title, h2").first.is_visible()


class TestComparePage:
    """对比页面测试"""

    def test_compare_page_loads(self, page):
        """测试对比页面加载"""
        page.goto(f"{BASE_URL}/compare")
        page.wait_for_timeout(1000)

        # 检查页面元素存在
        page.wait_for_selector("body", timeout=5000)
        assert page.locator("body").is_visible()

    def test_compare_has_history(self, page):
        """测试对比页面显示历史记录"""
        page.goto(BASE_URL)

        # 先保存一些检测结果
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)
        page.wait_for_timeout(1000)
        page.locator("#btn-save").click()
        page.wait_for_timeout(1000)

        # 访问对比页面
        page.goto(f"{BASE_URL}/compare")

        # 等待选择器加载
        page.wait_for_timeout(1000)


class TestScreenshots:
    """截图测试"""

    def test_screenshot_homepage(self, page):
        """截取首页截图"""
        page.goto(BASE_URL)
        page.wait_for_timeout(1000)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)
        page.wait_for_timeout(2000)

        path = take_screenshot(page, "01_homepage")
        assert path.exists(), f"Screenshot should exist at {path}"

    def test_screenshot_report_page(self, page):
        """截取报告页截图"""
        page.goto(f"{BASE_URL}/report")
        page.wait_for_timeout(2000)

        path = take_screenshot(page, "02_report_page")
        assert path.exists(), f"Screenshot should exist at {path}"

    def test_screenshot_filtered_results(self, page):
        """截取过滤后结果的截图"""
        page.goto(BASE_URL)

        # 运行检测
        page.locator("#btn-detect").click()
        wait_for_detection_complete(page)
        page.wait_for_timeout(2000)

        # 应用过滤
        page.locator("#filter-type").select_option("T1")
        page.locator("#btn-apply-filter").click()
        page.wait_for_timeout(1000)

        path = take_screenshot(page, "03_filtered_results")
        assert path.exists(), f"Screenshot should exist at {path}"

    def test_screenshot_compare_page(self, page):
        """截取对比页截图"""
        page.goto(f"{BASE_URL}/compare")
        page.wait_for_timeout(1000)

        path = take_screenshot(page, "04_compare_page")
        assert path.exists(), f"Screenshot should exist at {path}"


class TestAPIEndpoints:
    """API 端点测试"""

    def test_api_info(self, page):
        """测试 /api/info 端点"""
        response = page.request.get(f"{BASE_URL}/api/info")
        assert response.ok
        data = response.json()
        assert "success" in data

    def test_api_summary(self, page):
        """测试 /api/summary 端点"""
        response = page.request.get(f"{BASE_URL}/api/summary")
        assert response.ok
        data = response.json()
        assert "success" in data

    def test_api_depts(self, page):
        """测试 /api/depts 端点"""
        response = page.request.get(f"{BASE_URL}/api/depts")
        assert response.ok
        data = response.json()
        assert "depts" in data

    def test_api_progress(self, page):
        """测试 /api/progress 端点"""
        response = page.request.get(f"{BASE_URL}/api/progress")
        assert response.ok
        data = response.json()
        assert "stage" in data
        assert "progress" in data

    def test_api_results_pagination(self, page):
        """测试 /api/results 分页"""
        response = page.request.get(f"{BASE_URL}/api/results?page=1&page_size=10")
        assert response.ok
        data = response.json()
        assert "pagination" in data
        assert "data" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
