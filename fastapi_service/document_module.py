"""
Ulo — Document Generation Module
Creates simple documents (text, Word, PDF) from content the LLM writes,
and saves them to a folder the user can find on their own machine.

Kept intentionally simple: plain text content in, a formatted file out.
Complex layouts, images, or multi-section reports are a later upgrade.
"""

import os
from datetime import datetime
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

OUTPUT_DIR = "/app/session_data/documents"


def _safe_filename(title: str) -> str:
    safe = "".join(c if c.isalnum() or c in " _-" else "" for c in title).strip()
    safe = safe.replace(" ", "_") or "document"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{safe}_{timestamp}"


async def create_document(title: str, content: str, format: str = "docx") -> dict:
    """
    Creates a document with the given title and content in the requested
    format ("docx", "pdf", or "txt"). Returns the saved file's path.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    base_name = _safe_filename(title)

    try:
        if format == "docx":
            path = os.path.join(OUTPUT_DIR, f"{base_name}.docx")
            doc = Document()
            doc.add_heading(title, level=1)
            for paragraph in content.split("\n\n"):
                doc.add_paragraph(paragraph)
            doc.save(path)

        elif format == "pdf":
            path = os.path.join(OUTPUT_DIR, f"{base_name}.pdf")
            c = canvas.Canvas(path, pagesize=A4)
            width, height = A4
            c.setFont("Helvetica-Bold", 16)
            c.drawString(inch, height - inch, title)
            c.setFont("Helvetica", 11)
            text_object = c.beginText(inch, height - 1.5 * inch)
            text_object.setLeading(16)
            for line in content.split("\n"):
                # Wrap long lines manually since reportlab doesn't auto-wrap
                while len(line) > 90:
                    text_object.textLine(line[:90])
                    line = line[90:]
                text_object.textLine(line)
            c.drawText(text_object)
            c.save()

        elif format == "txt":
            path = os.path.join(OUTPUT_DIR, f"{base_name}.txt")
            with open(path, "w") as f:
                f.write(f"{title}\n\n{content}")

        else:
            return {"success": False, "error": f"Unsupported format: {format}"}

        return {"success": True, "path": path, "format": format}

    except Exception as e:
        return {"success": False, "error": f"Failed to create document: {str(e)}"}
