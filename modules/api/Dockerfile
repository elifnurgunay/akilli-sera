FROM python:3.12-slim
# PDF raporlarda Türkçe karakterler için Unicode font
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# Bağımlılıklar kilit dosyasından: sürümler sabit, her paketin hash'i doğrulanır (--require-hashes),
# sadece hazır paket (wheel) kurulur, kurulumda hiçbir script çalışmaz (--only-binary). Yenilemek: make lock
COPY modules/api/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir --only-binary :all: --require-hashes -r /app/requirements.lock
COPY common /app/common
COPY contracts /app/contracts
COPY modules/api /app/module
WORKDIR /app/module
# sera_common pip ile kurulmaz, kaynak klasörden kullanılır (kurulum script'i çalıştırmamak için)
ENV SERA_CONTRACTS_DIR=/app/contracts PYTHONPATH=/app/common PYTHONUNBUFFERED=1
# Servis root olarak değil, yetkisiz bir kullanıcıyla çalışır
RUN useradd --system --uid 10001 --no-create-home sera
USER sera
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
