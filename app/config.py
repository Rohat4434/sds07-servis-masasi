"""Uygulama yapılandırması. Tüm değerler ortam değişkenleriyle değiştirilebilir."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = os.environ.get("SDS_DB_PATH", str(BASE_DIR / "servicedesk.db"))

# SLA kontrolünün arka planda kaç saniyede bir çalışacağı (0 = kapalı)
SLA_CHECK_INTERVAL_SECONDS = int(os.environ.get("SDS_SLA_INTERVAL", "60"))

# Anket bağlantılarında kullanılacak adres
BASE_URL = os.environ.get("SDS_BASE_URL", "http://localhost:8000")

# Eskalasyon seviyelerinde bilgilendirilecek kişiler (ISO 9001 madde 5.3 - roller ve sorumluluklar)
ESCALATION_CONTACTS = {
    1: os.environ.get("SDS_L2_LEAD", "l2-takim-lideri@kurum.local"),
    2: os.environ.get("SDS_SD_MANAGER", "servis-masasi-muduru@kurum.local"),
    3: os.environ.get("SDS_IT_DIRECTOR", "bt-direktoru@kurum.local"),
}

QUALITY_TEAM = os.environ.get("SDS_QUALITY_TEAM", "kalite-ekibi@kurum.local")

# Yönetim (Ayarlar) ekranı ve SLA politikası API'si için yetkili kullanıcı (ISO 9001 madde 5.3 / 7.5.3).
# Demo varsayılanlarıdır; gerçek kurulumda mutlaka ortam değişkenleriyle değiştirilmelidir.
ADMIN_USER = os.environ.get("SDS_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("SDS_ADMIN_PASSWORD", "sds07-admin")
