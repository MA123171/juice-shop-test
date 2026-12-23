"""登录、搜索与购物车页面回归测试。"""

from uuid import uuid4

import allure
import pytest

from config import PRODUCT_LIMIT, PRODUCT_NAME, SECOND_PRODUCT
from pages import LoginPage, ShopPage

pytestmark = pytest.mark.ui


@allure.feature("真实业务页面测试")
@allure.story("登录")
@pytest.mark.parametrize("valid_password", [True, False], ids=["success", "wrong_password"])
def test_login(driver, account, valid_password):
    page = LoginPage(driver)
    password = account["password"] if valid_password else "WrongPassword123!"
    page.login(account["email"], password)
    if valid_password:
        page.wait_for_login()
        assert page.has_token(), "正确登录后应该存在 Token"
    else:
        message = page.error_text()
        assert "invalid email or password" in message.lower() or "无效" in message, message
        assert not page.has_token(), "错误密码不应建立登录状态"


@allure.feature("真实业务页面测试")
@allure.story("商品搜索")
@allure.title("搜索结果页面展示匹配的商品")
def test_search_results(driver):
    page = ShopPage(driver)
    page.open("Apple Juice")
    names = page.product_names()
    assert PRODUCT_NAME in names
    assert all("apple juice" in name.lower() for name in names)


@allure.feature("真实业务页面测试")
@allure.story("购物车")
@allure.title("商品数量从 1 加到 2，再减回 1")
def test_quantity_increase_and_decrease(ui_cart):
    ui_cart.increase()
    ui_cart.wait_for_quantity(2)
    assert ui_cart.quantity() == 2
    ui_cart.decrease()
    ui_cart.wait_for_quantity(1)
    assert ui_cart.quantity() == 1


@allure.feature("真实业务页面测试")
@allure.story("购物车")
@allure.title("加到 5 后再点击加号，提示限购且数量保持 5")
def test_quantity_limit(ui_cart, api, logged_in, product_id):
    for expected in range(2, PRODUCT_LIMIT + 1):
        ui_cart.increase()
        ui_cart.wait_for_quantity(expected)
    # 等“已加入购物车”的旧提示消失，再检查本次限购提示。
    ui_cart.wait_for_old_notice_to_close()
    ui_cart.increase()
    notice = ui_cart.notice_text()
    assert (f"only up to {PRODUCT_LIMIT} items" in notice.lower()
            or f"最多订购{PRODUCT_LIMIT}件" in notice.replace(" ", "")), notice
    assert ui_cart.quantity() == PRODUCT_LIMIT
    assert api.basket_quantities(logged_in["basket_id"]) == {product_id: PRODUCT_LIMIT}


@allure.feature("真实业务页面测试")
@allure.story("登录")
@allure.title("登录必填项校验 [{param_id}]")
@pytest.mark.parametrize("email,password", [
    ("", "Example123!"),
    ("qa@example.test", ""),
], ids=["empty_email", "empty_password"])
def test_required_fields(driver, email, password):
    page = LoginPage(driver)
    page.fill(email, password)
    assert not page.login_enabled(), "缺失必填项时登录按钮应禁用"
    assert not page.has_token()


@allure.feature("真实业务页面测试")
@allure.story("商品搜索")
@allure.title("从苹果汁结果切换到橙汁，移除旧结果")
def test_toolbar_search(driver):
    shop = ShopPage(driver)
    shop.open(PRODUCT_NAME)
    assert PRODUCT_NAME in shop.product_names()
    # Orange 短词还会命中其他卡片，详见 docs/搜索结果差异.md。
    shop.search_in_toolbar("Orange Juice")
    shop.wait_for_product(SECOND_PRODUCT)
    names = shop.product_names()
    assert PRODUCT_NAME not in names
    assert all("orange juice" in name.lower() for name in names)


@allure.feature("真实业务页面测试")
@allure.story("商品搜索")
@allure.title("无匹配结果时显示空状态并清除之前的商品")
def test_empty_search(driver):
    shop = ShopPage(driver)
    shop.open(PRODUCT_NAME)
    assert PRODUCT_NAME in shop.product_names()
    shop.search_in_toolbar("notfound" + uuid4().hex[:12])
    shop.wait_for_empty_results()
    assert shop.visible_names() == []


@allure.feature("真实业务页面测试")
@allure.story("购物车")
@allure.title("页面增加数量后刷新，界面与接口均为 2 件")
def test_quantity_after_refresh(ui_cart, api, logged_in, product_id):
    ui_cart.increase()
    ui_cart.wait_for_quantity(2)
    ui_cart.refresh()
    ui_cart.wait_for_quantity(2)
    assert ui_cart.quantity() == 2
    assert api.basket_quantities(logged_in["basket_id"]) == {product_id: 2}


@allure.feature("真实业务页面测试")
@allure.story("购物车")
@allure.title("页面删除唯一商品，确认服务端购物车为空")
def test_remove_from_cart(ui_cart, api, logged_in, product_id):
    bid = logged_in["basket_id"]
    assert api.basket_quantities(bid) == {product_id: 1}
    ui_cart.remove_product()
    assert api.basket_quantities(bid) == {}
