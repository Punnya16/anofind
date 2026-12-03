import os
from pathlib import Path

APP_NAME = "ANOFIND"
DATA_DIR = Path(os.getenv("ANOFIND_DATA_DIR", "./storage")).resolve()
UPLOAD_LIMIT_MB = int(os.getenv("UPLOAD_LIMIT_MB", "25"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
QUALITY_ALERT_THRESHOLD = float(os.getenv("QUALITY_ALERT_THRESHOLD", "70"))
CRITICAL_QUALITY_THRESHOLD = float(os.getenv("CRITICAL_QUALITY_THRESHOLD", "50"))
