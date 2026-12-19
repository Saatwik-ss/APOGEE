"""Lower all organizations and rerun the benchmark suite at Boolean level."""
from pathlib import Path
import csv
import itertools
from bench import program,ring,parallel
from simulate import simulate
from build import core,POLICIES
from lower import Logic

def run():
    rows = []
    expected = {}
    with open('results/sweep.csv') as f:
        for r in csv.DictReader(f):
            expected[int(r['n']),r['policy'],r['mul'],r['name']] = int(r['cycles'])
    for n,policy,mul in itertools.product([1,2,4,8],POLICIES,['serial','parallel']):
        rtl = core(n,policy,mul).verilog()
        if (n,policy,mul)==(4,'relay','serial'):
            assert rtl==Path('rtl/apogee.v').read_text()
        logic = Logic().parse(rtl)
        tick = logic.simulator()
        cases = [('ring',ring(n),[]),('euclid',program('euclid'),[156,84]),
                 ('parallel',parallel(n),[])]
        if n>=2: cases.append(('atomic',program('atomic'),[]))
        if n>=4: cases.append(('pipeline',program('pipeline'),range(1,9)))
        cycles = 0
        for name,image,inputs in cases:
            r = simulate(image,inputs,n,policy,mul,backend=tick)
            assert r['cycles']==expected[n,policy,mul,name] and not r['fault']
            cycles += r['cycles']
        rows.append(dict(n=n,policy=policy,mul=mul,**logic.stats(),cycles=cycles,cases=len(cases)))
        print(n,policy,mul,cycles,flush=True)
    with open('results/logic.csv','w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    run()
