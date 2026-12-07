# AI 测试脚手架 V1.1

**基于本地多模态大模型的 Web UI 自动化测试生成与自愈框架**

输入一个网址，框架自动「看」页面（截图 + DOM），驱动本地大模型设计测试点、生成可执行的 Selenium 代码，并在隔离进程中运行；一旦执行失败，把报错信息与失败现场回喂给模型自动修复，直到测试通过或达到重试上限。全程离线，页面数据不出本机。

---

## 1. 为什么做这个

手写 Selenium 用例有三个绕不开的痛点：

| 痛点 | 具体表现 |
| --- | --- |
| 定位器靠人工翻 DOM | 前端一改版，一批用例集体失效 |
| 编写成本高 | 一个简单搜索流程也要写几十行等待与断言 |
| 失败归因慢 | 分不清是产品挂了、环境抖了，还是脚本本身写错了 |

本项目的目标是把「看页面 → 设计用例 → 写代码 → 修代码」这条链交给模型，人只需要提供一个 URL。

---

## 2. 技术栈

| 类别 | 选型 |
| --- | --- |
| 语言 / 运行时 | Python 3.10+ |
| 浏览器自动化 | Selenium 4.6+（Edge / Chrome，无头模式） |
| DOM 清洗 | BeautifulSoup4 |
| 数据契约 | Pydantic 2 |
| 模型服务 | Ollama（本地部署，无需联网） |
| 视觉模型 | `minicpm-v:8b` —— 理解页面截图 |
| 代码模型 | `qwen2.5-coder:7b` —— 生成与修复测试代码 |

---

## 3. 项目结构

```
project/
├── main.py                      # 启动入口：读配置 → 起流水线 → 按结果退出
├── config.py                    # 配置加载（封装 configparser，统一绝对路径）
├── config.ini                   # 环境配置 + 模型名
├── requirements.txt             # 依赖清单
│
├── bases/
│   └── perception.py            # 感知采集层 BrowserManager
├── ai_core/
│   ├── llm_client.py            # 认知决策层 LLMClient + TestPoint 数据契约
│   └── runner.py                # 执行自愈层 TestRunner
├── core/
│   └── pipeline.py              # 调度编排层 Pipeline
│
├── prompts/                     # 提示词模板（与代码解耦，可独立迭代）
│   ├── analyze.txt              # 测试点分析
│   ├── generate_script.txt      # 代码生成
│   └── fix_script.txt           # 失败修复
│
├── test_code/
│   └── generated_test.py        # 自动生成的测试用例（产物）
├── img/                         # 页面截图与失败现场快照（产物）
└── test_healer_only.py          # 独立入口：只跑自愈引擎，跳过感知与生成
```

---

## 4. 五层架构

依赖方向单向向下，`Pipeline` 是唯一掌握全局的模块。

| 层 | 类 | 职责 |
| --- | --- | --- |
| 配置层 | `Config` | 读取 `config.ini`，把相对路径拼成基于 `__file__` 的绝对路径，一次性注入下游 |
| 感知层 | `BrowserManager` | 启动无头浏览器，访问目标页，产出「截图 Base64 + 清洗后 DOM」双通道数据 |
| 认知层 | `LLMClient` | 视觉模型产出结构化测试点；代码模型产出 Selenium 代码字符串 |
| 执行层 | `TestRunner` | 子进程隔离执行生成代码，捕获报错，驱动模型修复并重试，带防作弊守卫 |
| 编排层 | `Pipeline` | 串联五步流程，任一环节产出为空即中断（Fail-Fast） |

---

## 5. 数据流转

```
URL
 │
 ▼
[感知] BrowserManager ──► img_b64（截图 Base64）
 │                    └─► clean_dom（去噪截断后的 DOM）
 ▼
[认知·分析] LLMClient.analyze_page ──► TestPoint{name, locator, action, expected}
 ▼
[认知·生成] LLMClient.generate_script ──► 代码字符串（正则从 Markdown 提取）
 ▼
[落盘] test_code/generated_test.py
 ▼
[执行] subprocess 隔离运行 ──► returncode == 0 ？── 是 ──► 通过，退出码 0
 │
 否
 ▼
[自愈] 报错尾部 2000 字符 + 失败现场 DOM ──► 代码模型修复
 │
 ├─ 守卫校验通过 ──► 覆盖原文件，重新执行（最多 2 轮）
 └─ 守卫拦截 / 提码失败 ──► 判定失败，退出码 1
```

