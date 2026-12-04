# Does a server actually need a server operating system?
## Phase 2 — Research and interpretation guide

Scope: Ubuntu Desktop versus Ubuntu Server 26.04.1 LTS, standard updated installations, identical VirtualBox hardware except the explicitly authorized graphics controllers, identical application, one simulated product-release traffic event, one Windows laptop. The presentation is ten minutes, ending in a local demonstration. No formal benchmark results exist yet. This is a research synthesis and experimental design, not evidence that either OS wins.

Revision 2026-12-04: the owner authorized 26.04.1 LTS / CPython 3.14.4 for both
installed guests. Hypotheses H1–H6 and experimental controls remain unchanged.
References to 24.04 desktop selection and GA/HWE defaults below are historical
background from the original research, not verified statements about 26.04.1.
Record actual 26.04.1 kernels, desktop/session/packages and services; do not infer
an edition-specific scheduler or performance outcome from those older notes.
The owner has now reported successful smoke tests and preliminary pilot counters
on both guests, including 80/s. Full raw pilot artifacts have not been supplied
here, so their latency/coverage/eligibility remain to be checked offline. No
formal findings exist. The owner authorized **three formal pairs (six runs)**
on 2026-12-04, ordered D/S, S/D, D/S. This replaces the original five-pair plan
under a time constraint. Three paired observations have very limited statistical
strength; report individual differences and descriptive summaries, without strong
significance or equivalence claims. Hypotheses and the 300-second event remain.

Graphics revision, also authorized 2026-12-04: Desktop requires **VBoxSVGA** and
Server **VMSVGA** for stable operation, according to the owner. Both retain
128 MiB VRAM and disabled 3D. This is a potential confounding variable, not a
finding that graphics have no impact. Record both controllers and keep them fixed
through pilots/formal trials. Their performance impact is unknown; this design
cannot separate controller effects from OS-edition effects. H1–H6 remain unchanged.

### 1. Research question and hypotheses

Under the same scheduled customer traffic, how do the two default Ubuntu installations differ in completed customer sessions, response time, errors, resource use and recovery? What measured mechanisms are consistent with those differences?

| Prior hypothesis | Operational test or scope disposition |
|---|---|
| H1 Server has more available memory at idle | Compare median MemAvailable during a standardized baseline; record MemTotal as well. |
| H2 Server runs fewer processes and background services | Count processes, threads and running service units using identical definitions; measure idle CPU separately. |
| H3 Light-load performance is similar | Compare session latency and success at the initial plateau. Report effect sizes and variation; a small sample cannot establish equivalence. |
| H4 Server may perform more consistently under contention | Compare peak-phase p95 session latency, success fraction and recovery. Look for supporting CPU/memory/I/O evidence. No guaranteed direction. |
| H5 Removing the desktop environment reduces some differences | Deferred: would require a third configuration or intervention; not a claim this experiment tests. |
| H6 Matching kernels/configurations yields essentially the same fundamental kernel capabilities | Architectural background only; both are Linux, but exact features and behavior depend on version/config. Matched-kernel experiment excluded. Verify observed versions and that the same application works. |

Neither equal performance nor better Desktop results would invalidate the project. We are comparing deployment configurations, not all server and desktop operating systems.

### 2. Course foundation (actual uploaded archive)

Reviewed `os-wmacevoy-fall-2026(2).zip`, including the following texts. The course files are private course context; do not publish or redistribute the archive or copy its code to the new repository without authorization. Cite paths and question numbers in the presentation.

| Source in archive | What it actually covers | Application to the experiment |
|---|---|---|
| `exams/exam1.md`, Q1–2, 5–6, 9, 11, 14–18 | Process creation and copy-on-write; threads vs cores; scheduling and preemption; kernel calls; process vs thread use; virtual address space; why many processes need not make a system slow | Explain worker architecture, concurrency and why process count alone is weak evidence of overhead. |
| `fork/forkexec.c`, `fork/child.c` (presence confirmed) | Course process-creation example; the exam and syscall README explicitly discuss fork/exec | Connect the pre-fork worker architecture to the process model; do not claim Gunicorn must exec after each fork. |
| `thread/README.md` | Factory simulation: workers sleep on condition variables when waiting instead of polling; C/C++/Python synchronization variants | Explain runnable vs blocked work, and how locks or shared resources can limit throughput. |
| `process/README.md` | `memmap.c` shows text, rodata, globals, heap, stack, and address space layout; comparable execution environments are emphasized | Explain why virtual memory size is not physical RAM and why hardware/configuration controls matter. |
| `syscall/README.md` | Privilege boundary, raw calls, costs of crossing it, vDSO and stable Linux syscall ABI | Explain network and file system calls; do not reuse the course's Mac syscall timing as VM evidence. |
| `mem/README.md` | Identical input sequences and checked answers across language/container benchmarks; distinguishes instrumentation from timed work | Borrow reproducibility and output validation principles, not its best-of-repetitions summary policy; no separate CPU benchmark. |

