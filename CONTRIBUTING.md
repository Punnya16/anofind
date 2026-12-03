# Contributing

Thanks for considering a contribution to ANOFIND. Keep changes focused, describe the user-visible behavior, and use synthetic examples in tests and screenshots.

## Development setup

1. Follow [Setup and Deployment](SETUP_AND_DEPLOYMENT.md) to create a Python 3.12 environment and install backend and frontend dependencies.
2. Start FastAPI from `backend/` with `python -m uvicorn app.main:app --reload`.
3. Start the frontend from `frontend/` with `npm run dev`.
4. Keep the API bound to loopback. This application has no authentication.

## Before opening a pull request

```sh
cd frontend
npm run lint
npm run build

cd ../backend
python -m pytest
```

The backend tests need the development dependencies in `requirements-dev.txt`. If a check cannot run in your environment, state the exact command and limitation rather than reporting it as passing.

## Pull request guidance

- Explain the problem and the behavior changed.
- Include or update tests for changed service/API behavior.
- Update the User Guide, Code Guide or API Reference when behavior or endpoints change.
- Use small synthetic fixtures and avoid copying real user data into the repository.
- Never commit secrets, `.env` files, databases, uploads, generated exports or dependency directories.
- Keep claims in docs and screenshots limited to behavior that can be reproduced in the code.

## Reporting an issue

Include the operating system, Python and Node versions, the relevant command and a redacted error trace. Do not attach credentials, private datasets or database files.
