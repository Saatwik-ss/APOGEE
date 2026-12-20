"""Export clock-by-clock issue traces for Pages after running bench.py and gatecheck.py."""
import csv
import json
from pathlib import Path

from bench import parallel, program, ring
from simulate import simulate


def main():
    runs = {}
    with Path('results/sweep.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            name, n, policy, mul = row['name'], int(row['n']), row['policy'], row['mul']
            image = ring(n) if name == 'ring' else parallel(n) if name == 'parallel' else program(name)
            args = {'pipeline': range(1, 9), 'euclid': [156, 84]}.get(name, ())
            trace = []
            result = simulate(image, args, n, policy, mul, trace=trace)
            assert result['cycles'] == int(row['cycles']) and len(trace) == int(row['instructions'])
            assert not result['fault'] and result['outputs'] == json.loads(row['outputs'])
            runs[f'{name}-{n}-{mul}-{policy}'] = dict(cycles=result['cycles'], trace=trace,
                                                       outputs=result['outputs'])
    Path('docs/logic.csv').write_bytes(Path('results/logic.csv').read_bytes())
    Path('docs/traces.json').write_text(json.dumps(runs, separators=(',', ':')) + '\n')
    print(len(runs), 'traces checked against results/sweep.csv')


if __name__ == '__main__':
    main()
