FROM python:3.15.3-slim-trixie
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt
COPY controls controls
RUN printf '#!/bin/sh\nexec python -m controls.cli "$@"\n' > /usr/local/bin/faults \
    && chmod 755 /usr/local/bin/faults \
    && install -d -o nobody /state
USER nobody
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "controls.daemon"]
