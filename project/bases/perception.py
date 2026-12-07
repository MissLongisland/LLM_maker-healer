import os
import base64
from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.support.ui import WebDriverWait
from bs4 import BeautifulSoup

class BrowserManager:
    def __init__(self, browse='e', headless=True):
        if browse in ('c', 'chrome'):
            options = ChromeOptions()
            if headless:
                options.add_argument("--headless")
                options.add_argument("--window-size=1920,1080")
            self.driver = webdriver.Chrome(options=options)
        elif browse in ('e', 'edge'):
            options = EdgeOptions()
            if headless:
                options.add_argument("--headless")
                options.add_argument("--window-size=1920,1080")
            self.driver = webdriver.Edge(options=options)
        else:
            raise Exception('不支持该浏览器')

    def get_pageinfo(self, url, screenshot_path, max_dom_len=3000):

        img_dir = os.path.dirname(screenshot_path)
        if img_dir:
            os.makedirs(img_dir, exist_ok=True)

        try:
            # 访问URL并等待页面加载完成
            self.driver.get(url)
            WebDriverWait(self.driver, 10).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )

            # 截图并转为Base64
            self.driver.save_screenshot(screenshot_path)
            with open(screenshot_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")

            html = self.driver.page_source
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "svg", "path", "noscript", "canvas"]):
                tag.decompose()
            
            # 按指定长度截断DOM
            clean_dom = str(soup)[:max_dom_len]
            
            return img_b64, clean_dom
            
        except Exception as e:
            return None, None
        finally:
            self.quit()

    def quit(self):
        try:
            self.driver.quit()
        except:
            pass