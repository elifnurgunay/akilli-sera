# ADR-0010: İnce API katmanı (FastAPI) ve tek admin girişi (JWT)

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Tarayıcı MQTT'ye ve veritabanına doğrudan bağlanmamalı (güvenlik, sözleşme kontrolü). Dashboard'un kural düzenleme, manuel kontrol, geçmiş ve rapor ihtiyaçları için bir HTTP katmanı gerekiyor. Sistemi tek bir yönetici kullanacak.

## Karar
- `modules/api`: FastAPI ile **ince** bir katman (Backend for Frontend). İş kuralı içermez; MQTT'ye `sera_common` ile doğrulanmış mesaj yayınlar, DB'den repository'ler üzerinden okur. Canlı veri WebSocket ile itilir.
- Router'lar verinin sahibi olan kişiye aittir (dikey dilim, bkz. `docs/ROLLER.md`, `CODEOWNERS`).
- Giriş: kullanıcı adı/şifre **ortam değişkeninde** (`ADMIN_USERNAME`, `ADMIN_PASSWORD`), oturum **JWT** (HS256, `JWT_SECRET`, 12 saat). Şifre karşılaştırması `hmac.compare_digest` ile sabit sürelidir.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Tarayıcıdan MQTT over WebSocket | Ek servis yok | Kimlik doğrulama/sözleşme kontrolü tarayıcıya kalır; DB okuma yine gerekir |
| Kullanıcı tablosu + bcrypt + roller | Çok kullanıcıya hazır | İhtiyaç tek admin; ek tablo ve kayıt ekranı gereksiz |
| Oturum çerezi (session) | Token saklamaya gerek yok | Sunucuda oturum durumu; WebSocket ile birlikte daha karmaşık |
| Django | Admin paneli hazır | Ağır; async WebSocket ve OpenAPI için FastAPI daha uygun |

## Sonuçlar
+ OpenAPI dokümanı otomatik (`/docs`) → dashboard ↔ API sözleşmesi.
+ DI sayesinde API testleri DB ve broker olmadan çalışır (`tests/fakes.py`).
− Token tarayıcıda (localStorage) saklanır; XSS'e karşı React'in otomatik kaçışı ve CSP'ye güveniyoruz. Rol gerekirse `require_role` eklenir.
