# APOGEE-16 programming reference

The core issues at most one instruction per active clock. Each context owns eight 16-bit registers (r0 always reads zero and discards writes), a 9-bit PC and a one-word mailbox. Context i begins at word 64i. Entry points are conventions, with no code partition enforcement. The code store contains 512 words, data scratchpad 256 halfwords. All arithmetic and PC updates wrap, there are no condition flags, privilege levels, interrupts or implicit stack. Use r7 as a link by convention. Save it explicitly before nested calls.

## Encoding

Bits 31..27 hold the opcode in the table's order starting at zero. Fields d, a and b select registers in bits 26..24, 23..21 and 20..18. Bits 17..16 are ignored and emitted zero. Bits 15..0 hold literal i or absolute word target t. Assembly accepts decimal or Python-style hex and binary integers, signed negative immediates down to -32768 and unsigned up to 65535. Branch labels are absolute. A line may begin with a label followed by a colon. Use # for comments and .org for placement. Unused words contain HALT.

| Code | Syntax | Effect |
|---|---|---|
|0|NOP|Consume an issue slot|
|1|LI d,i|d = i|
|2|MOV d,a|Copy a|
|3–4|ADD / SUB d,a,b|Sum or difference|
|5–7|AND / OR / XOR d,a,b|Bitwise operations|
|8–9|SHL / SHR d,a,b|Logical shift by low four bits of b|
|10|SLTU d,a,b|Unsigned comparison, a less than b|
|11|MUL d,a,b|Low half of product|
|12|ADDI d,a,i|Modular addition|
|13|LD d,a,i|Load scratch[(a+i) mod 256]|
|14|ST b,a,i|Store b to the same address expression|
|15–16|BZ / BNZ a,t|Jump on zero or nonzero|
|17|JMP t|Absolute jump|
|18|CALL d,t|Write fallthrough PC to d and jump|
|19|RET a|Jump to low nine bits of a|
|20|SEND a,i|Wait until inbox i is free, then deposit a|
|21|RECV d|Wait for own inbox, consume word|
|22|IN d|Accept next host input|
|23|OUT a|Queue word when transmit buffer has space|
|24|TID d|Read context ID|
|25|HALT|Stop this context|
|26|SWAP d,a,b,i|Read old scratch value into d and atomically store b|
|27|SAR d,a,b|Signed right shift by low four bits of b|
|28|LUI d,i|Low byte of i shifted left eight|
|29|YIELD|Consume slot and permit normal arbitration, equivalent to NOP in this implementation|
|30–31|TRAP / reserved|Global sticky fault|

A SEND to a nonexistent context faults. There is no cancellation, exception handler or fairness guarantee for shared IO. Mailbox cycles and spinlocks can deadlock. Scratch accesses are globally ordered by issue, including SWAP. A serial MUL reserves its destination context for the next 16 active clocks even when d is r0. Other contexts may issue except another MUL. Its completion can coincide with a different context's writeback. Parallel MUL completes at the issuing edge.

## Scheduling

**slot** advances on every active clock and leaves blocked slots idle. **skip** scans cyclically from a pointer for an eligible head instruction, then advances past the chosen context. **relay** grants a SEND recipient a one-cycle priority hint if eligible. A hinted cycle preserves the normal cursor and cannot create another hint. If the recipient cannot run, the normal winner may execute and the hint is consumed. This bounds consecutive priority overrides. One context can block the entire core only through software dependencies, faults or the shared multiplier's finite service time.

## Replay format

Each whitespace-separated hexadecimal row gives run, input valid, input word, output ready, issue, selected context, PC, instruction, output valid, output word, input ready, done and fault in that order. Compare before each rising edge. Unissued selection fields are diagnostic. A final observation row checks termination.
