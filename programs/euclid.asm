# Greatest common divisor by repeated subtraction, including zero inputs
IN r1
IN r2
CALL r7, gcd
OUT r1
HALT
gcd: BZ r2, done
BZ r1, copy
SLTU r3, r1, r2
BNZ r3, smaller
SUB r1, r1, r2
JMP gcd
smaller: SUB r2, r2, r1
JMP gcd
copy: MOV r1, r2
done: RET r7
