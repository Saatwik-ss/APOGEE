import csv
from itertools import product
from pathlib import Path
from build import POLICIES
from isa import assemble,write_hex
from simulate import simulate,compiled

def program(name):
    return assemble(Path('programs/'+name+'.asm').read_text())

def ring(n,rounds=16):
    parts = []
    for i in range(n):
        parts += [f'.org {i*64}',f'LI r2, {rounds}']
        if i==0:
            parts += ['LI r1, 1',f'SEND r1, {1%n}']
        parts += [f'loop{i}: RECV r1','ADDI r1, r1, 1']
        if i==0:
            parts += ['ADDI r2, r2, -1','BZ r2, finish',f'SEND r1, {1%n}',
                      'JMP loop0','finish: OUT r1','HALT']
        else:
            parts += [f'SEND r1, {(i+1)%n}','ADDI r2, r2, -1',f'BNZ r2, loop{i}','HALT']
    return assemble('\n'.join(parts))

def parallel(n):
    return assemble('\n'.join(f""".org {64*i}
    LI r1, 3
    LI r2, 12
    body{i}: MUL r1, r1, r1
    ADDI r1, r1, 1
    ADDI r2, r2, -1
    BNZ r2, body{i}
    OUT r1
    HALT""" for i in range(n)))

def sweep():
    rows = []
    for n,policy,mul in product([1,2,4,8],POLICIES,['serial','parallel']):
        c,_ = compiled(n,policy,mul)
        items = [('ring',ring(n),[],[1+n*16]),('parallel',parallel(n),[],None),
                 ('euclid',program('euclid'),[156,84],[12])]
        if n>=2:
            items.append(('atomic',program('atomic'),[],[2]))
        if n>=4:
            items.append(('pipeline',program('pipeline'),range(1,9),[204]))
        for bench,image,inputs,expected in items:
            row = simulate(image,inputs,n,policy,mul)
            if expected is not None:
                assert row['outputs']==expected
            assert not row['fault']
            rows.append(dict(name=bench,n=n,policy=policy,mul=mul,**row,**c.inventory()))
    with open('results/sweep.csv','w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print(len(rows),'cases',sum(r['cycles'] for r in rows),'cycles')

def replay():
    image = program('pipeline')
    vectors = []
    r = simulate(image,range(1,9),seed=101,vectors=vectors)
    assert r['outputs']==[204]
    write_hex(image,'results/pipeline.hex')
    Path('results/replay.txt').write_text(''.join(' '.join(f'{v:x}' for v in row)+'\n' for row in vectors))

if __name__=='__main__':
    Path('results').mkdir(exist_ok=True)
    sweep()
    replay()
