# syntax=docker/dockerfile:1
# One image for every Absaroka participant; compose picks the module each container runs.
FROM python:3.13-slim
WORKDIR /app
# If your network re-signs HTTPS (a corporate proxy), pass its CA as a build secret:
#   docker build --secret id=extra_ca,src=/path/to/ca.pem .
COPY requirements.txt .
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install --no-cache-dir -r requirements.txt
COPY abx ./abx
COPY portal ./portal
COPY data ./data
ENV ABX_DATA=/var/abx PYTHONUNBUFFERED=1
# On its own, the image runs the whole exchange with the reference router in one Python process: one public
# port for the portal and filing API, seeded on first start, small enough for a 512 MB machine.
# The X-Road compose file runs each participant in its own container instead.
ENV ABX_HOST=0.0.0.0
EXPOSE 8000
CMD ["python", "-m", "abx.run", "--one-process"]
