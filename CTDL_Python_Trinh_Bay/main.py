"""Chạy trực tiếp các kịch bản CTDL trong terminal."""
import argparse
import json
from pathlib import Path

from ctdl.simulation import MODES, run_simulation


def main():
    parser = argparse.ArgumentParser(description='CTDL · Drone Swarm MST')
    parser.add_argument('--mode', choices=(*MODES, 'benchmark', 'analyze'), default='demo')
    for key in ('n', 'formation', 'algo', 'weight', 'root', 'seed', 'clusters', 'range', 'auto_connect', 'fail_pct'):
        parser.add_argument('--' + key, default=argparse.SUPPRESS)
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parent / 'results_python')
    parser.add_argument('--quick', action='store_true', help='Benchmark rút gọn để kiểm tra nhanh.')
    options = vars(parser.parse_args())
    mode, out, quick = options.pop('mode'), options.pop('out'), options.pop('quick')
    try:
        if mode == 'analyze':
            from ctdl.benchmark import analyze
            print(json.dumps(analyze(out), indent=2))
        elif mode == 'benchmark':
            from ctdl.benchmark import run_benchmark
            run_benchmark(out, quick)
            print(f'Kết quả: {out.resolve()}')
        else:
            print(json.dumps(run_simulation(mode, **options), ensure_ascii=True, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
