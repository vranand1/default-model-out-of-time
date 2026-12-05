# A small image that serves the API and the calculator. NOT BUILT OR RUN YET: see "Not verified" in README.md.
#
# Build from the repository root, because the image needs model/ as well as app/:
#
#   docker build -f app/Dockerfile -t pdapp .
#   docker run --rm -p 8000:8000 -e SEC_CONTACT -e ANTHROPIC_API_KEY pdapp
#
# Both settings are optional and are passed through from your shell; nothing secret is written into the image.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/app

# Only the four packages the server needs, at the versions pinned in requirements.txt (used as a constraints file,
# so pandas, pyarrow and pytest stay out of the image).
COPY app/requirements.txt ./requirements.txt
RUN pip install -c requirements.txt fastapi uvicorn httpx anthropic

# The package finds the model two folders above its own files: /srv/app/pdapp -> /srv/model.
COPY model/transforms.csv model/coefficients.csv /srv/model/
COPY app/pdapp ./pdapp
COPY app/calculator ./calculator

RUN useradd --system --no-create-home pdapp
USER pdapp

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]

CMD ["python", "-m", "pdapp", "serve", "--host", "0.0.0.0", "--port", "8000"]
