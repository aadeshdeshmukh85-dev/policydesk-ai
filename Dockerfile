FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CG_DATA=/workspace/data
WORKDIR /workspace
COPY requirements*.txt ./
RUN python -m pip install --no-cache-dir -r requirements-extras.txt \
    && useradd --create-home --uid 10001 lab \
    && mkdir /workspace/data && chown lab:lab /workspace/data
COPY app/ ./app/
COPY policies/ ./policies/
USER lab
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
 CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["python","-m","uvicorn","app.main:create_app","--factory","--host","0.0.0.0","--port","8000","--no-access-log","--no-proxy-headers"]
