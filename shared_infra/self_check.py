"""
shared_infra.self_check
~~~~~~~~~~~~~~~~~~~~~~~
极简自检脚本：确认本地 Python、Playwright 无头环境、LLM Client 与打包工具全部可用。
运行方式：
    python shared_infra/self_check.py
"""

import asyncio
import os
import sys
import zipfile
from pathlib import Path
from pydantic import BaseModel

# 确保项目根目录在 sys.path 中
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared_infra.browser import render_html_to_image
from shared_infra.llm_client import LLMClient
from shared_infra.packager import create_zip_archive, save_csv, save_markdown_report


class TestAuditResult(BaseModel):
    project: str
    status: str
    score: int
    recommendations: list[str]


async def run_self_check():
    print("=" * 65)
    print("🚀 [Infra-Agent] 开始执行本地环境与共用基础底座自检流水线")
    print("=" * 65)

    test_out_dir = Path(__file__).parent / "test_output"
    test_out_dir.mkdir(parents=True, exist_ok=True)

    # 1. 检查 Python 运行版本
    print(f"\n[1/5] 🐍 Python 运行时检查:")
    print(f"      - Python 版本: {sys.version.split()[0]}")
    print(f"      - 执行解释器: {sys.executable}")
    print(f"      - 操作系统: {sys.platform}")
    assert sys.version_info >= (3, 10), "Python 版本须 >= 3.10"
    print("      -> ✅ Python 版本校验通过")

    # 2. 检查核心依赖库导入
    print(f"\n[2/5] 📦 核心依赖库导入检查:")
    for mod in ["playwright", "httpx", "bs4", "pydantic", "dotenv", "aiofiles"]:
        __import__(mod)
        print(f"      - 库 {mod:<12} -> OK")
    print("      -> ✅ 所有关键基础依赖包已就绪")

    # 3. 验证 Playwright 异步渲染与截图
    print(f"\n[3/5] 🎭 Playwright 浏览器渲染能力测试:")
    test_html = """<!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {
                margin: 0; padding: 40px;
                background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
                color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                display: flex; flex-direction: column; justify-content: center; align-items: center;
                height: 100vh; box-sizing: border-box;
            }
            .card {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 20px; padding: 36px;
                box-shadow: 0 20px 40px rgba(0,0,0,0.4);
                text-align: center; max-width: 600px;
            }
            h1 { color: #38bdf8; margin-top: 0; font-size: 32px; }
            p { color: #94a3b8; font-size: 18px; line-height: 1.6; }
            .badge {
                display: inline-block; padding: 6px 16px; border-radius: 9999px;
                background: #0284c7; color: #fff; font-weight: bold; margin-top: 15px;
            }
        </style>
    </head>
    <body>
        <div class="card">
            <h1>Infra Ready</h1>
            <p>Shared infrastructure self-check: Playwright HTML to High-Res Image rendering verified.</p>
            <div class="badge">1000 x 1500 Pin / Render Engine</div>
        </div>
    </body>
    </html>
    """
    img_out = test_out_dir / "test_render.png"
    print("      - 正在启动 Chromium 无头渲染 1000x1500 验证卡片...")
    rendered_path = await render_html_to_image(
        html_content=test_html,
        output_path=str(img_out),
        width=1000,
        height=1500,
        device_scale_factor=1.0,
    )
    assert os.path.exists(rendered_path), "生成的测试图片不存在！"
    img_size = os.path.getsize(rendered_path)
    print(f"      - 渲染完成: {rendered_path} (文件大小: {img_size:,} 字节)")
    assert img_size > 1024, "图片渲染产物体积异常过小"
    print("      -> ✅ Playwright Chromium 无头渲染与高清截图功能正常")

    # 4. 验证 LLM Client 封装与 Pydantic 结构化输出
    print(f"\n[4/5] 🤖 LLM Client 结构化调用与 Mock 降级测试:")
    llm = LLMClient()
    prompt = "针对测试站点生成一段简要评估报告"
    structured_res = await llm.generate_structured(prompt=prompt, response_model=TestAuditResult)
    print(f"      - 模式: {'Mock/Dry-run' if llm.is_mock else 'Live API'}")
    print(f"      - 结构化输出解析结果: {structured_res.model_dump()}")
    assert structured_res.project != "", "结构化输出校验未通过"
    print("      -> ✅ LLM 结构化解析封装与降级回退机制正常")

    # 5. 验证 ZIP / Markdown / CSV 打包模块
    print(f"\n[5/5] 📦 Packager 归档与持久化测试:")
    md_file = test_out_dir / "test_report.md"
    save_markdown_report("# Self Check Report\nAll systems operational.", md_file)
    assert md_file.exists()

    csv_file = test_out_dir / "test_leads.csv"
    save_csv([{"url": "https://example.com", "pain_point": "Slow loading"}], csv_file)
    assert csv_file.exists()

    zip_file = test_out_dir / "test_package.zip"
    create_zip_archive(
        source={
            "report.md": md_file,
            "leads.csv": csv_file,
            "render.png": img_out,
            "readme.txt": "Automated verification test archive.",
        },
        output_zip_path=zip_file,
    )
    assert zip_file.exists()
    with zipfile.ZipFile(zip_file, "r") as zf:
        namelist = zf.namelist()
        print(f"      - 生成测试 ZIP 包含文件: {namelist}")
        assert "report.md" in namelist and "render.png" in namelist
    print("      -> ✅ ZIP / Markdown / CSV 打包持久化模块完全正常")

    print("\n" + "=" * 65)
    print("🎉 恭喜！Infra-Agent 基础底座全部 5 项自检 100% 通过！")
    print("   已就绪模块: browser (Playwright), llm_client, packager")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run_self_check())
