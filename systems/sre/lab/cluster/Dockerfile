# 小服務的映像檔。在 lab/ 底下建：docker build -f cluster/Dockerfile -t kaiyan/svc:v1 .
FROM python:3.13-alpine
WORKDIR /app
COPY srelab ./srelab
USER 65532:65532
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-m", "srelab.svc", "--host", "0.0.0.0", "--port", "8080"]
