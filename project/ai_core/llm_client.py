import re,os
import ollama
from pydantic import BaseModel


class TestPoint(BaseModel):
    name: str
    locator: str
    action: str
    expected: str


class LLMClient:
    def __init__(self, vision_model="minicpm-v:8b", code_model="qwen2.5-coder:7b"):
        self.vision_model = vision_model
        self.code_model = code_model
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.prompts_dir = os.path.join(current_dir, "..", "prompts")

    def _read_prompt(self, filename):
        path = os.path.join(self.prompts_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()


    def analyze_page(self, img_b64, dom):
        template = self._read_prompt("analyze.txt")
        

        prompt = template.replace("{DOM_STRUCTURE}", dom)
        
        try:
            response = ollama.chat(
                model=self.vision_model,
                messages=[{
                    "role": "user",
                    "content": prompt,
                    "images": [img_b64]
                }],
                format=TestPoint.model_json_schema(),
                options={"temperature": 0.1}
            )
            return TestPoint.model_validate_json(response['message']['content'])
        except Exception as e:
            print(f"[Error] 分析测试点失败: {e}")
            return None

    def generate_script(self, test_point: TestPoint, url):
        template = self._read_prompt("generate_script.txt")

        prompt = (template
                  .replace("{TEST_NAME}", test_point.name)
                  .replace("{LOCATOR}", test_point.locator)
                  .replace("{ACTION}", test_point.action)
                  .replace("{EXPECTED}", test_point.expected)
                  .replace("{TARGET_URL}", url)
                 )   
        try:
            response = ollama.chat(
                model=self.code_model,
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0.2}
            )
            
            content = response['message']['content']
            
            match = re.search(r'\s*```(?:python|py)?\s*\n?(.*?)\n?\s*```', content, re.DOTALL)
            if match:
                return match.group(1).strip()
            else:
                if "import" in content:
                    return content.strip()
                return None
                
        except Exception as e:
            print(f"[Error] 生成代码失败: {e}")
            return None
