# Reproducible container: pinned base image + fully pinned requirements.txt
FROM python:3.12.8-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLBACKEND=Agg

WORKDIR /app
COPY requirements.txt .
RUN pip install --root-user-action=ignore -r requirements.txt

COPY . .
# The build fails if any test or invariant fails.
RUN python -m pytest -p no:cacheprovider

CMD ["python", "run.py"]
