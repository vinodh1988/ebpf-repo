#!/usr/bin/env python3
import re
import subprocess
import threading
import time
from typing import Dict

from prometheus_client import Counter, Gauge, start_http_server

OPEN_EVENTS = Counter(
    "ebpf_file_open_events_total",
    "File open events collected from eBPF (bpftrace)",
    ["comm"],
)

LAST_SCRAPE = Gauge(
    "ebpf_exporter_last_update_unix",
    "Unix timestamp for last successful bpftrace parse",
)

LINE_RE = re.compile(r"@opens\[(?P<comm>.+?)\]:\s+(?P<count>\d+)")


class Collector:
    def __init__(self, script_path: str) -> None:
        self.script_path = script_path
        self._values: Dict[str, float] = {}
        self._lock = threading.Lock()

    def _update_metric(self, comm: str, count: float) -> None:
        with self._lock:
            self._values[comm] = count
            OPEN_EVENTS.labels(comm=comm).inc(count)
            LAST_SCRAPE.set(time.time())

    def _read_loop(self) -> None:
        while True:
            proc = subprocess.Popen(
                ["bpftrace", self.script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            if not proc.stdout:
                time.sleep(2)
                continue

            for raw in proc.stdout:
                line = raw.strip()
                match = LINE_RE.search(line)
                if not match:
                    continue

                comm = match.group("comm")
                count = float(match.group("count"))
                self._update_metric(comm, count)

            proc.wait()
            time.sleep(2)

    def start(self) -> None:
        thread = threading.Thread(target=self._read_loop, daemon=True)
        thread.start()


def main() -> None:
    start_http_server(2112)
    collector = Collector("/app/exporter/bpftrace/file_open.bt")
    collector.start()

    while True:
        time.sleep(10)


if __name__ == "__main__":
    main()
