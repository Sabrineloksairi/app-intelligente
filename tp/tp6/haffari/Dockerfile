# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

FROM python:3.11-slim

WORKDIR /app

# Les bibliothèques d'abord : cette étape lente reste en cache tant que requirements-docker.txt ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# Le code ensuite : il change souvent, donc il vient après
COPY maintai ./maintai
COPY ui ./ui

# Le modèle et les données arrivent au lancement, par des volumes
ENV MAINTAI_MODELS_DIR=/app/models
ENV MAINTAI_DATA_PATH=/app/data/sensors.csv

EXPOSE 8000
# 0.0.0.0 : écouter sur toutes les adresses, sinon l'API serait injoignable depuis le PC
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]