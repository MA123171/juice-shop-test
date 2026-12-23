"""集中保存地址、超时时间和演示选项。"""

import os

BASE_URL = os.getenv("JUICE_BASE_URL", "http://127.0.0.1:3000").rstrip("/")
REQUEST_TIMEOUT = 10
WAIT_TIMEOUT = 12
PRODUCT_NAME = "Apple Juice (1000ml)"
SECOND_PRODUCT = "Orange Juice (1000ml)"
PRODUCT_LIMIT = 5
HEADLESS = os.getenv("JUICE_HEADLESS", "0") == "1"
PAUSE_SECONDS = float(os.getenv("JUICE_PAUSE_SECONDS", "0"))
