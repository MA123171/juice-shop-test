"""接口请求的小助手：复用连接，统一地址和超时。"""

from urllib.parse import urlsplit

import allure
import requests

from config import BASE_URL, REQUEST_TIMEOUT


class ApiClient:
    def __init__(self):
        # Session 会复用连接，还能保存公共请求头。
        self.session = requests.Session()
        # 本机 Docker 请求直接走回环地址，避免系统代理转发测试数据。
        if urlsplit(BASE_URL).hostname in {"localhost", "127.0.0.1", "::1"}:
            self.session.trust_env = False

    def request(self, method, path, **kwargs):
        with allure.step(f"接口请求：{method} {path}"):
            # 返回原始 Response，让测试自己断言，包括预期的 400/401。
            return self.session.request(
                method, f"{BASE_URL}{path}", timeout=REQUEST_TIMEOUT, **kwargs
            )

    def register(self, email, password):
        return self.request("POST", "/api/Users", json={
            "email": email, "password": password, "passwordRepeat": password
        })

    def login(self, email, password):
        return self.request("POST", "/rest/user/login", json={
            "email": email, "password": password
        })

    def set_token(self, token):
        self.session.headers["Authorization"] = f"Bearer {token}"

    def search(self, keyword):
        return self.request("GET", "/rest/products/search", params={"q": keyword})

    def product_id_for(self, name):
        response = self.search(name)
        assert response.status_code == 200
        matches = [p for p in response.json()["data"] if p["name"] == name]
        assert len(matches) == 1, f"没有找到唯一的目标商品：{name}"
        return matches[0]["id"]

    def basket_quantities(self, basket_id):
        """按商品 ID 查询数量，避免依赖列表顺序，也不掩盖重复商品行。"""
        response = self.get_basket(basket_id)
        assert response.status_code == 200
        products = response.json()["data"]["Products"]
        quantities = {p["id"]: p["BasketItem"]["quantity"] for p in products}
        assert len(quantities) == len(products), "购物车出现重复商品行"
        return quantities

    def get_basket(self, basket_id):
        return self.request("GET", f"/rest/basket/{basket_id}")

    def add_item(self, basket_id, product_id, quantity=1):
        return self.request("POST", "/api/BasketItems", json={
            "BasketId": basket_id, "ProductId": product_id, "quantity": quantity
        })

    def update_item(self, item_id, quantity):
        return self.request("PUT", f"/api/BasketItems/{item_id}", json={
            "quantity": quantity
        })

    def delete_item(self, item_id):
        return self.request("DELETE", f"/api/BasketItems/{item_id}")

    def clear_basket(self, basket_id):
        response = self.get_basket(basket_id)
        assert response.status_code == 200, "清理前读取购物车失败"
        for product in response.json()["data"]["Products"]:
            item_id = product["BasketItem"]["id"]
            result = self.delete_item(item_id)
            assert result.status_code == 200, f"清理购物车条目 {item_id} 失败"
        remaining = self.get_basket(basket_id)
        assert remaining.status_code == 200
        assert remaining.json()["data"]["Products"] == [], "购物车清理不完整"

    def close(self):
        self.session.close()