逐个环节说明：

1. **配置**：`main.py` 实例化 `Config`，读取浏览器类型、目标 URL、截图路径、产物路径、DOM 截断长度、双模型名。
2. **感知**：`get_pageinfo(url, path, max_len)` 访问页面，显式等待 `document.readyState == "complete"`，随后截图 → Base64；同时抓 `page_source`，用 BeautifulSoup 剔除 `script/style/svg/path/noscript/canvas` 后按 `max_dom_length` 截断。返回 `(img_b64, clean_dom)`，异常统一返回 `(None, None)` 交由上层判空。
3. **认知·分析**：把截图与 DOM 一起喂给视觉模型，用 `format=TestPoint.model_json_schema()` 强制结构化输出，`temperature=0.1`，再用 Pydantic `model_validate_json` 校验，产出 `TestPoint` 对象。
4. **认知·生成**：把测试点四个字段与目标 URL 填入模板，附硬性代码规范（禁用 `time.sleep`、必须 `WebDriverWait`、必须保留失败现场、必须非零退出等），`temperature=0.2`，返回后用正则从 Markdown 代码块中提取纯代码。
5. **落盘**：确保 `test_code/` 目录存在，写入 `generated_test.py`。
6. **执行与自愈**：`subprocess.run([sys.executable, path])` 隔离执行，强制 UTF-8 输出，超时 120 秒。成功即返回 `True`。失败则截取 `stderr` 尾部 2000 字符，叠加被测脚本自己 dump 的失败现场 DOM，组装修复提示词交给代码模型；提码后经守卫校验，再覆盖原文件重跑。最多重试 2 次（共 3 次执行）。
7. **退出**：`main.py` 按最终结果 `sys.exit(0/1)`，可直接接入 CI。

---

## 6. 关键设计

### 6.1 双通道感知：截图 + DOM 互补

单纯给 DOM，模型看不出页面长什么样、哪个是主交互区；单纯给截图，模型拿不到稳定的选择器。两者并用——视觉模型判断「这里有搜索框」，DOM 提供 `id="kw"` 这种精确锚点——定位准确率明显高于任一单通道。

### 6.2 结构化契约替代自由文本

`TestPoint` 用 Pydantic 定义四个必填字段，并把 JSON Schema 直接传给 Ollama 的 `format` 参数。这让模型从「聊天」变成「函数调用」：输出必须是合法 JSON，缺字段直接校验失败，避免下游解析出一堆不可用的半成品。

### 6.3 子进程隔离执行

模型生成的代码是不可信输入。放进独立子进程跑，好处有三：崩溃不会带走主进程；`timeout=120` 能兜住死循环；强制 `PYTHONIOENCODING=utf-8` + `errors="replace"` 避免中文 Windows 下的编码报错。

### 6.4 自愈闭环与防作弊守卫

失败时不盲目重跑，而是把「原代码 + 报错 + 失败现场 DOM」一起回喂模型——现场 DOM 是关键，它能告诉模型「定位器在真实页面上已经失效」。

同时有一道守卫：若修复后的代码中失败信号（`raise` / `sys.exit` 的出现次数）比原代码更少，判定为「模型试图吞掉异常让用例假绿」，直接拦截并终止。这是为了防止模型用「把测试改松」的方式骗过执行器。

### 6.5 提示词外置

三份提示词放在 `prompts/` 下，代码只负责读取与占位符替换。调提示词不需要改 Python，不引入回归风险，也便于版本比对。

### 6.6 Fail-Fast 编排

`Pipeline` 每一步都检查产出是否为空，为空立即返回 `False`。避免「感知失败还硬着头皮让模型编一个测试点」这类连锁污染。

