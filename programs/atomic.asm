# Scratch word 0 starts at zero. Two contenders, one spinlock.
LI r1, 1
lock0: SWAP r2, r0, r1, 0
BNZ r2, lock0
LD r3, r0, 1
ADDI r3, r3, 1
ST r3, r0, 1
ST r0, r0, 0
SEND r3, 1
HALT
.org 64
LI r1, 1
lock1: SWAP r2, r0, r1, 0
BNZ r2, lock1
LD r3, r0, 1
ADDI r3, r3, 1
ST r3, r0, 1
ST r0, r0, 0
RECV r4
LD r5, r0, 1
OUT r5
HALT
