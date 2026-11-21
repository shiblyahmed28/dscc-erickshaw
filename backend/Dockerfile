# Backend image (Python 3.14, ADR-018). REQS selects requirements/<name>.txt (dev|prod).
FROM python:3.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# GeoDjango libs, psql client libs, curl (healthcheck), WeasyPrint deps (PDF cards, plates, certificates).
RUN apt-get update && apt-get install -y --no-install-recommends \
      gdal-bin libgdal-dev libgeos-dev libproj-dev binutils libpq5 curl \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b fonts-noto-core \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 app
WORKDIR /app

ARG REQS=dev
COPY requirements/ requirements/
RUN pip install -r requirements/${REQS}.txt

COPY --chown=app:app . .
RUN chmod +x docker/entrypoint.sh
USER app
EXPOSE 8000
ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
