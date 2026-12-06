FROM python:3.12-slim AS build
WORKDIR /app
COPY backend/requirements-base.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-base.txt && \
    pip install --no-cache-dir --prefix=/install \
      --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu \
      --only-binary=:all: "llama-cpp-python>=0.3.1,<0.4.0"

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && \
    rm -rf /var/lib/apt/lists/* && \
    useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY backend/__init__.py ./backend/__init__.py
COPY backend/shared ./backend/shared
COPY backend/scorer ./backend/scorer
COPY backend/validators ./backend/validators
COPY backend/ideation ./backend/ideation
COPY backend/critic ./backend/critic
COPY backend/tools/sanitizer.py ./backend/tools/sanitizer.py
COPY rubrics ./rubrics
COPY config ./config
USER app
EXPOSE 8000
CMD ["uvicorn", "backend.scorer.main:app", "--host", "0.0.0.0", "--port", "8000"]
