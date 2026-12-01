# ReturnShield — Phase 1

A real working e-commerce foundation for ReturnShield. Phase 1 includes a React customer store, authentication, products, orders, return requests, evidence upload, customer dashboard and live backend persistence.

## Run backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API: http://localhost:8000/docs

SQLite is used by default so the project works immediately. Set `DATABASE_URL` to PostgreSQL when ready for production deployment.

## Run frontend

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal, normally http://localhost:5173.
