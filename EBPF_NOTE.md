# What Is eBPF and How It Works

This note explains eBPF in simple terms, with examples tied to this PoC.

## 1. What Is eBPF

eBPF stands for **extended Berkeley Packet Filter**.

At a high level, eBPF lets you run small, safe programs inside the Linux kernel without changing kernel source code or loading traditional kernel modules.

You can use it to observe or influence system behavior for:
- Observability (metrics, tracing, profiling)
- Networking (packet filtering, traffic policies)
- Security (runtime policy checks)

In this project, we use eBPF for **observability**.

## 2. Why eBPF Is Powerful

Traditional monitoring often needs:
- App-level instrumentation (code changes), or
- Heavy sampling tools, or
- Kernel modules with high risk

eBPF gives a middle path:
- Deep kernel visibility
- Low overhead when done correctly
- No app code changes
- Strong safety model via verification

## 3. Core eBPF Building Blocks

### Program

A small function attached to a kernel event source.

### Hook point

Where program runs, for example:
- Tracepoints (stable kernel events)
- kprobes (kernel function entry/exit)
- Uprobes (user-space function entry/exit)
- Networking hooks (XDP, TC, cgroup)

### Maps

Shared key-value storage used to pass data between kernel and user space.

### User-space loader/runtime

Loads the eBPF program, attaches hooks, and reads data from maps or ring buffers.

## 4. How Safety Works

eBPF is designed to be safe:
- A kernel **verifier** checks every program before loading
- Program must terminate (no unbounded loops in unsupported contexts)
- Memory access must be valid and bounded
- Only allowed helpers and actions are permitted per program type

If checks fail, kernel rejects the program.

## 5. Execution Model in Practice

Typical flow:

1. Write eBPF logic (C/CO-RE style, or higher-level tools like `bpftrace`)
2. Load and attach to hook point
3. Kernel runs program when event happens
4. Program updates map counters or emits events
5. User-space reads data and exports it to monitoring systems

## 6. How This PoC Uses eBPF

In this PoC:

1. `exporter/bpftrace/file_open.bt` attaches to `tracepoint:syscalls:sys_enter_openat`
2. Every file-open syscall increments `@opens[comm]`
3. Every 5 seconds, `bpftrace` prints and clears aggregated counts
4. `exporter/exporter.py` parses lines and updates Prometheus metrics
5. Prometheus scrapes metrics and Grafana visualizes them

So, this is the exact path:

`Kernel event -> eBPF aggregation -> exporter -> Prometheus -> Grafana`

## 7. What `comm` Means in Our Metric

Metric example:

`ebpf_file_open_events_total{comm="bash"}`

- `comm` is the process name seen by kernel
- It is useful for quick attribution
- It is short and not globally unique

For production, you often add richer labels (pid, cgroup/container ID, executable path, namespace).

## 8. bpftrace vs libbpf (Important)

This PoC uses `bpftrace` because it is fast to demo and easy to understand.

For production-grade systems, teams often move to libbpf/CO-RE based exporters for:
- Better control over data formats and performance
- Stronger compatibility strategy
- Better packaging/versioning

## 9. Limits of This Demo

- Focuses on one syscall signal (`openat`)
- Parses text output from `bpftrace` (simple but not the most efficient)
- Uses privileged container and host PID namespace

These trade-offs are intentional to keep the learning curve low.

## 10. Quick Mental Model

If you remember one thing, remember this:

**eBPF is event-driven kernel code + safe verification + map-based data sharing.**

That makes it ideal for real-time, low-overhead system telemetry.
