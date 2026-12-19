import random
import unittest
from pathlib import Path
from bench import program,ring
from simulate import simulate,compiled
from isa import assemble,OP,FORM,disasm
from lower import Logic
from build import core,POLICIES

def fuzz(seed,n):
    rng = random.Random(seed)
    code = []
    legal = 'MOV ADD SUB AND OR XOR SHL SHR SAR SLTU MUL ADDI LD ST SWAP TID LUI LI NOP YIELD'.split()
    for i in range(n):
        code.append(f'.org {64*i}')
        for r in range(1,8):
            code.append(f'LI r{r}, {rng.randrange(65536)}')
        for _ in range(50):
            op = rng.choice(legal)
            args = [f'r{rng.randrange(8)}' if x in 'dab' else str(rng.randrange(65536)) for x in FORM[op]]
            code.append(' '.join([op,*args]))
        code.extend(['OUT r1','HALT'])
    return assemble('\n'.join(code))

class TestCore(unittest.TestCase):
    def test_random(self):
        for seed in range(96):
            n = [1,2,4,8][seed%4]
            simulate(fuzz(seed,n),n=n,policy=POLICIES[seed%3],
                     mul=['parallel','serial'][seed//4%2],seed=seed)
    def test_gate_level(self):
        for mul in ('serial','parallel'):
            logic = Logic().parse(core(mul=mul).verilog())
            clock = logic.simulator()
            for i in range(4):
                simulate(fuzz(i,4),mul=mul,seed=i,backend=clock)
            self.assertEqual(simulate(program('pipeline'),range(1,9),seed=5,
                                      mul=mul,backend=clock)['outputs'],[204])
    def test_backpressure(self):
        for i in range(20):
            r = simulate(program('pipeline'),range(1,9),seed=i)
            self.assertEqual(r['outputs'],[204])
    def test_reset_program(self):
        for c,tick in [compiled(4,'relay','serial'),
                       (core(),Logic().parse(core().verilog()).simulator())]:
            s = c.blank()
            for i,x in enumerate(assemble('LI r1, 255\nOUT r1\nHALT')):
                tick(s,dict(reset=1,prog_we=1,prog_addr=i,prog_data=x,data_we=1,
                            data_addr=i%256,data_in=i%256))
            self.assertEqual(tick(s,dict(data_addr=123))['data_out'],123)
            for _ in range(16):
                y = tick(s,dict(run=1))
            self.assertEqual((y['out_valid'],y['out_data']),(1,255))
            tick(s,dict(reset=1))
            self.assertEqual(s['valid'],0)
            self.assertEqual(s['dmem'][120],120)
    def test_fault_deadlock(self):
        for asm in ['SEND r0, 4','TRAP']:
            self.assertTrue(simulate(assemble(asm))['fault'])
        with self.assertRaises(TimeoutError):
            simulate(assemble('RECV r1'),limit=20)
    def test_boundary(self):
        image = assemble('LI r0, 123\nLI r1, -1\nLI r2, 15\nSAR r3,r1,r2\nOUT r3\nOUT r0\nHALT')
        self.assertEqual(simulate(image)['outputs'],[65535,0])
        for a,b,answer in [(0,0,0),(0,123,123),(49,35,7)]:
            self.assertEqual(simulate(program('euclid'),[a,b])['outputs'],[answer])
    def test_assembler(self):
        for name,code in OP.items():
            word = code<<27
            self.assertEqual(assemble(disasm(word))[0],word)
        for source in ['JMP x','MOV r1, r8','LI r0, 99999','NOP\n.org 0\nNOP','JMP 512']:
            with self.assertRaises(ValueError):
                assemble(source)
