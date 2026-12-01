import os
import sys

import requests

crudo = os.environ.get("PROXY_PRUEBA", "").strip()
partes = crudo.split(":", 3)
if len(partes) != 4:
    print("Defina PROXY_PRUEBA con el formato host:puerto:usuario:clave")
    sys.exit(1)

host, port, username, password = partes
proxy = f"http://{username}:{password}@{host}:{port}"
proxy_dict = {"http": proxy, "https": proxy}

print(f"Probando el proxy {host}:{port}...")

try:
    response = requests.get("https://api.ipify.org", proxies=proxy_dict, timeout=15)
    print("IP de salida:", response.text)
except requests.exceptions.ProxyError:
    print("Error de proxy (credenciales o sesion invalidas)")
except requests.exceptions.ReadTimeout:
    print("Tiempo de espera agotado")
except Exception as e:
    print("Error:", type(e).__name__)
