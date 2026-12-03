from pathlib import Path
import hashlib, json
import pandas as pd
from fastapi import UploadFile, HTTPException
from ..core.config import DATA_DIR, UPLOAD_LIMIT_MB

ALLOWED = {".csv", ".json", ".xlsx"}

def read_frame(path: str | Path) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() == ".csv": return pd.read_csv(p)
    if p.suffix.lower() == ".json":
        try: return pd.read_json(p, orient="records")
        except ValueError: return pd.read_json(p, lines=True)
    if p.suffix.lower() == ".xlsx": return pd.read_excel(p)
    raise ValueError("Unsupported dataset format")

async def save_upload(upload: UploadFile) -> tuple[Path, str, str]:
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in ALLOWED: raise HTTPException(415, "Upload CSV, JSON, or XLSX files")
    raw = await upload.read(UPLOAD_LIMIT_MB * 1024 * 1024 + 1)
    if not raw: raise HTTPException(400, "Uploaded file is empty")
    if len(raw) > UPLOAD_LIMIT_MB * 1024 * 1024: raise HTTPException(413, f"File exceeds {UPLOAD_LIMIT_MB} MB limit")
    digest = hashlib.sha256(raw).hexdigest()
    folder = DATA_DIR / "datasets"; folder.mkdir(parents=True, exist_ok=True)
    # Content-addressed path prevents traversal and duplicate storage.
    path = folder / f"{digest}{ext}"
    path.write_bytes(raw)
    return path, digest, Path(upload.filename or "dataset" + ext).name[:255]
