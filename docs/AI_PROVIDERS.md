# AI Vision & OCR Providers

`universal-docling` decouples the extraction pipeline from all AI vendor SDKs. Built-in vision adapters communicate directly over `httpx` with configurable timeouts and exponential backoff retries (`RetryingHttpClient`).

---

## 1. Supported Vision Providers

| Provider Key | Adapter Class | Use Case |
| :--- | :--- | :--- |
| `"gemini"` | `GeminiVisionProvider` | Google Gemini REST `generateContent` API |
| `"openai"` | `OpenAiCompatibleVisionProvider` | OpenAI Vision (`/v1/chat/completions`) |
| `"azure_openai"` | `OpenAiCompatibleVisionProvider` | Azure OpenAI deployments (`api-key` header) |
| `"vllm"` / `"ollama"` / `"openai_compatible"` | `OpenAiCompatibleVisionProvider` | Self-hosted OpenAI-compatible vision endpoints |
| `"custom_endpoint"` (or any custom name) | `CustomEndpointVisionProvider` | Non-OpenAI REST endpoints with pluggable payload/response mappers |

---

## 2. Configuration Examples

=== "Google Gemini"

    ```python
    from universal_docling import DocumentClient, ExtractionConfig

    config = ExtractionConfig(
        output_directory="./output",
        enable_vision=True,
        vision_config={
            "provider": "gemini",
            "model": "gemini-2.0-flash",
            "api_key": "${GEMINI_API_KEY}",
            "timeout": 120,
        },
    )
    client = DocumentClient(config=config)
    ```

=== "OpenAI"

    ```python
    config = ExtractionConfig(
        output_directory="./output",
        enable_vision=True,
        vision_config={
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o",
            "api_key": "${OPENAI_API_KEY}",
            "timeout": 120,
        },
    )
    ```

=== "Azure OpenAI"

    ```python
    config = ExtractionConfig(
        output_directory="./output",
        enable_vision=True,
        vision_config={
            "provider": "azure_openai",
            "base_url": "https://my-resource.openai.azure.com/openai/deployments/gpt-4o/chat/completions?api-version=2024-06-01",
            "model": "gpt-4o",
            "api_key": "${AZURE_OPENAI_API_KEY}",
            "auth_method": "api_key_header",
            "api_key_header": "api-key",
            "timeout": 120,
        },
    )
    ```

=== "vLLM / Ollama"

    ```python
    config = ExtractionConfig(
        output_directory="./output",
        enable_vision=True,
        vision_config={
            "provider": "ollama",
            "base_url": "http://localhost:11434/v1",
            "model": "llama3.2-vision",
            "auth_method": "none",
            "timeout": 180,
        },
    )
    ```

---

## 3. Custom Non-OpenAI REST Endpoints

Do not assume every internal or self-hosted endpoint follows the OpenAI schema. Supply custom `request_mapper` and `response_mapper` callables to `CustomEndpointVisionProvider`:

```python
import base64
from typing import Any
from universal_docling import (
    DocumentClient,
    ExtractionConfig,
    VisionProviderConfig,
    VisionRequest,
    VisionResponse,
)
from universal_docling.providers.vision import CustomEndpointVisionProvider

def map_request(request: VisionRequest, config: VisionProviderConfig) -> dict[str, Any]:
    return {
        "model_id": config.model,
        "instruction": request.prompt,
        "payload_b64": base64.b64encode(request.image_bytes).decode("ascii"),
    }

def map_response(data: dict[str, Any], config: VisionProviderConfig) -> VisionResponse:
    return VisionResponse(
        provider_name=config.provider,
        model=config.model,
        description=data["result"]["summary"],
        extracted_text=data["result"]["ocr"],
    )

vision_cfg = VisionProviderConfig(
    provider="internal_vl",
    base_url="https://internal-vl.corp.local/infer",
    api_key="${VISION_API_KEY}",
    model="internal-vl-2",
    auth_method="bearer",
    timeout_seconds=120.0,
)

provider = CustomEndpointVisionProvider(
    config=vision_cfg,
    request_mapper=map_request,
    response_mapper=map_response,
)

client = DocumentClient(config=ExtractionConfig(enable_vision=True, vision_config=vision_cfg))
client.register_vision_provider(name="internal_vl", provider=provider)
```

---

## 4. Implementing a Fully Custom `VisionProvider`

Implement the `VisionProvider` protocol (or subclass `BaseVisionProvider`):

- `provider_name -> str`
- `analyze_image(request: VisionRequest) -> VisionResponse`
- `describe_image(request: VisionRequest) -> VisionResponse`
- `interpret_diagram(request: VisionRequest) -> VisionResponse`
- `interpret_chart(request: VisionRequest) -> VisionResponse`
- `extract_visual_content(request: VisionRequest) -> VisionResponse`

Register it with `client.register_vision_provider(name="my_custom_vision", provider=MyProvider())`.

---

## 5. OCR Providers

Built-in OCR adapters implement `OcrProvider` (`provider_name`, `is_available()`, `extract_text(request)`):

| Engine | Adapter Class | Notes |
| :--- | :--- | :--- |
| `tesseract` | `TesseractOcrProvider` | Requires `pytesseract`, `pillow`, and system `tesseract` binary |
| `rapidocr` | `RapidOcrProvider` | Fast ONNX-based OCR (`rapidocr` / `rapidocr-onnxruntime`) |
| `easyocr` | `EasyOcrProvider` | PyTorch-backed multilingual OCR (CPU or GPU) |

Configure OCR preferences via `OcrConfig`:

```python
from universal_docling import ExtractionConfig, OcrConfig

config = ExtractionConfig(
    enable_ocr=True,
    ocr_config=OcrConfig(
        primary_engine="tesseract",
        fallback_order=["tesseract", "rapidocr", "easyocr"],
        languages=["en"],
    ),
)
```

Register a custom OCR provider via `client.register_ocr_provider("my_ocr", MyOcrProvider())`.
