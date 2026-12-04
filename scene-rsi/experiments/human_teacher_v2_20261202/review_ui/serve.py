"""Local review files and versioned, explicitly submitted human annotations."""
import argparse
import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = 'scene-human-teacher-review-v1'
EXPERIMENT = 'human-teacher-01'


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, annotations, **kwargs):
        self.annotations = annotations
        super().__init__(*args, directory=str(HERE / 'public'), **kwargs)

    def response(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/api/annotations':
            latest = self.annotations / 'latest.json'
            value = json.loads(latest.read_text()) if latest.exists() else {
                'schema': SCHEMA, 'experiment': EXPERIMENT, 'annotations': {}, 'exposures': {}}
            self.response(200, value)
        else:
            super().do_GET()

    def do_POST(self):
        if self.path != '/api/annotations':
            self.response(404, {'error': 'Unknown endpoint'})
            return
        try:
            value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if value['schema'] != SCHEMA or value['experiment'] != EXPERIMENT:
                raise ValueError('This annotation file belongs to a different review.')
            if not isinstance(value['annotations'], dict) or not isinstance(value['exposures'], dict):
                raise ValueError('Expected annotation and exposure records.')
        except (ValueError, KeyError, TypeError) as error:
            self.response(400, {'error': str(error)})
            return
        self.annotations.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now(datetime.timezone.utc)
        value['saved_at'] = timestamp.isoformat()
        destination = self.annotations / (timestamp.strftime('%Y%m%dT%H%M%S.%fZ') + '.json')
        body = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
        with destination.open('x') as stream:
            stream.write(body)
        (self.annotations / 'latest.json').write_text(body)
        self.response(200, {'saved': str(destination)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--annotations', type=Path, default=HERE / 'annotations')
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), partial(Handler, annotations=args.annotations))
    print(f'Human review: http://127.0.0.1:{args.port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
