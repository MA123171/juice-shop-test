"""登录、商品搜索与购物车接口回归测试。"""

import json
from pathlib import Path
from uuid import uuid4

import allure
import pytest

from api_client import ApiClient
from config import PRODUCT_LIMIT, PRODUCT_NAME, SECOND_PRODUCT

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "login_cases.json"
with DATA_PATH.open(encoding="utf-8") as file:
    LOGIN_CASES = json.load(file)

pytestmark = pytest.mark.api


@allure.feature("真实业务接口测试")
@allure.story("登录")
@pytest.mark.parametrize("case", LOGIN_CASES, ids=[c["name"] for c in LOGIN_CASES])
def test_login(api, account, case):
    email = account["email"] if case["registered"] else f"absent-{uuid4().hex}@example.test"
    response = api.login(email, case["password"])
    assert response.status_code == case["status"]
    if case["status"] == 200:
        auth = response.json()["authentication"]
        assert isinstance(auth["token"], str) and auth["token"]
        assert auth["umail"] == email
        assert isinstance(auth["bid"], int)
    else:
        assert "authentication" not in response.text


@allure.feature("真实业务接口测试")
@allure.story("商品搜索")
@allure.title("按关键词搜索并核对目标商品 [{param_id}]")
@pytest.mark.parametrize("keyword,expected", [
    ("Apple Juice", PRODUCT_NAME),
    ("aPpLe JuIcE", PRODUCT_NAME),
    ("Orange Juice", SECOND_PRODUCT),
], ids=["apple", "mixed_case", "orange"])
def test_search_found(api, keyword, expected):
    response = api.search(keyword)
    assert response.status_code == 200
    products = response.json()["data"]
    assert products, "搜索结果不应为空"
    assert any(p["name"] == expected for p in products)
    assert all(keyword.lower() in p["name"].lower() for p in products)


@allure.feature("真实业务接口测试")
@allure.story("商品搜索")
@allure.title("不存在的商品关键字返回空列表")
def test_search_not_found(api):
    response = api.search(f"no-such-product-{uuid4().hex}")
    assert response.status_code == 200
    assert response.json()["data"] == []


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("添加商品后，重新查询购物车验证数量")
def test_add_item(api, logged_in, product_id):
    bid = logged_in["basket_id"]
    response = api.add_item(bid, product_id, 1)
    assert response.status_code == 200
    assert response.json()["data"]["quantity"] == 1
    basket = api.get_basket(bid)
    assert basket.status_code == 200
    products = basket.json()["data"]["Products"]
    assert len(products) == 1
    assert products[0]["id"] == product_id
    assert products[0]["BasketItem"]["quantity"] == 1


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("数量为 5 成功，改为 6 被拒绝且数量仍为 5")
def test_update_quantity_limit(api, logged_in, product_id):
    bid = logged_in["basket_id"]
    added = api.add_item(bid, product_id)
    assert added.status_code == 200
    item_id = added.json()["data"]["id"]
    updated = api.update_item(item_id, PRODUCT_LIMIT)
    assert updated.status_code == 200
    assert updated.json()["data"]["quantity"] == PRODUCT_LIMIT
    rejected = api.update_item(item_id, PRODUCT_LIMIT + 1)
    assert rejected.status_code == 400
    assert f"only up to {PRODUCT_LIMIT} items" in rejected.json()["error"]
    assert api.basket_quantities(bid) == {product_id: PRODUCT_LIMIT}


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("删除商品后重新查询，购物车为空")
def test_delete_item(api, logged_in, product_id):
    bid = logged_in["basket_id"]
    added = api.add_item(bid, product_id)
    assert added.status_code == 200
    item_id = added.json()["data"]["id"]
    deleted = api.delete_item(item_id)
    assert deleted.status_code == 200
    basket = api.get_basket(bid)
    assert basket.status_code == 200
    assert basket.json()["data"]["Products"] == []


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("验证商品数量从4件减少到2件")
def test_decrease_quantity(api, logged_in, product_id):

    bid = logged_in["basket_id"]

    with allure.step("添加商品到购物车"):
        added = api.add_item(bid, product_id)
        assert added.status_code == 200
        item_id = added.json()["data"]["id"]

    with allure.step("将商品数量修改为4"):
        updated = api.update_item(item_id, 4)
        assert updated.status_code == 200
        assert updated.json()["data"]["quantity"] == 4

    with allure.step("将商品数量减少到2"):
        updated = api.update_item(item_id, 2)
        assert updated.status_code == 200
        assert updated.json()["data"]["quantity"] == 2

    with allure.step("重新查询购物车，验证数据一致性"):
        assert api.basket_quantities(bid) == {product_id: 2}


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("新账号首次查询时购物车为空")
def test_new_basket_empty(api, logged_in):
    assert api.basket_quantities(logged_in["basket_id"]) == {}


@pytest.fixture
def two_products(api, logged_in, product_id):
    bid = logged_in["basket_id"]
    orange_id = api.product_id_for(SECOND_PRODUCT)
    with allure.step("先加橙汁，再加苹果汁，验证两个不同的商品行"):
        orange = api.add_item(bid, orange_id)
        assert orange.status_code == 200
        apple = api.add_item(bid, product_id)
        assert apple.status_code == 200
        assert api.basket_quantities(bid) == {orange_id: 1, product_id: 1}
    return apple.json()["data"]["id"], orange_id


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("修改苹果汁数量，不改变橙汁数量")
def test_update_one_of_two(api, logged_in, two_products, product_id):
    apple_item, orange_id = two_products
    updated = api.update_item(apple_item, 3)
    assert updated.status_code == 200
    assert api.basket_quantities(logged_in["basket_id"]) == {product_id: 3, orange_id: 1}


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("删除苹果汁后只保留原有橙汁")
def test_delete_one_of_two(api, logged_in, two_products):
    apple_item, orange_id = two_products
    assert api.delete_item(apple_item).status_code == 200
    assert api.basket_quantities(logged_in["basket_id"]) == {orange_id: 1}


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("超限被拒绝后可恢复为合法数量")
def test_recover_after_limit(api, logged_in, product_id):
    bid = logged_in["basket_id"]
    added = api.add_item(bid, product_id)
    assert added.status_code == 200
    item_id = added.json()["data"]["id"]
    assert api.update_item(item_id, PRODUCT_LIMIT + 1).status_code == 400
    assert api.basket_quantities(bid) == {product_id: 1}
    assert api.update_item(item_id, PRODUCT_LIMIT - 1).status_code == 200
    assert api.basket_quantities(bid) == {product_id: PRODUCT_LIMIT - 1}


@allure.feature("真实业务接口测试")
@allure.story("购物车")
@allure.title("新会话重新登录同一账号后保留原购物车")
def test_basket_after_relogin(api, account, logged_in, product_id):
    bid = logged_in["basket_id"]
    assert api.add_item(bid, product_id).status_code == 200
    other = ApiClient()
    try:
        response = other.login(account["email"], account["password"])
        assert response.status_code == 200
        auth = response.json()["authentication"]
        assert auth["bid"] == bid
        other.set_token(auth["token"])
        assert other.basket_quantities(bid) == {product_id: 1}
    finally:
        other.close()
