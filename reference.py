"""Independent state-transition specification. No generated datapath imports."""
from isa import FORM

class Model:
    def __init__(self,image,n,policy,mul,mem=None):
        self.n,self.policy,self.mul = n,policy,mul
        self.image = image
        self.r = [[0]*8 for _ in range(n)]
        self.pc = [i*64 for i in range(n)]
        self.box = [None]*n
        self.halt = [False]*n
        self.mem = list(mem) if mem is not None else [0]*256
        self.tx = self.pending = self.hint = None
        self.fault = False
        self.cursor = 0

    def decode(self,t):
        word = self.image[self.pc[t]]
        op = (list(FORM)+['TRAP'])[word>>27]
        return op,(word>>24)&7,self.r[t][(word>>21)&7],self.r[t][(word>>18)&7],word&65535

    def tick(self,run,ready,data):
        if not run or self.fault:
            return None
        if ready:
            self.tx = None
        def eligible(t):
            op,_,_,_,k = self.decode(t)
            if self.halt[t] or (self.pending and (op=='MUL' or self.pending[1]==t)):
                return False
            if op=='SEND' and k<self.n:
                return self.box[k] is None
            if op=='RECV':
                return self.box[t] is not None
            if op=='IN':
                return data is not None
            return op!='OUT' or self.tx is None
        order = [(self.cursor+j)%self.n for j in range(self.n)]
        if self.policy=='slot':
            order = order[:1]
            self.cursor = (self.cursor+1)%self.n
        hint,self.hint = self.hint,None
        if hint is not None:
            order.insert(0,hint)
        t = next((i for i in order if eligible(i)),None)
        if self.pending:
            rem,who,d,v = self.pending
            if rem==1:
                if d:
                    self.r[who][d] = v
                self.pending = None
            else:
                self.pending = (rem-1,who,d,v)
        if t is None:
            return None
        if self.policy!='slot' and hint is None:
            self.cursor = (t+1)%self.n
        op,d,a,b,k = self.decode(t)
        pc = self.pc[t]
        nxt = pc+1
        ptr = (a+k)%256
        v = None
        if op=='LI': v=k
        elif op=='LUI': v=k*256
        elif op=='TID': v=t
        elif op=='MOV': v=a
        elif op=='ADD': v=a+b
        elif op=='SUB': v=a-b
        elif op=='ADDI': v=a+k
        elif op=='AND': v=a&b
        elif op=='OR': v=a|b
        elif op=='XOR': v=a^b
        elif op=='SHL': v=a<<(b%16)
        elif op=='SHR': v=a>>(b%16)
        elif op=='SAR': v=(a if a<32768 else a-65536)>>(b%16)
        elif op=='SLTU': v=int(a<b)
        elif op=='MUL':
            if self.mul=='parallel': v=a*b
            else: self.pending=(16,t,d,(a*b)%65536)
        elif op=='LD': v=self.mem[ptr]
        elif op=='ST': self.mem[ptr]=b
        elif op=='SWAP': v,self.mem[ptr]=self.mem[ptr],b
        elif op=='BZ' and not a: nxt=k
        elif op=='BNZ' and a: nxt=k
        elif op=='JMP': nxt=k
        elif op=='CALL': v,nxt=nxt,k
        elif op=='RET': nxt=a
        elif op=='SEND':
            if k>=self.n: self.fault=True
            else:
                self.box[k]=a
                if self.policy=='relay' and hint is None:
                    self.hint=k
        elif op=='RECV': v,self.box[t]=self.box[t],None
        elif op=='IN': v=data
        elif op=='OUT': self.tx=a
        elif op=='HALT': self.halt[t]=True
        elif op=='TRAP': self.fault=True
        if d and v is not None:
            self.r[t][d] = v%65536
        self.pc[t] = nxt%512
        return t,pc,op
