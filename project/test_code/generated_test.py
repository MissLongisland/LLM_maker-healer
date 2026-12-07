from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import sys

driver = None
try:
    driver = webdriver.Edge()
    driver.get("https://www.sogou.com")

    search_box = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "query"))
    )
    search_box.send_keys("自动化测试")
    search_box.submit()

    WebDriverWait(driver, 10).until(
        EC.url_contains("https://www.sogou.com/web")
    )

    assert "自动化测试" in driver.title, "页面标题不包含'自动化测试'"

    print("[PASS] 测试通过")
except Exception as e:
    if driver:
        driver.save_screenshot("img/failure_snapshot.png")
        with open("img/failure_snapshot.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
    print(f"[FAIL] 测试失败: {e}")
    sys.exit(1)
finally:
    if driver:
        driver.quit()