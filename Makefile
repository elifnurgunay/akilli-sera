# Kısayollar (Windows'ta komutları elle çalıştırabilirsiniz)
.PHONY: setup env infra up down reset test contracts lint tail web coverage sonar-up sonar lock

setup:            ## sanal ortam + bağımlılıklar
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

env:              ## .env oluştur (şifreler rastgele üretilir, git'e girmez)
	python tools/make_env.py

infra:            ## sadece broker + db
	docker compose up -d mosquitto timescaledb

up:               ## tüm sistem → http://localhost:8080
	docker compose up --build

down:
	docker compose down

reset:            ## veritabanını sıfırla (init.sql değişince gerekli)
	docker compose down -v

contracts:        ## örnek mesajlar şemaya uyuyor mu?
	python tools/validate_samples.py

lint:
	ruff check .

test: contracts   ## her modülün testleri
	cd modules/simulator    && python -m pytest -q
	cd modules/rule_engine  && python -m pytest -q
	cd modules/digital_twin && python -m pytest -q
	cd modules/storage      && python -m pytest -q
	cd modules/api          && python -m pytest -q

web:              ## dashboard'u geliştirme modunda aç → http://localhost:5173
	cd web && npm install && npm run dev

tail:
	python tools/mqtt_tail.py

coverage:         ## testleri kapsam raporuyla çalıştır → coverage/*.xml (SonarQube okur)
	mkdir -p coverage
	cd modules/simulator    && python -m pytest -q --cov=sim      --cov-report=xml:../../coverage/simulator.xml
	cd modules/rule_engine  && python -m pytest -q --cov=engine   --cov-report=xml:../../coverage/rule_engine.xml
	cd modules/digital_twin && python -m pytest -q --cov=twin     --cov-report=xml:../../coverage/digital_twin.xml
	cd modules/storage      && python -m pytest -q --cov=ingestor --cov-report=xml:../../coverage/storage.xml
	cd modules/api          && python -m pytest -q --cov=app      --cov-report=xml:../../coverage/api.xml
	python tools/fix_coverage_paths.py

LOCK = uv pip compile --generate-hashes --universal --python-version 3.12 --no-header --quiet
lock:             ## requirements.txt / common değişince Docker kilit dosyalarını yenile (pip install uv)
	for m in simulator rule_engine digital_twin; do $(LOCK) common/pyproject.toml -o modules/$$m/requirements.lock; done
	for m in api storage; do $(LOCK) common/pyproject.toml modules/$$m/requirements.txt -o modules/$$m/requirements.lock; done

sonar-up:         ## yerel SonarQube sunucusu → http://localhost:9000
	docker compose --profile sonar up -d sonarqube

sonar: coverage   ## yerel taramayı çalıştır (SONAR_TOKEN .env içinde olmalı)
	docker run --rm --env-file .env -e SONAR_HOST_URL=http://host.docker.internal:9000 \
	  --add-host=host.docker.internal:host-gateway -v "$(CURDIR):/usr/src" sonarsource/sonar-scanner-cli
