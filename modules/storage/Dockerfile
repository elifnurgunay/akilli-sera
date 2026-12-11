FROM python:3.12-slim
WORKDIR /app
COPY common /app/common
COPY contracts /app/contracts
RUN pip install --no-cache-dir /app/common
COPY modules/storage /app/module
WORKDIR /app/module
RUN pip install --no-cache-dir -r requirements.txt
ENV SERA_CONTRACTS_DIR=/app/contracts PYTHONUNBUFFERED=1
CMD ["python", "-m", "ingestor.main"]