The material does not establish the performance of Ubuntu Desktop or Server. External sources below extend the course material; the final data must come from our VMs.

### 3. What differs between the default installations?

Both are general-purpose Linux-based distributions from the same Ubuntu release family. Applications interact with kernel interfaces (process creation, scheduling, memory mapping, files, sockets) via user-space libraries. A graphical desktop is user-space software, not the kernel; a server process need not depend on a display server. Server installation media generally omit the desktop session. The Desktop 24.04 release notes describe GNOME and a minimal default application selection, with an extended option. Use the normal default selection rather than assuming older releases' bundled applications. [R1, R2]

There is an important independent-variable distinction: Canonical documents that Desktop 24.04 tracks the Hardware Enablement (HWE) kernel, while Server defaults to General Availability (GA), with HWE available optionally. HWE tracks newer kernels for hardware support; it does not imply Desktop is inherently faster or slower. Default selections and updates can produce different kernel builds. Record `uname -r`, package versions, `/boot/config-$(uname -r)` if available, `/proc/cmdline`, installed/running services, and swap. Do not force matched kernels. [R1]

The default install is therefore a bundle of possible influences: kernel build, desktop session, default services, swap, package selection and policies. These are part of the treatment, not independently manipulated variables. A result cannot identify the causal contribution of GNOME or a scheduler change in isolation. The same distro release does not guarantee identical configuration or kernel; matching app dependencies and VM hardware is essential. Keep the Desktop session logged in and idle; no web browser or terminal workload inside it during formal tests. No tuning of either edition.

### 4. From a customer to an operating system resource

Host k6 schedules a simulated customer → VirtualBox host-only Ethernet → guest TCP socket → Gunicorn worker → Flask application logic → response through the guest network stack → k6 records outcome. At launch, more sessions enter this path; a worker that is busy or blocked cannot immediately perform all pending work.

Gunicorn's pre-fork model uses a managing process and child workers. A threaded worker can handle multiple requests concurrently; a worker process is not a CPU core. Use the same worker type, worker count, thread count, backlog and timeout. A worker pool is an application-layer resource limit; more waiting requests do not necessarily create more runnable Linux tasks. The Flask development server and an additional proxy are unnecessary. NGINX would be technically relevant to event-driven I/O but adds a layer whose caching, buffering and worker model could confound this question. Exclude it. [R3, R4]

Linux provides socket operations such as `listen`, `accept`, read/receive and write/send. Kernel socket queues can hold pending connections; a bounded backlog may cause failed or delayed connection attempts. Request latency can include client connection delays, queueing, app execution and response transfer. Do not infer exact time spent in any kernel function from end-to-end HTTP latency. Do not enable per-request tracing or verbose logs during measured runs. [R4, R9]

The workload is intentionally a small synthetic product catalog with a reservation preview. It is not a production commerce site. No authentication, real inventory depletion, payment, database or external API. In particular a fixed reservation preview avoids a global database lock becoming the dominant resource and avoids stock depletion changing work between trials. Disk activity will be monitored but this design does not exercise durable transaction throughput; do not claim it does.

### 5. CPU scheduling and contention

A process owns an address space and resources; threads are execution contexts sharing process resources. A scheduler allocates CPU execution to runnable tasks. Preemption allows another task to run without the current task voluntarily yielding. A blocked task waiting on I/O or a condition is not normally consuming CPU while blocked. Context switches are necessary for sharing CPUs; they can add scheduling overhead and disrupt locality, but their count is not a direct measure of wasted time. [R5, course thread and exam materials]

