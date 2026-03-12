# eBPF Monitoring PoC with Prometheus + Grafana

This project is a **quick, hands-on proof of concept** to understand how eBPF-generated telemetry can flow into the Prometheus stack.

You will run:
- A small **eBPF collector** (`bpftrace`) to observe `openat` syscalls
- A tiny **Python exporter** exposing Prometheus metrics on `/metrics`
- **Prometheus** to scrape those metrics
- **Grafana** with a pre-provisioned dashboard

The goal is to help you grasp the concept quickly and have a working demo you can show.

If you want the concept explained first, read `EBPF_NOTE.md`.

## 1. What We Built

Data path:

1. `bpftrace` script listens to `tracepoint:syscalls:sys_enter_openat`
2. Every 5 seconds, it prints process-level file-open counts (`@opens[comm]`)
3. Python exporter parses that output
4. Exporter publishes Prometheus metrics at `:2112/metrics`
5. Prometheus scrapes exporter every 5 seconds
6. Grafana visualizes totals and rates

## 2. Repository Structure

```text
.
├─ docker-compose.yml
├─ Dockerfile
├─ exporter/
│  ├─ exporter.py
│  ├─ requirements.txt
│  └─ bpftrace/
│     └─ file_open.bt
├─ prometheus/
│  └─ prometheus.yml
└─ grafana/
   ├─ dashboards/
   │  └─ ebpf-overview.json
   └─ provisioning/
      ├─ dashboards/
      │  └─ dashboard.yml
      └─ datasources/
         └─ datasource.yml
```

## 3. Component Walkthrough

### 3.1 `exporter/bpftrace/file_open.bt`

```bpftrace
tracepoint:syscalls:sys_enter_openat
{
  @opens[comm] = count();
}

interval:s:5
{
  print(@opens);
  clear(@opens);
}
```

- Hooks kernel tracepoint for file-open syscall entry
- Aggregates counts by `comm` (process name)
- Emits and clears counters every 5 seconds

### 3.2 `exporter/exporter.py`

Key behavior:
- Starts Prometheus HTTP endpoint on port `2112`
- Launches `bpftrace /app/exporter/bpftrace/file_open.bt`
- Parses lines like `@opens[curl]: 12`
- Updates metrics:
  - `ebpf_file_open_events_total{comm="..."}` (Counter)
  - `ebpf_exporter_last_update_unix` (Gauge)

### 3.3 `prometheus/prometheus.yml`

- Scrape interval: `5s`
- Targets:
  - `ebpf-exporter:2112`
  - `127.0.0.1:9090` (Prometheus self-scrape)

### 3.4 Grafana provisioning

- `grafana/provisioning/datasources/datasource.yml`: auto-adds Prometheus datasource
- `grafana/provisioning/dashboards/dashboard.yml`: auto-loads JSON dashboards from mounted path
- `grafana/dashboards/ebpf-overview.json`: prebuilt dashboard:
  - Total file open events (`sum(ebpf_file_open_events_total)`)
  - File open rate (`sum(rate(ebpf_file_open_events_total[1m]))`)

### 3.5 Container packaging

- `Dockerfile` builds exporter image on Ubuntu 24.04
- Installs `bpftrace`, `python3`, `prometheus-client`
- Entrypoint: `python3 /app/exporter/exporter.py`

### 3.6 Orchestration (`docker-compose.yml`)

Defines 3 services:
- `ebpf-exporter` (privileged, `pid: host`, mounts `/sys`, `/lib/modules`, `/usr/src`)
- `prometheus` on `9090`
- `grafana` on `3000` (admin/admin)

## 4. Prerequisites

## Required

- Docker Engine + Docker Compose plugin
- Linux kernel with eBPF/tracepoint support
- Permission to run privileged containers

## Windows note

Because eBPF depends on the Linux kernel, this PoC is best run in:
- Native Linux machine, or
- WSL2 Ubuntu with Docker Engine running inside WSL

It may not work reliably with all Docker Desktop setups due to kernel and privilege boundaries.

## 5. Run the PoC

From project root:

```bash
docker compose up --build -d
```

Check service status:

```bash
docker compose ps
```

Watch exporter logs:

```bash
docker compose logs -f ebpf-exporter
```

You should see `bpftrace` output lines periodically when file-open activity exists.

## 6. Validate End-to-End

### 6.1 Trigger file-open activity

Run this on host repeatedly:

```bash
for i in $(seq 1 20); do cat /etc/hosts > /dev/null; done
```

Alternative:

```bash
ls -R /usr > /dev/null
```

### 6.2 Check exporter metrics

Open:
- `http://localhost:2112/metrics`

Look for:
- `ebpf_file_open_events_total{comm="..."}`
- `ebpf_exporter_last_update_unix`

### 6.3 Check Prometheus

Open:
- `http://localhost:9090/targets` -> confirm `ebpf-exporter` is `UP`
- `http://localhost:9090/graph`

Try queries:

```promql
sum(ebpf_file_open_events_total)
```

```promql
sum by (comm) (rate(ebpf_file_open_events_total[1m]))
```

### 6.4 Check Grafana

Open:
- `http://localhost:3000`
- Login: `admin` / `admin`
- Open dashboard: **eBPF Monitoring PoC** (folder: **eBPF PoC**)

You should see:
- Rising total file-open counter
- Open-rate curve changing with activity

## 7. Demo Script (5-10 min PoC)

1. Explain flow: `Kernel -> eBPF -> Exporter -> Prometheus -> Grafana`
2. Show `docker compose ps`
3. Open Grafana dashboard baseline
4. Generate host file-open activity
5. Refresh dashboard and show rate increase
6. Open `/metrics` to show raw metric labels by process (`comm`)
7. Open Prometheus query page and run `sum by (comm) (rate(...))`

## 8. Troubleshooting

### `bpftrace` fails to start

- Ensure privileged container is allowed
- Ensure `/sys` and kernel headers/modules mounts are available
- Check logs:

```bash
docker compose logs ebpf-exporter
```

### Exporter up but no events

- Generate stronger host activity (`find /usr -type f | head -n 1000 > /dev/null`)
- Verify tracepoint exists on kernel
- Confirm `pid: host` is effective in your environment

### Prometheus target down

- Check exporter container health/logs
- Verify port `2112` is listening in container

### Grafana empty panels

- Ensure Prometheus datasource is provisioned
- Query Prometheus directly first to confirm data
- Wait 1-2 scrape intervals (`~10s`) after startup

## 9. Stop and Clean Up

Stop services:

```bash
docker compose down
```

Stop and remove volumes:

```bash
docker compose down -v
```

## 10. Why This PoC Is Good for Learning

- Uses a real kernel signal (`sys_enter_openat`) via eBPF
- Minimal code footprint, easy to read end-to-end
- Production-style monitoring path (exporter + Prometheus + Grafana)
- Easy to extend with additional probes/metrics

## 11. Next Enhancements

- Add more probes: process exec, TCP connect, DNS, syscall latency
- Add labels like PID/cgroup/container metadata
- Export histograms for latency instead of only counters
- Replace parser with structured perf-event ring buffer approach
- Add alert rules in Prometheus/Grafana
