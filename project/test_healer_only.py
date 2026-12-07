from ai_core.runner import TestRunner
from config import Config

if __name__ == "__main__":
    config = Config()
    
    # 只实例化执行器
    runner = TestRunner(code_model=config.code_model)
    
    print("=== 开始单独测试自愈引擎 ===")
    # 直接传入坏掉的代码文件
    success = runner.run_and_heal(config.output_file, config.target_url)
    
    if success:
        print("=== 自愈成功，代码已修复！ ===")
    else:
        print("=== 自愈失败，达到最大重试次数 ===")