Modern Linux fair scheduling has evolved toward EEVDF (Earliest Eligible Virtual Deadline First), which uses fairness accounting and deadlines to choose eligible runnable tasks. Exact details depend on the observed kernel and scheduling configuration. Do not claim Desktop and Server use different scheduling algorithms by definition, or that Server prioritizes HTTP workers automatically. [R6]

At low demand both editions may have idle virtual CPUs. Extra background processes may be sleeping, so a larger process count can coexist with similar throughput. At peak demand, runnable workers and background tasks may compete for execution. If the workload is CPU constrained, expect high active CPU utilization, a larger runnable-task count and potentially CPU stalls, with declining completion rate or increased latency. A high CPU % alone is not proof of overload; a full worker pool, client cap or application lock may also limit work. In CPython, threads help overlap blocking I/O but the usual GIL limits simultaneous Python bytecode execution within a process; multiple worker processes have independent interpreters. This is why worker configuration must be fixed, not tuned per OS. [R3, R5, R6, R7]

Measure guest CPU user, nice, system, irq, softirq, idle, iowait and steal separately using interval deltas from `/proc/stat`. Normalize aggregate CPU percentages to the capacity of all guest vCPUs (0–100%). Context-switch and runnable-task measurements are system-wide. Keep iowait as contextual evidence, not a direct measurement of disk latency; kernel docs explicitly caution about its accounting. Host Windows scheduling of vCPUs introduces another layer, so guest CPU is not physical-host CPU consumption. [R8, R13]

### 6. Physical and virtual memory

Every process has a virtual address space; a mapped address is not necessarily backed by a resident physical page. Demand paging, sharing and page caching permit useful work without keeping every virtual byte resident. Linux may reclaim clean file cache, write back dirty pages or swap eligible anonymous pages when memory becomes scarce. Reclaim and paging can delay tasks. A desktop session may lower initial available RAM, but that does not guarantee memory stalls at peak. [R5, R8]

Use `MemAvailable`, which estimates RAM available for additional applications without swapping; `MemFree` alone omits reclaimable capacity. `MemTotal - MemAvailable` is estimated unavailable memory, not a literal sum of application RSS. Track SwapTotal and SwapFree, plus `/proc/vmstat` `pswpin`, `pswpout`, and `pgmajfault`. Swap counters are in pages; record page size. Major faults can involve file-backed I/O, not just swap. If measuring application memory, use proportional set size (PSS) from worker/master `smaps_rollup` when accessible, because summing resident set sizes (RSS) can count shared pages repeatedly. Sample PSS less frequently to limit overhead; otherwise label RSS accurately or mark unavailable. [R8]

Expected evidence for a memory-limited workload: low available memory together with rising memory PSI and perhaps reclaim-related faults or swap activity, correlated with latency. Low available memory or a larger RSS by itself does not establish a memory bottleneck. A CPU-bound experiment may show negligible memory pressure. That is a result, not a reason to add a separate memory stress test.

### 7. Network and storage I/O; pressure stall information

Network work may include TCP processing, connection setup, interrupts and data transfer. Guest network bytes are not the number of useful customer requests; record network interface, bytes per second, and TCP connection/queue evidence if accessible. Storage counters record guest block-device work, including background tasks. VirtualBox and the host filesystem may cache I/O; report virtual disk activity, not physical SSD latency unless the host separately measures it. [R4, R8, R13]

Pressure Stall Information (PSI) exposes CPU, memory and I/O delays through `/proc/pressure/{cpu,memory,io}`. A `some` value represents periods where at least one task experiences resource-related stalls; `full` for memory/I/O represents all non-idle tasks stalling together. System-level CPU `full` is not meaningful and must not be interpreted. Use differences in cumulative microseconds divided by measured elapsed microseconds, multiplied by 100, for interval stall percentages. Retain `avg10`, `avg60`, `avg300` and totals as raw context. Missing metrics are missing, not zero. [R10]

PSI helps distinguish busy resources from actual delayed work. High latency with low guest PSI can reflect a full application worker pool, serialization, TCP queues or host scheduling, rather than proving a particular guest kernel mechanism. Avoid causal claims from time alignment alone. Use multiple signals and acknowledge alternatives.

### 8. Simulating a release day and interpreting capacity

