FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       bpftrace \
       python3 \
       python3-pip \
       ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY exporter/requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r /app/requirements.txt

COPY exporter /app/exporter

EXPOSE 2112
ENTRYPOINT ["python3", "/app/exporter/exporter.py"]
