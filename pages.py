"""页面对象：保存定位和操作，测试文件负责判断对错。"""

from urllib.parse import quote, unquote_plus

import allure
from selenium.common.exceptions import ElementClickInterceptedException, StaleElementReferenceException
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import BASE_URL, PRODUCT_NAME, WAIT_TIMEOUT


class BasePage:
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, WAIT_TIMEOUT, ignored_exceptions=(StaleElementReferenceException,))

    def dismiss_overlays(self):
        # Juice Shop 的欢迎提示、Cookie 提示可能挡住按钮。
        for selector in (
            "button[aria-label='Close Welcome Banner']",
            "button[aria-label='Dismiss']",
            "button.cc-dismiss",
        ):
            for button in self.driver.find_elements(By.CSS_SELECTOR, selector):
                if button.is_displayed():
                    self.driver.execute_script("arguments[0].click()", button)
                    self.wait.until(EC.invisibility_of_element_located(
                        (By.CSS_SELECTOR, selector)
                    ))


class LoginPage(BasePage):
    EMAIL = (By.ID, "email")
    PASSWORD = (By.ID, "password")
    LOGIN_BUTTON = (By.ID, "loginButton")
    ERROR = (By.CSS_SELECTOR, ".error")

    def open(self):
        self.driver.get(f"{BASE_URL}/#/login")
        self.wait.until(EC.visibility_of_element_located(self.EMAIL))
        self.dismiss_overlays()

    def fill(self, email, password):
        self.open()
        self.driver.find_element(*self.EMAIL).send_keys(email)
        self.driver.find_element(*self.PASSWORD).send_keys(password)

    def login_enabled(self):
        return self.driver.find_element(*self.LOGIN_BUTTON).is_enabled()

    def login(self, email, password):
        with allure.step("页面输入账号和密码，点击登录"):
            self.fill(email, password)
            try:
                self.wait.until(EC.element_to_be_clickable(self.LOGIN_BUTTON)).click()
            except ElementClickInterceptedException:
                self.dismiss_overlays()
                self.wait.until(EC.element_to_be_clickable(self.LOGIN_BUTTON)).click()

    def wait_for_login(self):
        self.wait.until(lambda driver: driver.execute_script(
            "return !!localStorage.getItem('token')"
        ))
        self.wait.until(EC.visibility_of_element_located(
            (By.CSS_SELECTOR, 'button[aria-label="Show the shopping cart"]')
        ))

    def has_token(self):
        # 只返回有/没有，不把 Token 输出到报告。
        return bool(self.driver.execute_script(
            "return localStorage.getItem('token')"
        ))

    def error_text(self):
        element = self.wait.until(EC.visibility_of_element_located(self.ERROR))
        self.wait.until(lambda driver: element.text.strip())
        return element.text.strip()


class ShopPage(BasePage):
    NAMES = (By.CSS_SELECTOR, "app-product .name")
    EMPTY = (By.CSS_SELECTOR, ".noResultText")

    def search_in_toolbar(self, keyword):
        with allure.step(f"在搜索框输入 {keyword} 并回车"):
            toggle = (By.CSS_SELECTOR, "#searchQuery button.search-toggle")
            self.wait.until(EC.element_to_be_clickable(toggle)).click()
            field = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "#searchQuery input")))
            field.clear()
            field.send_keys(keyword, Keys.ENTER)
            self.wait.until(lambda driver: f"q={keyword}" in unquote_plus(driver.current_url))

    def wait_for_product(self, name):
        self.wait.until(lambda driver: name in self.visible_names())

    def wait_for_empty_results(self):
        self.wait.until(EC.visibility_of_element_located(self.EMPTY))
        self.wait.until(EC.invisibility_of_element_located(self.NAMES))

    def visible_names(self):
        return [e.text.strip() for e in self.driver.find_elements(*self.NAMES) if e.is_displayed()]

    def open(self, keyword=""):
        # 通过网站的搜索路由打开结果页；此用例检查搜索结果展示。
        self.driver.get(f"{BASE_URL}/#/search?q={quote(keyword)}")
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "app-product")))
        self.dismiss_overlays()

    def product_names(self):
        return self.wait.until(lambda driver: self.visible_names())

    def add_product(self, name=PRODUCT_NAME):
        with allure.step(f"页面将 {name} 加入购物车"):
            card_xpath = (
                "//app-product[.//div[contains(@class, 'name') "
                f"and normalize-space(.)='{name}']]"
            )
            locator = (By.XPATH, card_xpath + "//button[contains(@class, 'btn-basket')]")
            self.wait.until(EC.element_to_be_clickable(locator)).click()
            badge = (By.CSS_SELECTOR,
                     'button[aria-label="Show the shopping cart"] .fa-layers-counter')
            self.wait.until(lambda driver: driver.find_element(*badge).text.strip() == "1")


class BasketPage(BasePage):
    ROW = (By.XPATH,
           "//mat-row[.//mat-cell[contains(@class, 'mat-column-product') "
           f"and normalize-space(.)='{PRODUCT_NAME}']]")
    QUANTITY = (By.CSS_SELECTOR, "mat-cell.mat-column-quantity span.cell-initial-font")
    PLUS = (By.XPATH, ".//button[.//*[local-name()='svg' and @data-icon='plus-square']]")
    MINUS = (By.XPATH, ".//button[.//*[local-name()='svg' and @data-icon='minus-square']]")
    NOTICE = (By.CSS_SELECTOR, "mat-snack-bar-container")

    def open(self):
        self.driver.get(f"{BASE_URL}/#/basket")
        self.wait.until(EC.visibility_of_element_located(self.ROW))

    def quantity(self):
        row = self.driver.find_element(*self.ROW)
        return int(row.find_element(*self.QUANTITY).text.strip())

    def wait_for_quantity(self, expected):
        # 每次重新定位，避免页面更新后继续使用已经失效的旧元素。
        self.wait.until(lambda driver: self.quantity() == expected)

    def refresh(self):
        self.driver.refresh()
        self.wait.until(EC.visibility_of_element_located(self.ROW))

    def remove_product(self):
        with allure.step("删除购物车中的苹果汁，等待目标行消失"):
            row = self.wait.until(EC.visibility_of_element_located(self.ROW))
            row.find_element(By.XPATH, ".//button[.//*[@data-icon='trash-alt']]").click()
            self.wait.until(EC.invisibility_of_element_located(self.ROW))

    def increase(self):
        with allure.step("点击购物车数量加号"):
            row = self.driver.find_element(*self.ROW)
            self.wait.until(EC.element_to_be_clickable(row.find_element(*self.PLUS))).click()

    def decrease(self):
        with allure.step("点击购物车数量减号"):
            row = self.driver.find_element(*self.ROW)
            self.wait.until(EC.element_to_be_clickable(row.find_element(*self.MINUS))).click()

    def wait_for_old_notice_to_close(self):
        self.wait.until(EC.invisibility_of_element_located(self.NOTICE))

    def notice_text(self):
        self.wait.until(EC.visibility_of_element_located(self.NOTICE))
        self.wait.until(lambda driver: driver.find_element(*self.NOTICE).text.strip())
        return self.driver.find_element(*self.NOTICE).text.strip()
