"""Shared formatting and export helpers for API routers."""

import base64
import os
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from fastapi import HTTPException

from src.tools.output_formatter import OutputFormatterTool


def format_with_chatgpt(
    content: str,
    language: str,
    topic: str,
    instructions: Optional[str] = None,
    model_override: Optional[str] = None,
) -> str:
    """Send content to ChatGPT for formatting and return cleaned markdown."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    try:
        from openai import OpenAI
    except Exception as exc:
        raise RuntimeError("openai package is required. Install with `pip install openai`.") from exc

    client = OpenAI(api_key=api_key)
    model = model_override or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    system_prompt = (
        "You are a senior finance editor. Clean and format the provided research report into "
        "professional markdown suitable for readers (headings, bullets, numbered sections). "
        "Preserve all citations in [n] format and any quantitative details. "
        "Write in the target language and return only markdown."
    )

    truncated_content = content[:16000] if content else ""
    instructions_line = f"Additional instructions: {instructions}\\n" if instructions else ""
    user_prompt = (
        f"Topic: {topic or 'Finance research'}\\n"
        f"Target language: {language or 'mn'}\\n"
        f"{instructions_line}"
        "Report to format:\\n"
        f"{truncated_content}"
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
    )

    if not completion.choices:
        raise RuntimeError("ChatGPT returned no content.")

    formatted = completion.choices[0].message.content or ""
    if not formatted.strip():
        raise RuntimeError("ChatGPT returned empty content.")

    return formatted.strip()


def safe_filename_prefix(value: str) -> str:
    """Keep filenames predictable for downloads."""
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in (value or "").strip())
    cleaned = cleaned.strip("_") or "export"
    return cleaned[:60]


def resolve_storage_path(file_record: dict, spaces_client) -> Tuple[str, Optional[Path]]:
    """Return a local path for the uploaded file, downloading from Spaces if needed."""
    storage_path = file_record.get("storage_path") or ""
    filename = file_record.get("filename") or "file"
    temp_path: Optional[Path] = None

    if storage_path.startswith("spaces://"):
        if spaces_client is None:
            raise HTTPException(
                status_code=400,
                detail="File is stored in Spaces; cannot download without Spaces credentials.",
            )

        temp_dir = Path("data/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_path = temp_dir / f"{file_record.get('id')}_{Path(filename).name}"
        object_key = storage_path.replace("spaces://", "")
        spaces_client.download_to_path(object_key, str(temp_path))
        return str(temp_path), temp_path

    if not storage_path or not Path(storage_path).exists():
        raise HTTPException(status_code=400, detail="Stored file path not found for processing.")

    return storage_path, None


def export_pdf(content: str, out_dir: str, filename_prefix: str):
    """Export plain text content to a simple PDF."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ModuleNotFoundError as exc:
        raise RuntimeError("reportlab is required to export PDF. Install with `pip install reportlab`.") from exc

    os.makedirs(out_dir, exist_ok=True)
    filename = f"{filename_prefix}.pdf"
    path = os.path.join(out_dir, filename)

    pdf = canvas.Canvas(path, pagesize=letter)
    _width, height = letter
    margin = 72
    line_height = 14
    y = height - margin

    for line in content.splitlines():
        wrapped_lines = textwrap.wrap(line, width=95) or [""]
        for wrapped in wrapped_lines:
            pdf.drawString(margin, y, wrapped)
            y -= line_height
            if y <= margin:
                pdf.showPage()
                y = height - margin

    pdf.save()

    with open(path, "rb") as f:
        file_data = f.read()

    base64_data = base64.b64encode(file_data).decode("utf-8")
    formatter = OutputFormatterTool()
    download_url = formatter._upload_to_storage(
        filename=filename,
        file_data=file_data,
        content_type="application/pdf",
    )

    return {
        "path": path,
        "filename": filename,
        "download_url": download_url or f"file://{path}",
        "size_bytes": len(file_data),
        "base64_data": base64_data,
        "format": "pdf",
    }


def export_content(content: str, filename_prefix: str, export_format: str):
    """Export artifact content to docx or pdf and return file info."""
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    base_prefix = f"{safe_filename_prefix(filename_prefix)}_{timestamp}"
    out_dir = "data/outputs"

    if export_format == "docx":
        formatter = OutputFormatterTool()
        result = formatter(content, out_dir=out_dir, filename_prefix=base_prefix)
        result["format"] = "docx"
        return result

    if export_format == "pdf":
        return export_pdf(content, out_dir=out_dir, filename_prefix=base_prefix)

    raise HTTPException(status_code=400, detail="Unsupported export format. Use 'docx' or 'pdf'.")
