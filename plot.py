"""Regenerate the report figure from measured data. Optional matplotlib dependency."""
import csv
import json
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
mpl.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.spines.left':False,'axes.spines.bottom':False,
                     'text.color':'#132e47','axes.labelcolor':'#132e47',
                     'axes.titleweight':'bold','svg.hashsalt':'portfolio','svg.fonttype':'none'})
navy,teal,orange = '#264565','#008476','#d66432'
fig, (a,b) = plt.subplots(1,2,figsize=(12.5,4.3),layout='constrained')
for ax in (a,b):
    ax.grid(axis='y',color='#e4ebee')
    ax.set_axisbelow(True)
    ax.tick_params(length=0,pad=6)

with open('results/sweep.csv') as f:
    rows = [r for r in csv.DictReader(f) if r['name']=='pipeline' and r['n']=='4']
with open('results/logic.csv') as f:
    logic = list(csv.DictReader(f))
for k,(mul,color) in enumerate([('serial',navy),('parallel',teal)]):
    bar = a.bar([i+(k-.5)*.35 for i in range(3)],[int(r['cycles']) for r in rows if r['mul']==mul],
                width=.33,color=color,label=mul)
    a.bar_label(bar,padding=4)
a.set_xticks(range(3),['Slot','Skip','Relay'])
a.set(title='Four contexts, sum of eight squares',ylabel='Simulated clocks',ylim=(0,385))
a.legend(frameon=False,ncols=2)
for p,color in [('slot',orange),('skip',navy),('relay',teal)]:
    for mul,style in [('serial','-'),('parallel','--')]:
        data = [int(r['max_levels']) for r in logic if r['policy']==p and r['mul']==mul]
        if p!='skip':
            b.plot(range(4),data,'o'+style,color=color,label=p+' / '+mul)
b.set_xticks(range(4),[1,2,4,8])
b.set(title='Boolean depth before technology mapping',xlabel='Contexts  (skip and relay coincide)',ylabel='Longest path in primitive levels',ylim=(35,165))
b.legend(frameon=False,ncols=2,loc='lower center')

fig.savefig("results/figure.svg",metadata={'Date':None})

# Normalize path whitespace for clean text diffs across plotting backends.
svg = Path("results/figure.svg")
svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines())+"\n")
