import os

os.environ.setdefault(
    "JWT_SECRET",
    "test-jwt-secret-key-at-least-32-chars-long-2026",
)
os.environ.setdefault("INCIDENCIAS_UPLOAD_DIR", "/tmp/farmacia_test_uploads")
