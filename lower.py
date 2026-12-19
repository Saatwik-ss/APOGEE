"""Independent bit-level backend for the exact Verilog subset emitted by build.py.

Elaborate expressions into an unsigned, hash-consed Boolean DAG plus asynchronous
RAM read ports and edge-triggered writes. No vendor timing or packing model.
"""
import ast
from collections import Counter
import re

def bits(value,width):
    return tuple((value>>i)&1 for i in range(width))

def resize(x,w):
    return (x+(0,)*w)[:w]

class Logic:
    def __init__(self):
        self.ops = [('constant',0),('constant',1)]
        self.ids = {}
        self.symbols = {}
        self.regs = {}
        self.outputs = {}
        self.inputs = {}
        self.mem = {}
        self.writes = []
        self.next = {}

    def node(self,*key):
        if key not in self.ids:
            self.ids[key] = len(self.ops)
            self.ops.append(key)
        return self.ids[key]

    def gate(self,op,a,b):
        a,b = sorted((a,b))
        if op=='&':
            if a==0: return 0
            if a==1 or a==b: return b
        if op=='|':
            if a==1: return 1
            if a==0 or a==b: return b
        if op=='^':
            if a==b: return 0
            if a==0: return b
            if a==1 and self.ops[b][:2]==('^',1): return self.ops[b][2]
        return self.node(op,a,b)

    def mux(self,en,x,y):
        if x==y: return x
        if en<=1: return x if en else y
        if x==1 and y==0: return en
        if x==0 and y==1: return self.gate('^',1,en)
        return self.node('mux',en,x,y)

    def add(self,a,b,cin=0):
        f = self.gate
        result = []
        for x,y in zip(a,b):
            prop = f('^',x,y)
            result.append(f('^',prop,cin))
            cin = f('|',f('&',x,y),f('&',cin,prop))
        return tuple(result),cin

    def expr(self,s,w=32):
        if '?' in s:
            cond,x,y = re.split('[?:]',s)
            en = self.expr(cond.strip(),1)[0]
            return tuple(self.mux(en,a,b) for a,b in zip(self.expr(x.strip(),w),self.expr(y.strip(),w)))
        return resize(self.walk(ast.parse(s.strip(),mode='eval').body,w),w)

    def walk(self,node,w):
        if isinstance(node,ast.Name):
            return self.symbols[node.id]
        if isinstance(node,ast.Constant):
            return bits(node.value,32)
        if isinstance(node,ast.Subscript):
            name = node.value.id
            address = self.walk(node.slice,32)
            width,depth = self.mem[name]
            assert 1<<len(address)==depth
            return tuple(self.node('read',name,address,j) for j in range(width))
        if isinstance(node,ast.Compare):
            assert len(node.ops)==1
            a,b = (resize(self.walk(v,32),32) for v in (node.left,node.comparators[0]))
            f = self.gate
            if isinstance(node.ops[0],(ast.Eq,ast.NotEq)):
                different = 0
                for x,y in zip(a,b):
                    different = f('|',different,f('^',x,y))
                return (different if isinstance(node.ops[0],ast.NotEq) else f('^',1,different),)
            assert isinstance(node.ops[0],(ast.Lt,ast.GtE))
            ge = self.add(a,tuple(f('^',x,1) for x in b),1)[1]
            return (ge if isinstance(node.ops[0],ast.GtE) else f('^',1,ge),)
        if not isinstance(node,ast.BinOp):
            raise ValueError(ast.dump(node))
        op = type(node.op)
        a,b = self.walk(node.left,32),self.walk(node.right,32)
        f = self.gate
        if op in (ast.LShift,ast.RShift):
            a = resize(a,32)
            for k,en in enumerate(b):
                if not en: continue
                d = min(32,1<<k)
                shifted = a[d:]+(0,)*d if op==ast.RShift else (0,)*d+a[:32-d]
                a = tuple(self.mux(en,x,y) for x,y in zip(shifted,a))
            return a
        a,b = resize(a,w),resize(b,w)
        if op==ast.Add: return self.add(a,b)[0]
        if op==ast.Sub: return self.add(a,tuple(f('^',x,1) for x in b),1)[0]
        if op==ast.Mult:
            v = (0,)*w
            for i,y in enumerate(b):
                v = self.add(v,(0,)*i+tuple(f('&',x,y) for x in a[:w-i]))[0]
            return v
        sym = {ast.BitAnd:'&',ast.BitOr:'|',ast.BitXor:'^'}[op]
        return tuple(f(sym,x,y) for x,y in zip(a,b))

    def parse(self,text):
        reset_values = {}
        mode = 'decl'
        for raw in text.splitlines():
            line = raw.strip().rstrip(',')
            if line.startswith('//') or line in ('module apogee(','input wire clk',');','end','endmodule','always @(posedge clk) begin'):
                continue
            if line=='if (reset) begin':
                mode = 'reset'
                continue
            if line=='end else begin':
                mode = 'normal'
                continue
            match = re.fullmatch(r'(input wire|output wire|reg|wire) \[(\d+):0\] (\w+)(.*)',line)
            if match:
                kind,msb,name,rest = match.groups()
                w = int(msb)+1
                if kind=='wire':
                    assert rest.startswith(' = ') and rest.endswith(';')
                    self.symbols[name] = self.expr(rest[3:-1],w)
                elif kind=='output wire':
                    self.outputs[name] = w
                elif rest.startswith(' ['):
                    self.mem[name] = w,int(re.fullmatch(r' \[0:(\d+)\];',rest)[1])+1
                else:
                    ports = self.regs if kind=='reg' else self.inputs
                    ports[name] = w
                    self.symbols[name] = tuple(self.node('pin',name,j) for j in range(w))
                continue
            if line.startswith('assign '):
                name,expr = line[7:-1].split(' = ')
                self.symbols[name] = self.expr(expr,self.outputs[name])
                continue
            if line.startswith('if ('):
                en,mem,idx,val = re.fullmatch(r'if \((.*)\) (\w+)\[(\w+)\] <= (\w+);',line).groups()
                self.writes.append((self.expr(en,1)[0],mem,self.symbols[idx],self.symbols[val]))
                continue
            name,expr = line[:-1].split(' <= ')
            w = self.regs[name]
            if mode=='reset':
                reset_values[name] = bits(int(expr),w)
            else:
                assert mode=='normal' and name not in self.next
                self.next[name] = tuple(self.mux(self.symbols['reset'][0],x,y)
                                        for x,y in zip(reset_values[name],self.expr(expr,w)))
        assert self.next.keys()==self.regs.keys()
        return self

    def live(self):
        live = {0,1}
        for vec in list(self.next.values())+[self.symbols[k] for k in self.outputs]:
            live.update(vec)
        for en,mem,idx,val in self.writes:
            live.update([en,*idx,*val])
        for i in reversed(range(2,len(self.ops))):
            if i not in live: continue
            op,*args = self.ops[i]
            if op=='read': live.update(args[1])
            elif op!='pin': live.update(args)
        return sorted(live)

    def stats(self):
        levels = {0:0,1:0}
        cells = Counter()
        for i in self.live()[2:]:
            op,*args = self.ops[i]
            if op=='pin':
                levels[i] = 0
            else:
                cells[op] += 1
                levels[i] = 1+max(levels[j] for j in (args[1] if op=='read' else args))
        return dict(and2=cells['&'],or2=cells['|'],xor2=cells['^'],mux2=cells['mux'],
                    ram_read_bits=cells['read'],max_levels=max(levels.values()))

    def simulator(self):
        # All identifiers in the generated Python are numeric node IDs or quoted keys.
        lines = ['def clock(s,p):',' v0=0',' v1=1']
        def packed(ids):
            return '('+'|'.join(f'(v{i}<<{k})' for k,i in enumerate(ids))+')'
        for i in self.live()[2:]:
            op,*args = self.ops[i]
            if op=='pin':
                key,bit = args
                source = f's[{key!r}]' if key in self.regs else f'p.get({key!r},0)'
                code = f'({source}>>{bit})&1'
            elif op=='read':
                key,addr,bit = args
                code = f'(s[{key!r}][{packed(addr)}]>>{bit})&1'
            elif op=='mux':
                en,x,y = args
                code = f'v{x} if v{en} else v{y}'
            else:
                code = f'v{args[0]}{op}v{args[1]}'
            lines.append(f' v{i}={code}')
        for en,mem,idx,val in self.writes:
            lines.append(f' if v{en}: s[{mem!r}][{packed(idx)}]={packed(val)}')
        for k,vec in self.next.items():
            lines.append(f' s[{k!r}]={packed(vec)}')
        lines.append(' return {'+','.join(f'{k!r}:{packed(self.symbols[k])}' for k in self.outputs)+'}')
        env = {}
        exec('\n'.join(lines),env)
        return env['clock']
