"""APOGEE-16 assembler. Each context starts at a 64-word aligned entry."""
from pathlib import Path
import argparse
import re

FORM = dict(NOP='', LI='di', MOV='da', ADD='dab', SUB='dab', AND='dab', OR='dab',
            XOR='dab', SHL='dab', SHR='dab', SLTU='dab', MUL='dab', ADDI='dai',
            LD='dai', ST='bai', BZ='at', BNZ='at', JMP='t', CALL='dt', RET='a',
            SEND='ai', RECV='d', IN='d', OUT='a', TID='d', HALT='', SWAP='dabi',
            SAR='dab', LUI='di', YIELD='', TRAP='')
OP = {name:i for i,name in enumerate(FORM)}
SHIFT = dict(d=24,a=21,b=18)

def assemble(source):
    labels,lines,pc = {},[],0
    for line_no,text in enumerate(source.splitlines(),1):
        text = text.partition('#')[0].strip()
        if ':' in text:
            label,text = [x.strip() for x in text.split(':',1)]
            if not re.fullmatch(r'[A-Za-z_]\w*',label) or label in labels:
                raise ValueError(f'bad label at {line_no}')
            labels[label] = pc
        parts = text.replace(',',' ').split()
        if not parts:
            continue
        if parts[0]=='.org':
            pc = int(parts[1],0)
        else:
            lines.append((pc,parts,line_no))
            pc += 1
    image = [OP['HALT']<<27]*512
    seen = set()
    for addr,(name,*args),line in lines:
        name = name.upper()
        try:
            if addr in seen or not 0<=addr<512 or len(FORM[name])!=len(args):
                raise ValueError('overlap, range or arity')
            word = OP[name]<<27
            for kind,arg in zip(FORM[name],args):
                if kind in SHIFT:
                    if not re.fullmatch('[rR][0-7]',arg):
                        raise ValueError('invalid register')
                    word |= int(arg[1])<<SHIFT[kind]
                else:
                    value = labels[arg] if arg in labels else int(arg,0)
                    if not -32768<=value<=65535 or (kind=='t' and not 0<=value<512):
                        raise ValueError('immediate out of range')
                    word |= value&65535
            seen.add(addr)
            image[addr] = word
        except (ValueError,KeyError) as e:
            raise ValueError(f'line {line}: {e}') from e
    return image

def disasm(word):
    if word>>27>=len(FORM):
        return 'TRAP'
    name = list(FORM)[word>>27]
    return ' '.join([name]+['r'+str((word>>SHIFT[k])&7) if k in SHIFT else
                            str(word&65535) for k in FORM[name]])

def write_hex(image,path):
    Path(path).write_text(''.join(f'{x:08x}\n' for x in image))

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file')
    parser.add_argument('-o',default='program.hex')
    parser.add_argument('--list',action='store_true')
    args = parser.parse_args()
    image = assemble(Path(args.file).read_text())
    write_hex(image,args.o)
    if args.list:
        for pc,ins in enumerate(image):
            if ins!=OP['HALT']<<27:
                print(f'{pc:03x}  {ins:08x}  {disasm(ins)}')
