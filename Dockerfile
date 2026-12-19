# Image de la boîte de réception : serveur FastAPI (serveur.py), même contrat que app.py.
# Python écoute sur 127.0.0.1:8000 et Nginx, dans le même espace réseau, le place derrière lui.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# Seuls les fichiers servis ou importés par serveur.py et app.py entrent dans l'image (voir .dockerignore).
COPY *.py ./
COPY interface/ interface/
# Réponses attendues du test de justesse (bonus 1), lues par evaluation.py.
COPY references/references.json references/

# Utilisateur sans droits.
RUN useradd --system --uid 10001 --no-create-home boite \
 && mkdir /donnees && chown boite /donnees && chmod 700 /donnees
# Seul dossier où l'application écrit : le journal de consommation (volume Docker, voir compose.yaml).
ENV BFIA_DONNEES=/donnees
USER boite

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/', headers={'Host': 'localhost:8000'}), timeout=4)"

CMD ["python", "serveur.py", "--port", "8000"]
