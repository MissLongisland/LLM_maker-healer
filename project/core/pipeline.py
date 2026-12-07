import os
from bases.perception import BrowserManager
from ai_core.llm_client import LLMClient
from ai_core.runner import TestRunner

class Pipeline:
    def __init__(self, config):
        self.config = config
        self.browser = BrowserManager(browse=config.browser)
        self.ai = LLMClient(vision_model=config.vision_model, code_model=config.code_model)
        self.runner = TestRunner(code_model=config.code_model)

    def run(self):
        #获取截图和 DOM
        img_b64, dom_text = self.browser.get_pageinfo(self.config.target_url,self.config.img_path,self.config.max_len)
        if not dom_text:
            print("[Error] 获取 DOM 失败")
            return False
        print("[Info] 感知层成功，拿到 DOM 和截图")
        # print(dom_text)#看一眼dom（调试）
        test_point = self.ai.analyze_page(img_b64, dom_text)
        if not test_point:
            print("[Error] AI 分析测试点失败，返回了 None")
            return False
        print(f"[Info] 分析层成功，拿到测试点: {test_point.name}")

        code = self.ai.generate_script(test_point, self.config.target_url)
        if not code:
            print("[Error] AI 生成代码失败，正则未提取到代码")
            return False
        print("[Info] 生成层成功，提取到代码字符串")



        out_dir = os.path.dirname(self.config.output_file)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(self.config.output_file, "w", encoding="utf-8") as f:
            f.write(code)

        # 执行与自愈
        success = self.runner.run_and_heal(self.config.output_file, self.config.target_url)
        return success