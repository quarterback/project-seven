# syntax=docker/dockerfile:1
# One image for every Absaroka participant; compose picks the module each container runs.
FROM python:3.13-slim
WORKDIR /app
# If your network re-signs HTTPS (a corporate proxy), pass its CA as a build secret:
#   docker build --secret id=extra_ca,src=/path/to/ca.pem .
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "httpx>=0.27" "pyjwt>=2.8"
COPY abx ./abx
COPY portal ./portal
COPY data ./data
ENV ABX_DATA=/var/abx PYTHONUNBUFFERED=1
