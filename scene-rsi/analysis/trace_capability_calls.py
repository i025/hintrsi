"""Optional functional-test probe: record Python entries from the candidate library."""
import json
import sys


def trace(frame, event, argument):
    if event == 'call':
        path = frame.f_code.co_filename
        if path.startswith(('/app/library/', '/capabilities/')):
            print('CAPABILITY_CALL ' + json.dumps({'file': path, 'function': frame.f_code.co_name}), flush=True)


sys.setprofile(trace)
