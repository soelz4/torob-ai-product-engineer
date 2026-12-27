"""Read text in the worker from an owned résumé, without sending files anywhere."""

from xml.etree import ElementTree
from zipfile import ZipFile

from pypdf import PdfReader

MAX_TEXT = 24000


def read_resume(resume):
    if resume is None:
        return "", "none"
    try:
        with resume.file.open("rb") as file:
            if resume.content_type == "application/pdf":
                document = PdfReader(file, strict=False)
                if document.is_encrypted:
                    return "", "unreadable"
                parts = []
                length = 0
                for page in document.pages[:30]:
                    # Limit unusually large decompressed streams before text extraction.
                    contents = page.get_contents()
                    if contents is not None and len(contents.get_data()) > 10 * 1024 * 1024:
                        break
                    part = (page.extract_text() or "")[: MAX_TEXT - length]
                    parts.append(part)
                    length += len(part)
                    if length >= MAX_TEXT:
                        break
                text = "\n".join(parts)
            else:
                with ZipFile(file) as archive:
                    item = archive.getinfo("word/document.xml")
                    if item.file_size > 10 * 1024 * 1024:
                        return "", "unreadable"
                    data = archive.read(item)
                # Reject document type definitions, including entity declarations.
                if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
                    return "", "unreadable"
                root = ElementTree.fromstring(data)
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                text = "\n".join(
                    "".join(node.text or "" for node in paragraph.findall(".//w:t", ns))
                    for paragraph in root.findall(".//w:p", ns)
                )
        text = text.replace("\x00", "")[:MAX_TEXT].strip()
        return text, "read" if text else "unreadable"
    except Exception:
        # Parsing failure leaves profile-based features available. Never log document contents.
        return "", "unreadable"
