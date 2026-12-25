FROM node:24.13.0-alpine3.23 AS page
WORKDIR /page
COPY --from=ui package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --from=ui . .
RUN npm run build

FROM python:3.15.3-slim-trixie AS app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt
RUN install -d -o nobody /state /results
COPY game game
USER nobody
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn", "game.server:app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

FROM app AS test
USER root
COPY requirements-test.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements-test.txt
COPY tests tests
USER nobody
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

# Docker builds the last stage unless told otherwise, so the program comes last.
FROM app
COPY --from=page /page/dist page
