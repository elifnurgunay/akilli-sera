FROM python:3.12-slim
# PDF raporlarda Türkçe karakterler için Unicode font
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY common /app/common
COPY contracts /app/contracts
RUN pip install --no-cache-dir /app/common
COPY modules/api/requirements.txt /app/module/requirements.txt
RUN pip install --no-cache-dir -r /app/module/requirements.txt
COPY modules/api /app/module
WORKDIR /app/module
ENV SERA_CONTRACTS_DIR=/app/contracts PYTHONUNBUFFERED=1
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
