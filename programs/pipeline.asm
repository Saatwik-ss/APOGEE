# Read eight samples, square them on context 1 and accumulate on context 2.
.org 0
LI r2, 8
source: IN r1
SEND r1, 1
ADDI r2, r2, -1
BNZ r2, source
HALT
.org 64
LI r2, 8
square: RECV r1
MUL r3, r1, r1
SEND r3, 2
ADDI r2, r2, -1
BNZ r2, square
HALT
.org 128
LI r2, 8
sum: RECV r1
ADD r3, r3, r1
ADDI r2, r2, -1
BNZ r2, sum
OUT r3
HALT
.org 192
HALT
