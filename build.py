"""Elaborate one concrete APOGEE organization to portable Verilog-2005."""
from pathlib import Path
import argparse
import json
from netlist import Circuit
from isa import OP

POLICIES = ('slot','skip','relay')

def core(n=4,policy='relay',mul='serial'):
    if n not in (1,2,4,8) or policy not in POLICIES or mul not in ('serial','parallel'):
        raise ValueError('unsupported core')
    c = Circuit()
    net,sel,drive = c.net,c.select,c.drive
    for k,w in dict(reset=1,run=1,prog_we=1,prog_addr=9,prog_data=32,
                    data_we=1,data_addr=8,data_in=16,in_valid=1,in_data=16,
                    out_ready=1).items():
        c.port(k,w)
    c.ram('imem',32,512)
    c.ram('dmem',16,256)
    c.write('imem','reset & prog_we','prog_addr','prog_data')
    c.write('dmem','reset & data_we','data_addr','data_in')
    net('data_out',16,'dmem[data_addr]',True)
    c.reg('cursor',3)
    c.reg('hint',3)
    c.reg('credit',1)
    c.reg('tx',16)
    c.reg('valid',1)
    c.reg('faulted',1)
    net('active',1,'run & (reset == 0) & (faulted == 0)')
    net('out_valid',1,'valid & active',True)
    net('out_data',16,'tx',True)
    net('fault',1,'faulted',True)
    net('space',1,'(valid == 0) | out_ready')
    if mul=='serial':
        for k,w in dict(left_op=16,right_op=16,product=16,busy=5,owner=3,md=3).items():
            c.reg(k,w)
        net('is_busy',1,'busy != 0')
    else:
        net('is_busy',1,0)
    for i in range(n):
        c.reg(f'pc{i}',9,i*64)
        c.reg(f'stop{i}',1)
        c.reg(f'full{i}',1)
        c.reg(f'box{i}',16)
        for r in range(1,8):
            c.reg(f'r{i}_{r}',16)
    net('done',1,' & '.join([f'stop{i}' for i in range(n)]+['(valid == 0)','(is_busy == 0)','(faulted == 0)']),True)
    for i in range(n):
        net(f'head{i}',32,f'imem[pc{i}]')
        net(f'op{i}',5,f'head{i} >> 27')
        net(f'target{i}',16,f'head{i}')
        sel(f'free{i}',1,[(f'target{i} == {k}',f'full{k} == 0') for k in range(n)],1)
        eligible = [(f'op{i} == {OP["SEND"]}',f'free{i}'),
                    (f'op{i} == {OP["RECV"]}',f'full{i}'),
                    (f'op{i} == {OP["IN"]}','in_valid'),
                    (f'op{i} == {OP["OUT"]}','space'),
                    (f'op{i} == {OP["MUL"]}','is_busy == 0')]
        sel(f'can{i}',1,eligible,1)
        owner = ' & ((is_busy == 0) | (owner != '+str(i)+'))' if mul=='serial' else ''
        net(f'ok{i}',1,f'can{i} & (stop{i} == 0)'+owner)
    def choose(name,w,key,prefix,output=False):
        return sel(name,w,[(f'{key} == {i}',f'{prefix}{i}') for i in range(n)],0,output)

    if policy=='slot':
        net('tid',3,'cursor',True)
    else:
        for i in range(n):
            turn = [(i+j)%n for j in range(n)]
            sel(f'prio{i}',3,[(f'ok{j}',j) for j in turn],i)
        choose('normal',3,'cursor','prio')
        choose('can_hint',1,'hint','ok')
        sel('tid',3,[('credit & can_hint','hint')],'normal',True)
    choose('legal',1,'tid','ok')
    net('issue',1,'active & legal',True)
    choose('ins',32,'tid','head',True)
    choose('ip',9,'tid','pc',True)
    choose('mail',16,'tid','box')
    net('opcode',5,'ins >> 27')
    for name,code in OP.items():
        net('do_'+name,1,f'opcode == {code}')
    for name,shift in [('rd',24),('ra',21),('rb',18)]:
        net(name,3,f'ins >> {shift}')
    net('imm',16,'ins')
    for port in ('a','b'):
        for i in range(n):
            sel(f'{port}{i}',16,[(f'r{port} == {r}',f'r{i}_{r}') for r in range(1,8)])
        choose(port,16,'tid',port)
    net('addr',8,'a + imm')
    net('amount',4,'b')
    net('neg',1,'a >> 15')
    sel('extended_a',32,[('neg','4294901760 | a')],'a')
    net('inc',9,'ip + 1')
    values = dict(LI='imm',MOV='a',ADD='a + b',SUB='a - b',AND='a & b',
                  OR='a | b',XOR='a ^ b',SHL='a << amount',SHR='a >> amount',
                  SAR='extended_a >> amount',SLTU='a < b',ADDI='a + imm',
                  LD='dmem[addr]',SWAP='dmem[addr]',IN='in_data',RECV='mail',
                  TID='tid',CALL='inc',LUI='imm << 8')
    if mul=='parallel':
        values['MUL'] = 'a * b'
    sel('result',16,[('do_'+name,v) for name,v in values.items()])
    net('wb',1,'issue & ('+' | '.join('do_'+name for name in values)+')')
    net('take',1,'do_JMP | do_CALL | (do_BZ & (a == 0)) | (do_BNZ & (a != 0))')
    sel('npc',9,[('take','imm'),('do_RET','a')],'inc')
    net('bad',1,f'issue & ((opcode >= {OP["TRAP"]}) | (do_SEND & (imm >= {n})))')
    drive('faulted','faulted | bad')
    net('send',1,'issue & do_SEND & (bad == 0)')
    net('in_ready',1,'issue & do_IN',True)
    net('put',1,'issue & do_OUT')
    net('store',1,'issue & (do_ST | do_SWAP)')
    c.write('dmem','store','addr','b')
    drive('tx',sel('next_tx',16,[('put','a')],'tx'))
    drive('valid','put | (valid & ((out_ready & active) == 0))')
    drive('hint',sel('next_hint',3,[('send','imm')],'hint'))
    drive('credit',sel('next_credit',1,[('active','send & (credit == 0)' if policy=='relay' else '0')],'credit'))
    advance = 'active' if policy=='slot' else ('issue & (credit == 0)' if policy=='relay' else 'issue')
    drive('cursor',sel('next_cursor',3,[(advance,f'(tid + 1) & {n-1}')],'cursor'))
    if mul=='serial':
        net('start_mul',1,'issue & do_MUL')
        net('step_mul',1,'active & is_busy')
        net('end_mul',1,'active & (busy == 1)')
        sel('partial',16,[('right_op & 1','product + left_op')],'product')
        for k,w,start,step in [('busy',5,16,'busy - 1'),('left_op',16,'a','left_op << 1'),
                               ('right_op',16,'b','right_op >> 1'),('product',16,0,'partial'),
                               ('owner',3,'tid','owner'),('md',3,'rd','md')]:
            drive(k,sel('new_'+k,w,[('start_mul',start),('step_mul',step)],k))
    for i in range(n):
        net(f'grant{i}',1,f'issue & (tid == {i})')
        net(f'arrival{i}',1,f'send & (imm == {i})')
        drive(f'pc{i}',sel(f'newpc{i}',9,[(f'grant{i}','npc')],f'pc{i}'))
        drive(f'stop{i}',f'stop{i} | (grant{i} & do_HALT)')
        drive(f'full{i}',f'arrival{i} | (full{i} & ((grant{i} & do_RECV) == 0))')
        drive(f'box{i}',sel(f'newbox{i}',16,[(f'arrival{i}','a')],f'box{i}'))
        for r in range(1,8):
            reg = f'r{i}_{r}'
            cases = [(f'wb & (tid == {i}) & (rd == {r})','result')]
            if mul=='serial':
                cases.append((f'end_mul & (owner == {i}) & (md == {r})','partial'))
            drive(reg,sel('new_'+reg,16,cases,reg))
    return c

if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--contexts',type=int,default=4)
    p.add_argument('--policy',choices=POLICIES,default='relay')
    p.add_argument('--mul',choices=['serial','parallel'],default='serial')
    p.add_argument('-o',default='rtl/apogee.v')
    args = p.parse_args()
    dut = core(args.contexts,args.policy,args.mul)
    Path(args.o).parent.mkdir(parents=True,exist_ok=True)
    Path(args.o).write_text(dut.verilog())
    print(json.dumps(dut.inventory()))
