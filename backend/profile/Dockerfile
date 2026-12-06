FROM python:3.12-slim AS build
WORKDIR /app
COPY backend/requirements-base.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-base.txt

FROM python:3.12-slim
RUN useradd -m app && mkdir -p /app/traces && chown -R app:app /app/traces
WORKDIR /app
COPY --from=build /install /usr/local
COPY backend/__init__.py ./backend/__init__.py
COPY backend/shared ./backend/shared
COPY backend/profile ./backend/profile
COPY backend/rag ./backend/rag
COPY backend/analyst ./backend/analyst
COPY backend/agentops ./backend/agentops
COPY backend/scouts/__init__.py ./backend/scouts/__init__.py
COPY backend/scouts/schemas.py ./backend/scouts/schemas.py
COPY backend/verdict ./backend/verdict
COPY config ./config
COPY eval ./eval
USER app
EXPOSE 8000
CMD ["uvicorn", "backend.profile.main:app", "--host", "0.0.0.0", "--port", "8000"]
