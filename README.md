# Juice Shop 电商自动化回归测试

[![GitHub Actions](https://github.com/MA123171/juice-shop-test/actions/workflows/regression.yml/badge.svg)](https://github.com/MA123171/juice-shop-test/actions/workflows/regression.yml)

个人测试开发项目，使用 Python、pytest、Requests 和 Selenium 验证本地 Docker 部署的 OWASP Juice Shop 20.2.0。覆盖登录、商品搜索和购物车共 **27 条参数化展开后的回归用例**。重点检查同一业务操作在浏览器和服务端的结果是否一致。

| 业务 | API | UI | 代表场景 |
|---|---:|---:|---|
| 登录 | 3 | 4 | 正确与错误凭证、未注册邮箱、必填项禁用 |
| 商品搜索 | 4 | 3 | 混合大小写、搜索框切换、清除旧结果 |
| 购物车 | 9 | 4 | 限购边界、异常恢复、多商品隔离、刷新与重新登录 |
| 合计 | 16 | 11 | [完整测试用例清单](docs/测试用例清单.md) |

## 三条代表用例

- [多商品删除](tests/test_api.py)　先加入橙汁与苹果汁，按购物车记录 ID 删除苹果汁。再按商品 ID 对照完整数量字典，检查橙汁未受影响且没有额外商品行。
- [限购与恢复](tests/test_api.py)　普通账号购买 Apple Juice (1000ml) 时，分别验证 5 → 6 件被拒并保留 5 件，以及 1 → 6 件被拒后仍能修改到 4 件。
- [页面与接口交叉验证](tests/test_ui.py)　通过浏览器加购并修改数量，刷新后读取页面，再用独立的接口会话查询同一账号的购物车。测试覆盖刷新和重新登录，不涉及服务器重启。

**探索记录**　搜索短词 Orange 时，页面展示两种商品，接口返回一种。[复现步骤与截图](docs/搜索结果差异.md) 记录了观察和待确认的匹配规则。该差异独立于 27 条回归用例。

## 本地运行

准备 Python 3.12+、Docker、Edge 或 Chrome。以下命令适用于 PowerShell。在仓库根目录创建虚拟环境并安装依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

新环境首次启动以下测试容器。已有同名容器时执行 `docker start juice-shop-qa` 即可。访问 http://127.0.0.1:3000 确认商品页已加载。

```powershell
docker run -d --name juice-shop-qa -p 127.0.0.1:3000:3000 bkimminich/juice-shop@sha256:73c53fbf442e8337b3ea3d98c7e8550308854701ebdfce4cc39768f36b75430e
```

默认使用 Edge。设置环境变量可切换到 Chrome 无头模式。Selenium 首次运行可能需要联网下载浏览器驱动。

```powershell
$env:JUICE_BROWSER = "chrome"
$env:JUICE_HEADLESS = "1"
$env:NO_PROXY = "localhost,127.0.0.1"
python -m pytest -v --alluredir=allure-results --clean-alluredir
```

单独执行接口、页面或指定用例可使用以下命令。

```powershell
python -m pytest -m api -v
python -m pytest -m ui -v
python -m pytest tests/test_ui.py::test_quantity_after_refresh -v
```

查看可视化报告需额外安装 Java 和 Allure CLI 2，执行 `allure serve allure-results`。上述清理参数会清空指定的旧结果目录。设置 `JUICE_HEADLESS=0` 和 `JUICE_PAUSE_SECONDS=5` 可在页面用例结束前停留 5 秒。

## 测试设计

| 文件 | 职责 |
|---|---|
| [api_client.py](api_client.py) | 复用 Session、处理 Token、查询商品和清理购物车 |
| [conftest.py](conftest.py) | fixture 管理独立账号和浏览器，准备或执行阶段失败时附加页面截图 |
| [pages.py](pages.py) | Page Object 封装定位、弹窗处理、显式等待与点击重试 |
| [data/login_cases.json](data/login_cases.json) | 登录参数化输入与预期状态码，均为测试数据 |
| [config.py](config.py) | 测试地址、超时、商品与限购配置 |

仅用于自建或获授权的环境。相关用例使用随机虚拟账号，结束时清理购物车，虚拟账号会保留在本地服务中。默认按英文界面和内置商品数据验证。

## 持续集成

[回归工作流](.github/workflows/regression.yml) 在推送到 main、提交 Pull Request 或手动运行时触发。Ubuntu 运行器使用独立的 Docker 容器和无头 Chrome，无需个人账号或仓库密钥。

运行器等待商品接口就绪后执行 pytest。打开 Actions 对应运行查看汇总，下载 regression-results 获取 JUnit XML 与 Allure 原始结果，保留 7 天。解压后在包含 allure-results 的目录运行 `allure serve allure-results`。
