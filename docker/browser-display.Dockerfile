FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY docker/browser-constraints.txt ./browser-constraints.txt
RUN pip install --no-cache-dir -c browser-constraints.txt .
USER 65534:65534
EXPOSE 8097
ENTRYPOINT ["python", "-m", "backyard_birds.browser_service"]
