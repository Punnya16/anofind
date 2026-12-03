# ANOFIND backend

Local FastAPI API. From this directory, create/activate a Python 3.12 environment, install `requirements.txt` (and `requirements-ml.txt` for Isolation Forest/LOF), then run:

```sh
python -m uvicorn app.main:app --reload
```

SQLite and local upload storage initialize automatically. The service has no authentication and should stay on localhost. OpenAPI docs: <http://localhost:8000/docs>. Read [CODE_GUIDE.md](../CODE_GUIDE.md) for the API/service flow and [API_REFERENCE.md](../API_REFERENCE.md) for endpoint examples.