---

## 7. 快速开始

### 7.1 环境要求

1. Python 3.10 及以上
2. 本地安装并启动 Ollama 服务
3. 已拉取模型：
   ```bash
   ollama pull minicpm-v:8b
   ollama pull qwen2.5-coder:7b
   ```
4. 本机已安装 Edge 或 Chrome 浏览器（Selenium 4.6+ 自带驱动管理）

### 7.2 安装依赖

```bash
pip install -r requirements.txt
```

### 7.3 运行

在项目根目录执行：

```bash
python main.py
```

退出码 `0` 表示测试通过，`1` 表示失败（含自愈失败）。生成的用例位于 `test_code/generated_test.py`。

### 7.4 只测自愈引擎

跳过感知与代码生成，直接对已有的 `test_code/generated_test.py` 跑执行与修复循环，适合单独调试自愈路径：

```bash
python test_healer_only.py
```

---

## 8. 配置说明

`config.ini`

| 配置项 | 分组 | 说明 |
| --- | --- | --- |
| `browser` | `[ENV]` | 浏览器类型，`edge` 或 `chrome` |
| `target_url` | `[ENV]` | 被测页面地址 |
| `screenshot_path` | `[ENV]` | 页面截图落盘路径（相对项目根目录） |
| `output_script_path` | `[ENV]` | 生成用例的保存路径 |
| `max_dom_length` | `[ENV]` | 送入模型的 DOM 最大字符数，默认 5000 |
| `vision_model` | `[MODEL]` | 视觉模型名，用于分析与修复 |
| `code_model` | `[MODEL]` | 代码模型名，用于生成与修复 |

---

## 9. 已知限制与后续规划

当前版本是一个可运行的原型，以下限制是已知的，属于后续迭代方向：

**能力边界**

- `TestPoint` 是单步契约（一个定位器 + 一个动作），目前只能表达「输入 + 搜索」这一类端到端场景，无法覆盖登录、多步表单、列表翻页等流程。后续需要把它扩展为步骤数组。
- 测试点分析提示词中明确了「必须包含输入与触发搜索」，因此框架当前的适用面集中在搜索类页面。

**健壮性**

- 失败现场由被测脚本自己在 `except` 中 dump。若脚本在进入 `except` 之前就失败（驱动启动失败、语法错误、导入错误），则拿不到现场，自愈退化为「只看报错」。后续计划在 runner 侧补一层独立感知，对这类环境级错误直接判定为不可自愈并上报。
- 失败现场文件目前没有新鲜度校验，跨轮次可能读到上一轮的旧快照。计划改为每轮执行前清理，或按修改时间过滤。
- 防作弊守卫基于关键字计数，属于启发式判断，无法识别「行为上仍会假绿」的修复（例如把断言换成恒真表达式）。后续计划改用 `ast` 做结构校验：禁止 `finally` 中出现退出语句、要求 `except` 中必须有 `raise` 或非零退出、并要求关键断言仍然存在。
- 退出码尚未分层，断言失败、环境异常、反爬拦截都返回 `1`，无法让自愈策略分流。计划约定 `0/1/2/3` 四级语义。
- 反爬拦截目前只是提示模型输出「需人工介入」，执行器尚未识别该信号并提前终止，会浪费一次重试。

**工程化**

- 日志仍是 `print`，未接入 `logging`；无单元测试与 CI 配置。
- 提示词目录名在 `prompts/` 模板与 `runner.py` 中各硬编码了一处，计划改为由配置注入。
- `README` 与代码需保持同步，版本迭代时一并更新。

---

## 10. 版本记录

| 版本 | 变更 |
| --- | --- |
| V1.0 | 打通「感知 → 分析 → 生成 → 执行 → 自愈」主链路 |
| V1.1 | 提示词外置到 `prompts/`；生成约束强化（非零退出、失败现场保留、禁用 `time.sleep`）；自愈改为读取被测脚本 dump 的真实失败现场，移除 runner 重复开浏览器；增加超时保护；防作弊守卫从 `assert` 计数改为失败信号计数 |
