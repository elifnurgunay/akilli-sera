#!/bin/sh
# Mosquitto açılışı: .env'den gelen şifrelerle şifre dosyasını üretir, ACL'i kopyalar,
# dosya izinlerini daraltır ve broker'ı başlatır. Şifreler hiçbir dosyada düz metin durmaz.
set -eu

DATA=/mosquitto/data
PASSWD="$DATA/passwd"
rm -f "$PASSWD"
CREATE="-c"   # ilk kullanıcı dosyayı oluşturur, sonrakiler ekler

add_user() {
  user="$1"
  pass="$2"
  if [ -z "$pass" ]; then
    echo "UYARI: '$user' için şifre tanımlı değil, kullanıcı oluşturulmadı" >&2
    return
  fi
  mosquitto_passwd $CREATE -b "$PASSWD" "$user" "$pass"
  CREATE=""
}

add_user simulator    "${MQTT_PASS_SIMULATOR:-}"
add_user rule-engine  "${MQTT_PASS_RULE_ENGINE:-}"
add_user digital-twin "${MQTT_PASS_DIGITAL_TWIN:-}"
add_user storage      "${MQTT_PASS_STORAGE:-}"
add_user api          "${MQTT_PASS_API:-}"
add_user dev          "${MQTT_PASS_DEV:-}"

if [ ! -f "$PASSWD" ]; then
  echo "HATA: hiçbir MQTT kullanıcısı oluşturulamadı (.env'deki MQTT_PASS_* satırları?)" >&2
  exit 1
fi
cp /mosquitto/config/acl "$DATA/acl"
chown mosquitto:mosquitto "$PASSWD" "$DATA/acl"
chmod 0700 "$PASSWD" "$DATA/acl"

exec mosquitto -c /mosquitto/config/mosquitto.conf