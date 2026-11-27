"""
shared_infra.llm_client
~~~~~~~~~~~~~~~~~~~~~~~
轻量级 LLM 结构化输出封装模块。
特性：
- 兼容任何 OpenAI 协议端点（OpenAI / DeepSeek / OpenRouter / SiliconFlow / Ollama）
- 兼容 Google Gemini API
- 支持 Pydantic Model 结构化解析与 Schema 校验
- 支持无 Key 运行时的 Mock/Dry-run 优雅回退（避免因缺少 Key 阻断本地开发流水线）
"""

import json
import logging
import os
import re
from typing import Any, Dict, Optional, Type, TypeVar
import httpx
from pydantic import BaseModel

logger = logging.getLogger("shared_infra.llm_client")
T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """
    通用 LLM 调用客户端
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.getenv("LLM_API_KEY", "")
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.timeout = timeout

        # 判断是否处于有效的真实 API 状态
        self.is_mock = not self.api_key or self.api_key in ("your_api_key_here", "dummy_key", "")

        if self.is_mock:
            logger.info("LLMClient: 未检测到有效 LLM_API_KEY，自动启用 Mock / Dry-run 模式")

    async def generate_text(self, prompt: str, system_prompt: str = "") -> str:
        """
        生成常规非结构化文本内容。
        """
        if self.is_mock:
            return f"[MOCK RESPONSE for model {self.model}]\nProcessed prompt preview: {prompt[:120]}..."

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_prompt: str = "",
    ) -> T:
        """
        根据给定的 Pydantic 模型，输出经过类型校验的结构化数据对象。
        """
        schema_json = json.dumps(response_model.model_json_schema(), ensure_ascii=False, indent=2)
        system_instruction = (
            (system_prompt + "\n\n" if system_prompt else "")
            + "You MUST reply ONLY with a valid JSON object matching this JSON Schema:\n"
            + f"```json\n{schema_json}\n```\n"
            + "Do NOT wrap with commentary or markdown except optional ```json fences."
        )

        if self.is_mock:
            # 自动构造满足 Pydantic Schema 的 Mock 对象
            return self._build_mock_model(response_model)

        raw_text = await self.generate_text(prompt=prompt, system_prompt=system_instruction)
        cleaned_json = self._extract_json_str(raw_text)

        try:
            return response_model.model_validate_json(cleaned_json)
        except Exception as e:
            logger.warning(f"首次 JSON 校验失败: {e}，尝试容错重试...")
            # 若解析失败，尝试二次规整
            data = json.loads(cleaned_json)
            return response_model.model_validate(data)

    def _extract_json_str(self, text: str) -> str:
        """从 LLM 返回文本中提取纯 JSON 字符串"""
        text = text.strip()
        # 匹配 ```json ... ``` 代码块
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
        
        # 或者从首个 { 到最后一个 } 截取
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]

        return text

    def _build_mock_model(self, model_cls: Type[T]) -> T:
        """
        动态为 Pydantic 模型生成字段合法的默认 Mock 数据
        """
        mock_data: Dict[str, Any] = {}
        fields = model_cls.model_fields
        for field_name, field_info in fields.items():
            if field_info.default is not None and not str(field_info.default).startswith("PydanticUndefined"):
                mock_data[field_name] = field_info.default
                continue

            annotation = str(field_info.annotation).lower()
            origin = getattr(field_info.annotation, "__origin__", None)

            if origin is list or "list" in annotation:
                mock_data[field_name] = [f"Mock {field_name} item"]
            elif origin is dict or "dict" in annotation:
                mock_data[field_name] = {"sample_key": "sample_value"}
            elif "int" in annotation:
                mock_data[field_name] = 10
            elif "float" in annotation:
                mock_data[field_name] = 0.95
            elif "bool" in annotation:
                mock_data[field_name] = True
            elif "str" in annotation:
                mock_data[field_name] = f"Mock {field_name}"
            else:
                mock_data[field_name] = f"Mock {field_name}"

        try:
            return model_cls.model_validate(mock_data)
        except Exception:
            # 实在无法自动构造时使用空 dict 校验默认值
            return model_cls.model_construct(**mock_data)
