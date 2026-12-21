# Mimari Karar Kayıtları (ADR)

Her önemli mimari karar kısa bir dosyada kayıt altına alınır: bağlam, karar, alternatifler, sonuçlar.
Kararı değiştirmek için eskisini silmeyin; yeni ADR yazıp eskisinin durumunu "Yerini aldı: ADR-00XX" yapın.

| No | Karar | Durum | Savunan |
|---|---|---|---|
| [0001](0001-python.md) | Dil olarak Python | Kabul | Herkes |
| [0002](0002-mqtt-olay-yolu.md) | Modüller arası iletişim MQTT (Pub/Sub) | Kabul | Herkes |
| [0003](0003-contract-first.md) | Contract-first: JSON Schema ile mesaj sözleşmesi | Kabul | Herkes |
| [0004](0004-lambda-kappa.md) | Lambda katmanları, Kappa tarzı tek akış | Kabul | Kişi 2 + Kişi 4 |
| [0005](0005-timescaledb.md) | Zaman serisi DB: TimescaleDB | Kabul | Kişi 4 |
| [0006](0006-json-kural-motoru.md) | Kendi JSON tabanlı kural motorumuz | Kabul | Kişi 2 |
| [0007](0007-bellek-ici-dijital-ikiz.md) | Dijital ikiz bellekte, tek süreçte | Kabul | Kişi 3 |
| [0008](0008-monorepo.md) | Tek repo (monorepo), modül başına klasör ve sahip | Kabul | Herkes |
| [0009](0009-manuel-mod-ikizde.md) | Otomatik/Manuel mod dijital ikizde uygulanır | Kabul | Kişi 3 |
| [0010](0010-api-katmani.md) | İnce API katmanı (FastAPI) + tek admin girişi (JWT) | Kabul | Kişi 3 |
| [0011](0011-kurallar-db-mqtt-dagitim.md) | Kurallar DB'de, motora MQTT (retained) ile dağıtılır | Kabul | Kişi 2 |
| [0012](0012-react-dashboard.md) | Ana arayüz React, Grafana opsiyonel | Kabul | Kişi 1 |
| [0013](0013-histerezis-ve-oncelik.md) | Titreşim önleme (forSec + histerezis) ve öncelik hakemi | Kabul | Kişi 2 |
| [0014](0014-verim-analizi-asamali.md) | Verim analizi: önce iklim kıyası, sonra ML | Kabul | Kişi 4 |
| [0015](0015-urune-ozel-hedefler.md) | Hedef aralıkları ve varsayılan kurallar ürüne özel | Kabul | Herkes |
