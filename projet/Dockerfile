# Une image pour l'API et l'interface. Le modèle, les journaux et la clé arrivent au lancement.
FROM python:3.11-slim
WORKDIR /app

# Les bibliothèques d'abord : l'étape reste en cache tant que ce fichier ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY livrai ./livrai
COPY ui ./ui
COPY .streamlit ./.streamlit

ENV PYTHONPATH=/app LIVRAI_MODELS_DIR=/app/models LIVRAI_LOG_DIR=/app/logs LIVRAI_INDEX_DIR=/app/index

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://localhost:8000/health', timeout=4)"]
CMD ["uvicorn", "livrai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
