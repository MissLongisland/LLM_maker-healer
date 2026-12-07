import configparser
import os

class Config:
    def __init__(self):
        # 获取根目录绝对路径
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(base_dir, "config.ini")
        
        config = configparser.ConfigParser()
        config.read(config_path, encoding="utf-8")
        
        self.browser = config.get("ENV", "browser")
        self.target_url = config.get("ENV", "target_url")
        self.img_path = os.path.join(base_dir, config.get("ENV", "screenshot_path"))
        self.output_file = os.path.join(base_dir, config.get("ENV", "output_script_path"))
        self.max_len = config.getint("ENV", "max_dom_length")
        self.vision_model = config.get("MODEL", "vision_model")
        self.code_model = config.get("MODEL", "code_model")