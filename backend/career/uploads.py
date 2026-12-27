import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from rest_framework.exceptions import ValidationError

MAX_RESUME_SIZE = 5 * 1024 * 1024
RESUME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def validate_resume(file):
    name = re.sub(r"[\x00-\x1f\x7f]", "", Path(file.name).name)[:200]
    extension = Path(name).suffix.lower()
    if extension not in RESUME_TYPES or not 0 < file.size <= MAX_RESUME_SIZE:
        raise ValidationError({"file": "Upload a PDF or DOCX file up to 5 MB."})
    try:
        if extension == ".pdf":
            if not file.read(5).startswith(b"%PDF-"):
                raise ValidationError({"file": "The file is not a valid PDF."})
        else:
            with ZipFile(file) as archive:
                names = set(archive.namelist())
                if (
                    not {"[Content_Types].xml", "word/document.xml"}.issubset(names)
                    or any(name.lower().endswith("vbaproject.bin") for name in names)
                    or sum(entry.file_size for entry in archive.infolist()) > 40 * 1024 * 1024
                ):
                    raise ValidationError({"file": "The file is not a supported DOCX document."})
    except (BadZipFile, OSError):
        raise ValidationError({"file": "The file is not a supported document."}) from None
    finally:
        file.seek(0)
    return name, RESUME_TYPES[extension]
