import os

# TestClient usa el host "testserver"; en producción solo se admiten los locales.
os.environ.setdefault("COTA_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1],testserver")
os.environ.setdefault("COTA_RATE_LIMIT", "0")
