FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
ENV SILICONIQ_DATA_DIR=/data SILICONIQ_DB_PATH=/data/siliconiq.db SILICONIQ_SIGNING_KEY=/data/passport-ed25519.pem
EXPOSE 8000
CMD ["sh", "-c", "alembic -c alembic.ini upgrade head && uvicorn siliconiq.app:app --host 0.0.0.0 --port 8000"]
