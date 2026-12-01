import os

SCRAPER_API_KEY = "clave-de-prueba-scraper"
DOCS_USER = "docs-prueba"
DOCS_PASSWORD = "docs-clave-prueba"
HMAC_SECRET = "secreto-de-prueba-iautos"

os.environ["SCRAPER_API_KEY"] = SCRAPER_API_KEY
os.environ["DOCS_USER"] = DOCS_USER
os.environ["DOCS_PASSWORD"] = DOCS_PASSWORD
os.environ["WEBHOOK_HMAC_SECRET"] = HMAC_SECRET
os.environ["WEBHOOK_SOAT_URL"] = "https://receptor.test/api/v1/soat/webhook"
os.environ["WEBHOOK_MTC_URL"] = "https://receptor.test/api/v1/revision-tecnica/webhook"
os.environ["CORS_ORIGINS"] = ""
os.environ["CAPSOLVER_API_KEY"] = "CAP-PRUEBA"
