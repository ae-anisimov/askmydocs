FROM python:3.13-slim

# No .pyc files and no pytest cache in the mounted source (the cache
# goes to /tmp and dies with the container); logs go straight to stdout.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTEST_ADDOPTS="-o cache_dir=/tmp/pytest_cache"

WORKDIR /app

# Dependencies first: this layer is rebuilt only when they change.
# Dev dependencies are included because the image is used for tests.
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY app ./app
COPY tests ./tests

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
