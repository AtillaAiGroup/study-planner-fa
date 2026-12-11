FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .

ENV ATILLAI_STUDY_DB=/data/study-planner.db
VOLUME ["/data"]
EXPOSE 8000

# Seed demo data on first run (no-op if the database already has data), then serve.
CMD ["sh", "-c", "atillai-study demo && atillai-study serve --host 0.0.0.0 --port 8000"]
