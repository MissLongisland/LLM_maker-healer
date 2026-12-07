import subprocess
import sys
import re
import os
import ollama

class FakeResult:
    def __init__(self, returncode, stderr, stdout=""):
        self.returncode = returncode
        self.stderr = stderr
        self.stdout = stdout    

class TestRunner:
    def __init__(self, code_model="qwen2.5-coder:7b", max_retries=2):
        self.code_model = code_model
        self.max_retries = max_retries
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.prompts_dir = os.path.join(current_dir, "..", "prompts")
        
        self.root_img_dir = os.path.join(current_dir, "..", "img")
        os.makedirs(self.root_img_dir, exist_ok=True)
        self.snapshot_img = os.path.join(self.root_img_dir, "failure_snapshot.png")
        self.snapshot_dom = os.path.join(self.root_img_dir, "failure_snapshot.html")

    
    
    def _read_prompt(self, filename):
        path = os.path.join(self.prompts_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def run_and_heal(self, file_path, target_url):
        with open(file_path, "r", encoding="utf-8") as f:
            current_code = f.read()
            
        if not current_code.strip():
            return False

        for attempt in range(self.max_retries + 1):
            try:
                result = subprocess.run(
                    [sys.executable, file_path],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, 
                    timeout=120 
                )
            except subprocess.TimeoutExpired:
                print("[Runner] 脚本执行超时，准备修复")
                result = FakeResult(returncode=-1, stderr='TimeoutExpired: 脚本执行超过120秒')

            if result.returncode == 0:
                return True

            if attempt == self.max_retries:
                return False

            error_msg = result.stderr[-2000:] 


            latest_dom = "未获取到失败时的DOM"
            if os.path.exists(self.snapshot_dom):
                with open(self.snapshot_dom, "r", encoding="utf-8") as f:
                    latest_dom = f.read()[:3000]

            print(f"[Runner] 第 {attempt+1} 次自愈：正在基于失败现场进行修复...")
            
            template = self._read_prompt("fix_script.txt")
            fix_prompt = (template
                          .replace("{CURRENT_CODE}", current_code)
                          .replace("{ERROR_MSG}", str(error_msg))
                          .replace("{LATEST_DOM}", str(latest_dom))
                         )

            try:
                response = ollama.chat(
                    model=self.code_model,
                    messages=[{"role": "user", "content": fix_prompt}],
                    options={"temperature": 0.2}
                )
                
                content = response['message']['content']
                match = re.search(r'\s*```(?:python|py)?\s*\n?(.*?)\n?\s*```', content, re.DOTALL)
                
                if match:
                    new_code = match.group(1).strip()
                    
                    #检查 raise 和 sys.exit 数量
                    old_fail_signals = current_code.count("raise") + current_code.count("sys.exit")
                    new_fail_signals = new_code.count("raise") + new_code.count("sys.exit")
                    
                    if old_fail_signals > new_fail_signals:
                        print(f"[WARN] 第 {attempt + 1} 次自愈被拦截:AI 试图吞掉异常/删减失败信号！")
                        return False
                        
                    current_code = new_code
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(current_code)   
                else:
                    print(f"[WARN] 第 {attempt + 1} 次自愈失败：正则未提取到代码块。")
                    return False

            except Exception as e:
                print(f"[WARN] 第 {attempt + 1} 次自愈异常：模型调用失败 ({e})。")
                return False

        return False