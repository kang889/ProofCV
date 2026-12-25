import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from proofcv.config import Settings


class PDFUnavailable(ValueError):
    pass


def executable(settings: Settings) -> str | None:
    if settings.soffice:
        return shutil.which(settings.soffice) or (settings.soffice if Path(settings.soffice).is_file() else None)
    candidates = [Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "LibreOffice/program/soffice.com",
                  Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")]
    return shutil.which("soffice") or next((str(path) for path in candidates if path.is_file()), None)


def convert(docx: bytes, settings: Settings) -> bytes:
    soffice = executable(settings)
    if not soffice:
        raise PDFUnavailable("PDF conversion unavailable. Install LibreOffice or configure PROOFCV_SOFFICE.")
    try:
        # LibreOffice's Windows profile can crash when nested under a long workspace path.
        with TemporaryDirectory(prefix="proofcv-pdf-") as folder:
            root = Path(folder)
            source = root / "resume.docx"
            source.write_bytes(docx)
            argv = [soffice, f"-env:UserInstallation={(root / 'profile').as_uri()}",
                    "--headless", "--convert-to", "pdf:writer_pdf_Export", "--outdir", str(root), str(source)]
            subprocess.run(argv, check=True, timeout=30, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return (root / "resume.pdf").read_bytes()
    except (OSError, subprocess.SubprocessError) as exc:
        raise PDFUnavailable("LibreOffice could not convert this draft within the export budget.") from exc
