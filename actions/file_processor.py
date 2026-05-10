"""
File Processor — Process uploaded files (images, PDFs, documents, etc.)
"""

import json
from pathlib import Path

def file_processor(parameters=None, player=None, speak=None) -> str:
    params = parameters or {}
    file_path = params.get("file_path", "")
    action = params.get("action", "").lower()
    instruction = params.get("instruction", "")
    fmt = params.get("format", "")

    if not file_path:
        return "No file path provided."

    path = Path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"

    ext = path.suffix.lower()
    size = path.stat().st_size

    if player:
        player.write_log(f"[FileProcessor] {path.name} ({ext}, {size} bytes)")

    try:
        # Image files
        if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"):
            return f"Image file loaded: {path.name} ({size} bytes). What would you like me to do with it?"

        # PDF files
        elif ext == ".pdf":
            try:
                import PyPDF2
                with open(path, "rb") as f:
                    reader = PyPDF2.PdfReader(f)
                    pages = len(reader.pages)
                    text = ""
                    for i, page in enumerate(reader.pages[:5]):
                        text += page.extract_text() or ""
                    return f"PDF: {path.name} ({pages} pages). First pages:\n{text[:2000]}"
            except ImportError:
                return f"PDF loaded: {path.name}. Install PyPDF2 for text extraction."

        # Text files
        elif ext in (".txt", ".md", ".rst", ".log", ".py", ".js", ".html", ".css", ".json", ".xml", ".csv"):
            content = path.read_text(encoding="utf-8", errors="replace")
            if len(content) > 5000:
                content = content[:5000] + f"\n\n... ({len(content)} total characters)"
            return f"File: {path.name}\n\n{content}"

        # Word documents
        elif ext in (".doc", ".docx"):
            try:
                import docx
                doc = docx.Document(path)
                text = "\n".join(p.text for p in doc.paragraphs)
                return f"Word document: {path.name}\n\n{text[:3000]}"
            except ImportError:
                return f"Word document loaded: {path.name}. Install python-docx for text extraction."

        # Excel files
        elif ext in (".xls", ".xlsx", ".ods"):
            return f"Spreadsheet loaded: {path.name}. What would you like to know?"

        # PowerPoint
        elif ext in (".ppt", ".pptx"):
            return f"Presentation loaded: {path.name}. What would you like to do?"

        # Audio files
        elif ext in (".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac"):
            return f"Audio file loaded: {path.name} ({size} bytes). What would you like me to do?"

        # Video files
        elif ext in (".mp4", ".avi", ".mov", ".mkv", ".wmv", ".webm"):
            return f"Video file loaded: {path.name} ({size} bytes). What would you like me to do?"

        # Archive files
        elif ext in (".zip", ".rar", ".tar", ".gz", ".7z"):
            return f"Archive loaded: {path.name} ({size} bytes). Would you like me to extract it?"

        else:
            return f"File loaded: {path.name} ({ext}, {size} bytes). What would you like me to do with it?"

    except Exception as e:
        return f"File processing error: {e}"
