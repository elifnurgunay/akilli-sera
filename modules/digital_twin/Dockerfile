FROM python:3.12-slim
WORKDIR /app
COPY common /app/common
COPY contracts /app/contracts
RUN pip install --no-cache-dir /app/common
COPY modules/digital_twin /app/module
WORKDIR /app/module
ENV SERA_CONTRACTS_DIR=/app/contracts PYTHONUNBUFFERED=1
CMD ["python", "-m", "twin.main"]
