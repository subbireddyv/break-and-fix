FROM python:3.15.3-slim-trixie AS app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt
COPY fixes fixes
RUN printf '#!/bin/sh\nexec python -m fixes.cli "$@"\n' > /usr/local/bin/approve \
    && chmod 755 /usr/local/bin/approve \
    && install -d -o nobody /decisions /run/fixes
USER nobody
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn", "fixes.server:create_app", "--factory", "--uds", "/run/fixes/fixes.sock", "--no-access-log"]

FROM app AS test
USER root
COPY requirements-test.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements-test.txt
COPY tests tests
USER nobody
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

# Docker builds the last stage unless told otherwise, so the program comes last.
FROM app
