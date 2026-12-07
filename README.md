# 项目名
用本地大模型根据页面截图生成 UI 测试脚本，失败时自动改写重试。

## 做了什么
- 页面采集（截图 + DOM 降噪）
- 用例生成（Pydantic 约束格式）
- 沙箱执行（subprocess + 超时）
- 失败自愈（回填报错，最多两轮）
- 防假绿护栏（比对失败信号数量）

## 怎么跑
pip install -r requirements.txt
python main.py

## 已知局限
只跑通简单页面，复杂页面仍需人工调整。
