"""Respaldo diario (RNF-07):  python respaldo.py
Necesita pg_dump (viene con PostgreSQL) y mongodump (MongoDB Database Tools) en el PATH."""
import os
import shutil
import subprocess
import sys
from datetime import datetime

from app import config

carpeta = config.BACKEND / "respaldos" / datetime.now().strftime("%Y-%m-%d_%H%M")
carpeta.mkdir(parents=True, exist_ok=True)
fallos = 0

for nombre, comando in [
    ("PostgreSQL", ["pg_dump", "-h", config.DB_HOST, "-p", str(config.DB_PORT), "-U", config.DB_USER,
                    "-F", "c", "-f", str(carpeta / "rgbeauty.dump"), config.DB_NAME]),
    ("MongoDB", ["mongodump", f"--uri={config.MONGO_URL}", f"--db={config.MONGO_DB}",
                 f"--out={carpeta / 'mongo'}"]),
]:
    if not shutil.which(comando[0]):
        print(f"{nombre}: no se encontró {comando[0]} en el PATH.")
        fallos += 1
        continue
    resultado = subprocess.run(comando, env={**os.environ, "PGPASSWORD": config.DB_PASSWORD})
    fallos += resultado.returncode != 0
    print(f"{nombre}: {'OK' if resultado.returncode == 0 else 'ERROR'}")

print("Respaldo en", carpeta)
sys.exit(1 if fallos else 0)
