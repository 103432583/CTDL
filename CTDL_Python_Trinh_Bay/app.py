"""Máy chủ web CTDL chạy trên localhost bằng thư viện chuẩn Python."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ctdl.benchmark import SETS, read_rows
from ctdl.simulation import run_simulation

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
DATA = {'original': ROOT / 'results_goc', 'python': ROOT / 'results_python'}
CHARTS = ('fig1_sparse_scaling.png', 'fig2_theory_vs_empirical.png', 'fig3_density_impact.png',
          'fig4_union_advantage.png', 'fig5_binomial_properties.png', 'fig6_creativity_battery_fault.png')
STATIC = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript'), '/scene.js': ('scene.js', 'text/javascript'),
          '/charts.js': ('charts.js', 'text/javascript')}
OPTIONS = {'n', 'formation', 'algo', 'weight', 'seed', 'clusters', 'fail_pct', 'root', 'range', 'auto_connect'}


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, value, status=200):
        self.send_bytes(json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8'),
                        'application/json; charset=utf-8', status)

    def do_GET(self):
        url = urlsplit(self.path)
        route = url.path
        query = parse_qs(url.query)
        try:
            if route in STATIC:
                name, mime = STATIC[route]
                content = (WEB / name).read_bytes()
                if route == '/' and getattr(self.server, 'presentation', False):
                    content = content.replace(b'<body>', b'<body data-presentation>', 1)
                self.send_bytes(content, mime + '; charset=utf-8')
                return
            if route == '/api/benchmark':
                key = query.get('source', ['original'])[0]
                if key not in DATA:
                    raise ValueError('Nguồn dữ liệu không hợp lệ.')
                root = DATA[key]
                if not (root / 'summary_metrics.json').is_file():
                    self.send_json({'error': 'Chưa có benchmark Python. Hãy chạy main.py --mode benchmark.'}, 404)
                    return
                meta = root / 'benchmark_meta.json'
                self.send_json({'source': key, 'titles': SETS,
                                'datasets': {name: read_rows(root, name) for name in SETS},
                                'charts': list(CHARTS) if key == 'original' else [],
                                'summary': json.loads((root / 'summary_metrics.json').read_text(encoding='utf-8')),
                                'meta': json.loads(meta.read_text(encoding='utf-8')) if meta.is_file() else {}})
                return
            if route.startswith('/charts/'):
                name = route.removeprefix('/charts/')
                if name in CHARTS:
                    self.send_bytes((DATA['original'] / 'charts' / name).read_bytes(), 'image/png')
                    return
            if route.startswith('/csv/'):
                parts = route.split('/')
                if len(parts) == 4 and parts[2] in DATA and parts[3] in SETS:
                    self.send_bytes((DATA[parts[2]] / f'{parts[3]}.csv').read_bytes(), 'text/csv; charset=utf-8')
                    return
            self.send_json({'error': 'Không tìm thấy dữ liệu.'}, 404)
        except (ValueError, OSError) as exc:
            self.send_json({'error': str(exc)}, 400)

    def do_POST(self):
        if self.path != '/api/run':
            self.send_json({'error': 'Không tìm thấy chức năng.'}, 404)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('Kích thước yêu cầu không hợp lệ.')
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict) or set(request) - OPTIONS - {'mode'}:
                raise ValueError('Tham số không hợp lệ.')
            if any(not isinstance(value, (str, int, float, bool)) for value in request.values()):
                raise ValueError('Kiểu dữ liệu không hợp lệ.')
            mode = request.pop('mode', 'demo')
            self.send_json(run_simulation(mode, **request))
        except (ValueError, TypeError, OverflowError) as exc:
            self.send_json({'error': str(exc)}, 400)


def main():
    parser = argparse.ArgumentParser(description='Mở giao diện web CTDL trên máy này.')
    parser.add_argument('--port', type=int, default=8501)
    parser.add_argument('--presentation', action='store_true',
                        help='Mở giao diện trình bày ba tab.')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        server.presentation = args.presentation
        print(f'CTDL đang chạy tại http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
