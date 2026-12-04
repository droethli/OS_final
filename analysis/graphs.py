"""Static PNG/SVG figures from derived real data; no interpolation of missing values."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import median
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


COLORS={'desktop':'#c45824','server':'#2468a0'}


def load(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def graphs(directory, fixtures=False):
    meta=json.loads((directory/'analysis-metadata.json').read_text())
    if meta['synthetic'] and not fixtures:
        raise ValueError('synthetic figures require --fixtures')
    if not meta['comparable']:
        raise ValueError('common scales require one compatible complete paired dataset; inspect limitations')
    rows=load(directory/'per-trial.csv');windows=load(directory/'windows.csv')
    rows=[r for r in rows if r.get('comparison_eligible')=='True']
    windows=[r for r in windows if r.get('comparison_eligible')=='True']
    if not rows:
        raise ValueError('no valid measurements to plot')
    label='SYNTHETIC FIXTURES — NOT RESULTS' if fixtures else ', '.join(meta['phases'])+' measurements'
    if meta['phases']==['formal']:
        label += f"; {meta.get('formal_pairs',0)}/3 pairs; descriptive only"
    def save(fig,name):
        fig.suptitle(label)
        fig.tight_layout()
        for ext in ('png','svg'):
            path=directory/f'{name}.{ext}'
            if path.exists():
                raise ValueError('figure exists; use a fresh analysis output directory')
            fig.savefig(path,dpi=160)
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4))
    for i,os in enumerate(COLORS):
        values=[float(r['baseline_mem_available_mib']) for r in rows if r['os']==os and r.get('baseline_mem_available_mib') and not json.loads(r['mechanism_warnings'])]
        ax.scatter([i]*len(values),values,color=COLORS[os],label=f'{os} n={len(values)}')
        if values: ax.plot([i-.15,i+.15],[median(values)]*2,color='black')
    ax.set(xticks=[0,1],xticklabels=['Desktop','Server'],ylabel='Idle MemAvailable (MiB)')
    ax.legend();save(fig,'baseline-memory')
    for metric,name,ylabel in [('completion_success_s','sessions','Successful completions / s'),
                               ('p95_ms','session-latency','Successful session p95 (ms; start cohorts)')]:
        fig,ax=plt.subplots(figsize=(9,4))
        for os in COLORS:
            groups=defaultdict(list)
            for r in windows:
                if r['os']==os and r[metric]: groups[float(r['t_s'])].append(float(r[metric]))
            times=sorted({float(r['t_s']) for r in windows})
            values=[median(groups[t]) if groups[t] else float('nan') for t in times]
            lower=[min(groups[t]) if groups[t] else float('nan') for t in times]
            upper=[max(groups[t]) if groups[t] else float('nan') for t in times]
            n=len({r['run_id'] for r in windows if r['os']==os})
            ax.plot(times,values,label=f'{os} n={n}',color=COLORS[os]);ax.fill_between(times,lower,upper,color=COLORS[os],alpha=.15)
        if metric=='completion_success_s':
            planned={float(r['t_s']):float(r['planned_s']) for r in windows}
            ax.step(sorted(planned),[planned[t] for t in sorted(planned)],where='post',color='black',ls='--',label='Scheduled arrivals / s (10 s mean)')
        if meta['phases']==['formal']:
            for boundary in (30,90,100,160,220,280,300): ax.axvline(boundary,color='gray',alpha=.25)
        ax.set(xlabel='Time from scenario start (s)',ylabel=ylabel);ax.legend();save(fig,name)
    guest=[r for r in load(directory/'guest-timeseries.csv') if r.get('comparison_eligible')=='True']
    for metric,name,ylabel in [('cpu_active_pct','cpu','Active guest CPU (% of all vCPUs)'),
                               ('psi_memory_some_pct','memory-pressure','Memory PSI some (% interval stall time)'),
                               ('psi_cpu_some_pct','cpu-pressure','CPU PSI some (% interval stall time)')]:
        fig,ax=plt.subplots(figsize=(9,4));any_data=False
        for os in COLORS:
            per_trial=defaultdict(list)
            for r in guest:
                if r['os']==os and r.get(metric):
                    t=int(float(r['t_s'])//10)*10
                    per_trial[(t,r['run_id'])].append(float(r[metric]))
            groups=defaultdict(list)
            for (t,run),values in per_trial.items(): groups[t].append(median(values))
            times=list(range(min(groups),max(groups)+10,10)) if groups else []
            if times:
                any_data=True
                n=len({run for t,run in per_trial})
                ax.plot(times,[median(groups[t]) if groups[t] else float('nan') for t in times],label=f'{os} n={n}',color=COLORS[os])
                ax.fill_between(times,[min(groups[t]) if groups[t] else float('nan') for t in times],
                                [max(groups[t]) if groups[t] else float('nan') for t in times],color=COLORS[os],alpha=.15)
        if any_data:
            if meta['phases']==['formal']: ax.axvspan(100,160,color='gray',alpha=.1)
            ax.set(xlabel='Time from scenario start (s)',ylabel=ylabel);ax.legend();save(fig,name)
        else: plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path);parser.add_argument('--fixtures',action='store_true')
    args=parser.parse_args();graphs(args.directory,args.fixtures)
