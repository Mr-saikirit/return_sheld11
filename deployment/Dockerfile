FROM node:22-alpine AS frontend-build
WORKDIR /frontend

ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=${VITE_API_URL}

COPY frontend/customer/package.json frontend/customer/package-lock.json ./customer/
COPY frontend/merchant/package.json frontend/merchant/package-lock.json ./merchant/
RUN npm --prefix customer ci && npm --prefix merchant ci

COPY frontend/customer ./customer
COPY frontend/merchant ./merchant
RUN npm --prefix customer run build && npm --prefix merchant run build

FROM python:3.11-slim
WORKDIR /app

COPY . .
RUN python -m pip install --no-cache-dir -r backend/requirements.txt

COPY --from=frontend-build /frontend/customer/dist ./backend/static/customer
COPY --from=frontend-build /frontend/merchant/dist ./backend/static/merchant

CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
