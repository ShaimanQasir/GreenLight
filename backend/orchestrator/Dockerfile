FROM python:3.12-slim AS build
WORKDIR /app
COPY backend/requirements-base.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-base.txt

FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY backend/shared ./backend/shared
COPY backend/profile/models.py ./backend/profile/models.py
COPY backend/orchestrator ./backend/orchestrator
USER app
EXPOSE 8000
CMD ["uvicorn", "backend.orchestrator.main:app", "--host", "0.0.0.0", "--port", "8000"]
