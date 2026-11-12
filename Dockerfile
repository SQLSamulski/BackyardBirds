FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

USER 65534:65534
EXPOSE 8080 8765
ENTRYPOINT ["python", "-m", "backyard_birds.admin"]
