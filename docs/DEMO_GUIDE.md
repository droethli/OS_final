# Three-minute offline demonstration

This illustrates the same event, not another benchmark or formal result. Prepare
everything before class; no installs, Git pulls or outside assets. Use pilot-safe
rates from the frozen common profile. Keep raw demo measurements separate.

```powershell
.venv/Scripts/python.exe -m scripts.make_profile demo --frozen data/local/launch01-frozen.json --out data/local/demo30.json
# Boot Desktop, logged in idle; Server must be fully powered off.
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode demo -GuestIP 192.168.56.101 -OSLabel desktop -RunId demo_d01 -PairId illustration -ExperimentId classdemo01 -ProfilePath data/local/demo30.json -ConfigPath data/local/config.json -OutputDirectory data/raw
# Then run sequentially against Server using same profile:
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode demo -GuestIP 192.168.56.102 -OSLabel server -RunId demo_s01 -PairId illustration -ExperimentId classdemo01 -ProfilePath data/local/demo30.json -ConfigPath data/local/config.json -OutputDirectory data/raw
$DemoAnalysis="results/generated/classdemo01_$(Get-Date -Format yyyyMMdd_HHmmss_fff)"
.venv/Scripts/python.exe -m analysis.analyze data/raw/demo/classdemo01 --out $DemoAnalysis
.venv/Scripts/python.exe -m analysis.graphs $DemoAnalysis
```

The compressed stages are 3,6,1,6,6,6,2 s = 30 s, same rounded rates and four-step
session. The runner includes 30 s idle and 30 s drain/tail budget per run; rehearse
the ~90 s per guest plus export on the actual laptop. To fit the total 3 min,
show the product/health page and VM consoles briefly **before** measurement,
then use terminal summaries; if two collected runs plus transitions exceed the
budget, illustrate one live run and show the second's **actual saved demo output**.
This laptop's updated runner requires the other VM off in demo mode too. Do not
claim a short demo reproduces formal peak/recovery thresholds. No dashboard.

Backup: open locally saved, actual validated formal figures and a real terminal
capture from rehearsal. Keep profile, tool versions and raw demo output offline.
If live networking/SSH fails, switch to those saved artifacts and state that the
live run failed. Never substitute synthetic graphs or invent a terminal capture.
No slides are created by this project.
