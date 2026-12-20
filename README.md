# APOGEE-16

[Interactive simulation showcase](https://saatwik-ss.github.io/APOGEE/)

**Does forwarding a scheduling opportunity to a message recipient justify the extra selection logic in a small programmable processor?**

APOGEE is a single-issue, interleaved 16-bit processor with a custom 32-bit instruction encoding, per-context mailboxes, a shared scratchpad, atomic exchange, branches, subroutines and ready/valid streams. One source generates 24 organizations. The default has four contexts, bounded receiver priority and a shared 16-step multiplier. It is an experimental soft core intended for synthesis. Verification here used software and a local Boolean backend.

![Clock counts and primitive depth](results/figure.svg)

## Build and execute

Run from this directory with Python 3.11, assertions enabled. The main flow uses the standard library.

```sh
python build.py
python isa.py programs/pipeline.asm --list -o program.hex
python simulate.py programs/pipeline.asm --inputs 1 2 3 4 5 6 7 8
python simulate.py programs/euclid.asm --inputs 156 84 --trace
python -m unittest -v
python bench.py
python gatecheck.py
```

The pipeline emits 204 and the Euclidean algorithm emits 12. The assembler accepts ordinary labels, .org and immediate literals. Read [the ISA](docs/ISA.md) before writing programs. To experiment, use matching options for the generator and simulator. The example below emits a separate specialization. Keep the default file intact for gatecheck and the external testbench.

```sh
python build.py --contexts 8 --policy skip --mul parallel -o rtl/fast.v
python simulate.py programs/atomic.asm --contexts 8 --policy skip --mul parallel --seed 42
```

Available context counts are 1, 2, 4 and 8. Program entry i is word 64i. Only enable a program with enough contexts for the recipients it addresses. Additional contexts start at HALT unless populated. Seeded simulation introduces input gaps, output backpressure and clock-enable pauses. Missing input and circular message dependencies can time out. **plot.py** optionally uses matplotlib 3.10.1 to rebuild the figure.

## What is implemented

- **build.py** constructs a concrete register-transfer circuit using **netlist.py**. Its two backends produce **rtl/apogee.v** and an executable synchronous model. There is a private PC, register bank and single-entry inbox per context. Eligibility is evaluated from each head instruction in parallel. The selected context reads two operands and can commit one instruction. Loads read asynchronous scratch RAM, writes occur on the active edge. The program port is available only under reset.
- **reference.py** independently executes the ISA, models multiplier latency with a countdown and computes multiplication directly. **simulate.py** compares issue events, next PCs, registers, scratch contents, mailboxes, output behavior, stop and fault state every simulated clock. The ISA encoding table and the test stimulus are shared.
- **lower.py** separately reads the generated Verilog subset, expands unsigned expressions into bit-level logic, merges common subexpressions, removes unreachable nodes and compiles a second clock simulator. Generic AND, OR, XOR and 2-to-1 mux nodes have one level each. Each RAM read bit counts as one abstract level after its address. Registers are path boundaries. Memory arrays remain primitive storage. This restricted parser has no four-state, setup/hold, routing, technology library or vendor optimizations. Feed only project-generated RTL.
- **bench.py** generates the benchmark suite and host replay vectors. **gatecheck.py** replays the same workload matrix through Boolean logic, compares against the instruction model, and checks the aggregate cycle counts from the register-transfer run. **results/logic.csv** is an internal logic decomposition. **results/sweep.csv** contains logical storage and simulated results. Selector counts before optimization include unused paths.
- The [board contract](boards/README.md) specifies clocking, reset, image loading, memory initialization, streaming and debug. Pin mapping, host transport, actual clocks and constraints are isolated in the board wrapper. The core contains no device primitives.

## Measured simulation and logic results

The two circuit backends each passed 102 comparisons covering 30,446 active clocks across 24 organizations. Benchmarks include a message ring, independent recurrence loops with multiplication, subtraction-based GCD, atomic lock contention and a stream pipeline. The seven test groups additionally exercise 96 seeded randomized instruction programs, reset-time programming, blocked IO, directed faults, malformed assembly, signed shifts and gate-level random programs. Tests include timeouts for intended deadlocks. This is differential testing with finite stimuli, no exhaustive proof of processor equivalence.

| Four contexts | Pipeline clocks | Parallel loops, clocks | Primitive depth |
|---|---:|---:|---:|
| Slot, serial MUL | 307 | 844 | 70 |
| Skip, serial MUL | 216 | 875 | 104 |
| Relay, serial MUL | 215 | 875 | 104 |
| Slot, parallel MUL | 179 | 208 | 101 |
| Skip, parallel MUL | 112 | 208 | 134 |
| Relay, parallel MUL | 112 | 208 | 134 |

The stream pipeline has 112 issued instructions. Skipping blocked contexts saved 91 clocks relative to slots with serial multiplication. The receiver hint saved only one additional clock. Equal-frequency clock counts favor the parallel multiplier here. Primitive depth increased from 104 to 134 for relay, and it reached 154 at eight contexts. Slot scheduling beat both opportunistic policies on the serial multiplication recurrence. This weakens the case for unconditional receiver priority. The default exposes the research mechanism. For a simpler first comparison use skip. No frequency, power, LUT utilization or silicon speedup follows from this table.

## External verification and synthesis

The following flows are supplied for independent checking. Icarus Verilog, Yosys and Vivado were unavailable in the build environment. They have not been run. The replay uses SystemVerilog port matching. Regenerate default RTL and vectors first.

```sh
python build.py
python bench.py
iverilog -g2012 -s replay -o results/replay.vvp rtl/apogee.v tb/replay.v
vvp results/replay.vvp
yosys -s scripts/synth.ys
```

Vendor synthesis might expand asynchronous memories into distributed storage and replicate instruction ports. A physical implementation needs actual constraints and a host bridge. Verify inferred RAMs, post-route critical paths and output handshakes before deployment. Clock closure may require additional pipeline stages. The highest-value next experiments are a synchronous instruction fetch queue, an inbox depth sweep, and liveness checks under explicit assumptions on host progress.

## Context

[FlexPRET](https://github.com/pretis/flexpret) illustrates hardware thread scheduling and isolation. [XMOS XS1](https://www.xmos.com/download/The-XMOS-XS1-Architecture%281.0%29.pdf) demonstrates hardware threads and channel communication. APOGEE makes the recipient hint, skip arbitration and multiply service organization independently observable in a compact custom ISA. It makes no real-time isolation guarantee and claims no historical priority for hardware messaging or interleaving.