A fixed number of virtual users who wait for prior responses creates a closed-loop workload. When the server slows down, that model automatically sends fewer arrivals. The launch requires an open model: arrivals continue to be scheduled even during overload. k6's `ramping-arrival-rate` executor provides this behavior, subject to the availability of virtual users and host resources. `dropped_iterations` records scheduled iterations that were not started; drops are not HTTP responses and can reflect generator limits or long-running sessions. [R11]

One iteration = one customer session, not one HTTP request. Four sequential HTTP operations mean session arrivals and request throughput differ, and actual request mix may vary when sessions fail. Count session starts, completions, correctness failures, interruptions, and drops explicitly. Successful work, not just response count, is the outcome. Measure wall-clock session duration including connection and sequential request time; k6's `http_req_duration` excludes initial connection setup and is a useful secondary metric, not full user-experience latency. [R9, R11, R12]

Queueing intuition: in a stable interval, the mean in-flight population is approximately arrival rate × mean time in system (Little's law, for consistent system boundaries). As service time or queueing increases, more VUs are needed to maintain the scheduled rate. During a rapidly changing overloaded launch, do not apply a steady-state formula to an entire trial or treat it as a capacity prediction. Use it only as a rough sizing intuition for the generator.

Pilot both guests using the same fixed session logic; define sustainable arrivals by the predeclared latency, correctness, and generator criteria in the implementation specification. Set common reference capacity C to the lower observed sustainable rate. The formal profile runs from low load to approximately 150% of C and back, identically for both. Do not set different rates for each OS. A peak above the weaker configuration's reference is not a guarantee that both guests are overloaded; this is part of the comparison.

The scale model represents relative traffic intensity rather than a linear hardware or customer-population conversion. A 4 GiB VM does not predict one-sixteenth of a 64 GiB server's throughput. Caching, network, topology, hardware and application bottlenecks differ. No industry-wide capacity extrapolation, production-scale traffic validation or claim that a synthetic session equals a real customer.

### 9. Virtualization and benchmarking validity

VirtualBox NAT is for preparation; host-only networking carries the experiment and SSH/file transfer, with NAT disconnected during trials. The host runs the load generator; only one guest runs at a time during formal tests. Same virtual CPU cap, RAM, disk controller/format/provisioning, NIC type, 128 MiB VRAM, disabled 3D, Guest Additions policy and hypervisor backend; graphics controllers follow the specific documented exception above. Record Windows power plan, host CPU/RAM, host-side CPU use, k6 CPU and memory, VirtualBox version and host backend. Oracle notes Windows Hyper-V coexistence can affect performance; do not disable security features for this class exercise. Keep the configuration fixed. [R13]

A shared physical laptop cannot perfectly isolate the generator and guest. Check for host CPU/RAM saturation, generator resource limits, disk pressure, and clock alignment. A high host CPU reading may make results ambiguous even if guest PSI is low. Preserve failures, classify invalid runs with evidence, and repeat paired runs rather than discard unfavorable outcomes. If the generator prevents reaching guest saturation, report that limit rather than invent an OS capacity. [R11, R13, R14]

Use the three owner-authorized formal paired trials (D/S, S/D, D/S); reboot each guest, reset app state, stabilize, warm up identically, then collect baseline and the same event. Fix the profile, sample interval, software lock, hardware and outcome definitions before the formal runs. Pilot and demo data are separate. Report per-trial observations, median and range or IQR, and paired effects. A time series has autocorrelation; thousands of individual requests do not constitute thousands of independent experimental replications. Don't average p95s across windows to obtain an event-wide p95: calculate from underlying samples, then summarize per-trial percentiles. Small differences within run variability are inconclusive, not proof of equality. Kalibera and Jones's abstract emphasizes uncertainty and repetition across levels of systems evaluation; this limited student experiment does not implement their full statistical methodology. [R14]

### 10. What the results can and cannot mean

| If measured | Defensible interpretation | Unsupported shortcut |
|---|---|---|
| Server has more idle available memory, similar latency and success | Server has baseline headroom; tested load did not reveal a meaningful service-performance difference | Server is always faster, or all editions are equivalent |
| Desktop has higher CPU pressure and worse peak response | Observations are consistent with CPU contention under this configuration | The GUI alone caused all slowdown |
| Both have high latency but low guest CPU/memory pressure | Investigate worker limits, networking and host contention | Linux scheduler is defective |
| Desktop has lower available RAM but no memory PSI/swap activity | Less baseline headroom, no observed active memory bottleneck | Desktop is thrashing |
| Both complete all sessions at the highest rate | No saturation established at the tested load | Both have identical maximum capacity |
| Generator drops sessions or host is saturated | Determine whether demand was actually delivered; capacity inference may be limited | All unsent sessions were rejected by the guest |

### 11. Presentation evidence plan (not slides)

After valid formal data exists, select about three main figures: (1) baseline memory with individual trial values; (2) common offered arrivals and each OS's successful session completion rate over time; (3) p95 session latency over time with relevant CPU or memory pressure evidence, plus total success and recovery as a compact summary. Show stage boundaries and units. Use the observed bottleneck, not all metrics, in the narrative. Include no graph of hypothetical benchmark results.

Presentation emphasis: course mechanisms (process, scheduler, virtual memory, system calls), why comparing default installs differs from a matched-kernel study, experimental controls, measured outcomes and limitations. Allocate roughly seven minutes to slides and three to an offline practical illustration of the same release. Demo results are not formal data. Do not create slides until the data and validity review are complete.

### 12. Reference register

Course source: instructor-provided `os-wmacevoy-fall-2026(2).zip`, paths listed in section 2. External source register below contains primary documentation, textbook index and scholarly abstract consulted for this research (not a claim that the whole textbook or full paper was read). Use these stable references and retain the actual software version observed when building; live documentation may change.

- R1. Canonical, HWE kernels: https://ubuntu.com/kernel/docs/reference/hwe-kernels/ — default GA/HWE selection for 24.04.
- R2. Canonical, Ubuntu 24.04 LTS release notes: https://documentation.ubuntu.com/release-notes/24.04/ — desktop defaults and GNOME.
- R3. Gunicorn, Design: https://gunicorn.org/design/ — pre-fork master/worker model and worker types.
- R4. Linux manual, listen(2): https://www.man7.org/linux/man-pages/man2/listen.2.html — socket backlog semantics.
- R5. Remzi H. Arpaci-Dusseau and Andrea C. Arpaci-Dusseau, Operating Systems: Three Easy Pieces, v1.10 (2023): https://pages.cs.wisc.edu/~remzi/OSTEP/ — especially chapters 4–7, 10, 13, 18, 21–22, 26, 28, 36. The chapter index was verified; chapters are recommended follow-up reading.
- R6. Linux kernel, EEVDF Scheduler: https://docs.kernel.org/scheduler/sched-eevdf.html — fair scheduler evolution.
- R7. Python documentation, threading: https://docs.python.org/3/library/threading.html — GIL and threads (supplementary reference).
- R8. Linux kernel, /proc Filesystem: https://www.kernel.org/doc/html/latest/filesystems/proc.html — system and memory counters.
- R9. Grafana k6, Built-in metrics: https://grafana.com/docs/k6/latest/using-k6/metrics/reference/ — metric timing boundaries.
- R10. Linux kernel, Pressure Stall Information: https://docs.kernel.org/accounting/psi.html — stall semantics and interval totals.
- R11. Grafana k6, Open and closed models: https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/ ; Ramping arrival rate: https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/ramping-arrival-rate/ ; Dropped iterations: https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/ ; Arrival-rate allocation: https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/ .
- R12. Grafana k6, JSON output: https://grafana.com/docs/k6/latest/results-output/real-time/json/ ; execution API: https://grafana.com/docs/k6/latest/javascript-api/k6-execution/ — timestamped points and session IDs.
- R13. Oracle VirtualBox 7.2 user guide, Virtual Networking: https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html ; Advanced Topics: https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/AdvancedTopics.html — host-only networking and Hyper-V coexistence.
- R14. Tomas Kalibera and Richard Jones, Rigorous Benchmarking in Reasonable Time, ISMM 2013, pp. 63–74, DOI 10.1145/2464157.2464160: https://kar.kent.ac.uk/33611/ — abstract consulted on uncertainty and repeated systems experiments.
- R15. GitHub, About large files: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github — size restrictions and alternative artifact handling.
