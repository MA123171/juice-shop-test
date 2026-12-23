"""pytest 公共准备/清理，以及失败时自动截图。"""

import os
import re
import time
from pathlib import Path
from uuid import uuid4

import allure
import pytest
import selenium
from selenium import webdriver
from selenium.webdriver.edge.service import Service

from api_client import ApiClient
from config import HEADLESS, PAUSE_SECONDS, PRODUCT_NAME
from pages import BasketPage, LoginPage, ShopPage

ROOT = Path(__file__).resolve().parent


@pytest.fixture
def api():
    client = ApiClient()
    yield client
    client.close()


@pytest.fixture
def account(api):
    # 每条相关测试使用不同的虚拟账号，避免注册冲突和共享购物车。
    data = {"email": f"qa-{uuid4().hex}@example.test", "password": "Example123!"}
    with allure.step("通过接口注册本条测试的虚拟账号"):
        response = api.register(data["email"], data["password"])
        assert response.status_code == 201, "测试账号注册失败"
    return data


@pytest.fixture
def logged_in(api, account):
    with allure.step("接口登录并提取 Token、购物车 ID"):
        response = api.login(account["email"], account["password"])
        assert response.status_code == 200, "测试准备阶段登录失败"
        auth = response.json()["authentication"]
        api.set_token(auth["token"])
        context = {"basket_id": auth["bid"]}
    # yield 前是准备，yield 后是在测试结束时清理（失败也会执行）。
    yield context
    with allure.step("清空本条测试的购物车"):
        api.clear_basket(context["basket_id"])


@pytest.fixture
def product_id(api):
    return api.product_id_for(PRODUCT_NAME)


def create_browser():
    name = os.getenv("JUICE_BROWSER", "edge").lower()
    if name not in {"chrome", "edge"}:
        raise ValueError("JUICE_BROWSER 必须是 edge 或 chrome")
    options = webdriver.ChromeOptions() if name == "chrome" else webdriver.EdgeOptions()
    options.add_argument("--lang=en-US")
    if HEADLESS:
        options.add_argument("--headless=new")
    if name == "chrome":
        return webdriver.Chrome(options=options)

    # Windows 下兼容 Selenium Manager 的安装位置。
    manager = (Path(selenium.__file__).parent / "webdriver" / "common"
               / "windows" / "selenium-manager.exe")
    if os.name == "nt" and manager.is_file():
        os.environ.setdefault("SE_MANAGER_PATH", str(manager))

    driver_path = os.getenv("JUICE_EDGE_DRIVER")
    service = Service(executable_path=driver_path) if driver_path else Service()
    return webdriver.Edge(options=options, service=service)


@pytest.fixture
def driver():
    browser = create_browser()
    try:
        browser.set_window_size(1440, 1000)
        yield browser
    finally:
        try:
            # 仅用于人工演示停留；判断页面加载使用显式等待。
            if not HEADLESS and PAUSE_SECONDS > 0:
                time.sleep(PAUSE_SECONDS)
        finally:
            browser.quit()


@pytest.fixture
def ui_cart(driver, account, logged_in):
    page = LoginPage(driver)
    page.login(account["email"], account["password"])
    page.wait_for_login()
    shop = ShopPage(driver)
    shop.open(PRODUCT_NAME)
    shop.add_product()
    basket = BasketPage(driver)
    basket.open()
    basket.wait_for_quantity(1)
    return basket


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    # pytest 每个阶段生成报告时调用这个钩子。
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.when != "teardown" and "driver" in item.funcargs:
        browser = item.funcargs["driver"]
        artifact_dir = ROOT / "artifacts"
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", item.nodeid)[:150]
        path = artifact_dir / f"{safe_name}-{uuid4().hex[:8]}.png"
        try:
            artifact_dir.mkdir(exist_ok=True)
            if not browser.save_screenshot(str(path)):
                raise OSError("截图文件写入失败")
            allure.attach.file(str(path), name="失败时的页面",
                               attachment_type=allure.attachment_type.PNG)
        except Exception as error:
            # 截图失败不能覆盖原测试错误；附加说明即可。
            allure.attach(str(error), name="截图失败原因",
                          attachment_type=allure.attachment_type.TEXT)
