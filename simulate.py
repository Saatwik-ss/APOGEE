"""Cycle-level co-simulation and checked replay vector generation."""
import argparse
import random
from functools import lru_cache
from pathlib import Path
from isa import assemble
from build import core
from reference import Model

@lru_cache(None)
def compiled(n,policy,mul):
    c = core(n,policy,mul)
    return c,c.simulator()

def simulate(image,inputs=(),n=4,policy='relay',mul='serial',seed=None,
             limit=10000,vectors=None,trace=None,initial=None,backend=None):
    c,tick = compiled(n,policy,mul)
    if backend is not None:
        tick = backend
    s = c.blank()
    s['imem'][:] = image
    if initial is not None:
        s['dmem'][:] = initial
    tick(s,dict(reset=1))
    ref = Model(image,n,policy,mul,initial)
    rng = random.Random(seed)
    inputs = iter(inputs)
    datum = next(inputs,None)
    waiting = False
    outputs = []
    issued = 0
    for cycle in range(limit):
        run = int(seed is None or rng.random()>.08)
        ready = int(seed is None or rng.random()>.35)
        waiting = datum is not None and (waiting or seed is None or rng.random()>.25)
        data = datum if waiting else None
        ports = dict(run=run,in_valid=int(waiting),in_data=data or 0,out_ready=ready)
        y = tick(s,ports)
        if vectors is not None:
            vectors.append([ports[k] for k in ['run','in_valid','in_data','out_ready']]+
                           [y[k] for k in ['issue','tid','ip','ins','out_valid','out_data','in_ready','done','fault']])
        assert y['done']==(all(ref.halt) and ref.tx is None and not ref.pending and not ref.fault)
        assert y['out_valid']==bool(run and ref.tx is not None and not ref.fault)
        if y['out_valid']:
            assert y['out_data']==ref.tx
            if ready:
                outputs.append(y['out_data'])
        if y['done'] or y['fault']:
            assert bool(y['fault'])==ref.fault
            return dict(cycles=cycle,instructions=issued,outputs=outputs,
                        fault=ref.fault,ipc=issued/max(1,cycle))
        event = ref.tick(run,ready,data)
        assert bool(y['issue'])==(event is not None),(cycle,event,y)
        if event:
            issued += 1
            assert event[:2]==(y['tid'],y['ip']) and y['ins']==image[y['ip']]
            if trace is not None:
                trace.append((cycle,*event))
        assert bool(y['in_ready'])==bool(event and event[2]=='IN')
        if y['in_ready']:
            datum = next(inputs,None)
            waiting = False
        assert s['dmem']==ref.mem
        assert s['faulted']==ref.fault and s['cursor']==ref.cursor
        assert (s['tx'] if s['valid'] else None)==ref.tx
        for i in range(n):
            assert s[f'pc{i}']==ref.pc[i] and s[f'stop{i}']==ref.halt[i]
            assert (s[f'box{i}'] if s[f'full{i}'] else None)==ref.box[i]
            assert [s[f'r{i}_{j}'] for j in range(1,8)]==ref.r[i][1:],(cycle,i,event)
    raise TimeoutError(f'No termination in {limit} clocks, PCs {ref.pc}')

if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('program')
    p.add_argument('--inputs',nargs='*',type=int,default=[])
    p.add_argument('--contexts',type=int,default=4)
    p.add_argument('--policy',default='relay')
    p.add_argument('--mul',default='serial')
    p.add_argument('--seed',type=int)
    p.add_argument('--trace',action='store_true')
    args = p.parse_args()
    trace = [] if args.trace else None
    print(simulate(assemble(Path(args.program).read_text()),args.inputs,args.contexts,
                   args.policy,args.mul,args.seed,trace=trace))
    if trace is not None:
        for row in trace:
            print(*row)
