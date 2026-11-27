# shared_infra/ 共用底座

> **负责人**：`Infra-Agent`  
> **设计目标**：在启动日搭建一次并冻结，为 P1 ~ P5 提供开箱即用的轻量级 Python 核心驱动能力，避免重复造轮子。

---

## 规划模块结构

```text
shared_infra/
├── __init__.py
├── browser.py       # Playwright 异步抓取/渲染封装（防检测 Header、高清截图、DOM 遍历）
├── llm_client.py    # LLM 结构化输出封装（统一调用低成本轻量模型，Schema 校验）
├── packager.py      # ZIP 归档打包与 Markdown 格式化输出模块
└── requirements.txt # 全局通用依赖清单
```

## 规范约定
- 仅提供通用基础设施，严禁注入特定项目的业务细节逻辑。
- 模块必须轻量、零过度设计，开箱即用。
