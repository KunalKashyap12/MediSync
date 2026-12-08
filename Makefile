.PHONY: setup seed dev test lint types

setup:
	cd backend && python -m pip install fastapi pydantic pydantic-settings sqlalchemy pandas numpy statsmodels scipy httpx uvicorn pytest ruff mypy
	cd frontend && npm install

seed:
	cd backend && python -c "from app.data.repo import create_session_factory; from app.data.seed import seed_database; from app.config import get_settings; s = get_settings(); f = create_session_factory(s); db = f(); seed_database(db, s, force=True); db.close()"

dev:
	cd backend && python -m uvicorn app.main:app --reload --port 8000 &
	cd frontend && npm run dev

test:
	cd backend && python -m pytest -v

lint:
	cd backend && python -m ruff check app tests && python -m mypy app
	cd frontend && npm run typecheck && npm run lint

types:
	cd backend && python -c "import json; from app.main import app; open('openapi.json', 'w').write(json.dumps(app.openapi(), indent=2))"
	cd frontend && npm run gen:types
