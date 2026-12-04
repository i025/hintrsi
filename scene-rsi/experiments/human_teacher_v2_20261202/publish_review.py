"""Publish this experiment snapshot, keeping human labels and account metadata local."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('publication', ROOT.parent / 'scene-rsi-method-comparison-01/publish_results.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
publication.ROOT = ROOT
publication.PREFIX = Path('scene-rsi/experiments/human_teacher_v2_20261202')
publication.DESTINATION = publication.REPO / publication.PREFIX
publication.META = publication.DESTINATION / 'publication'
publication.COMPRESS_TEXT_BYTES = 8 * 1024 ** 2
publication.TEXT_SUFFIXES.update({'.js', '.css', '.code-workspace'})
original_policy = publication.policy


def policy(path):
    relative = path.relative_to(ROOT)
    if 'annotations' in relative.parts or relative.as_posix() == 'continuation_20261204/quota_check.json':
        return 'excluded', 'Private human labels or account-specific quota response; do not publish.'
    if relative.as_posix() in ('review_ui/server.json', 'review_ui/server.log'):
        return 'excluded', 'Local preview process record.'
    if relative.parts[:2] == ('review_ui', 'public'):
        return 'selected', 'Explicitly packaged review assets; includes no authentication or GT directories.'
    return original_policy(path)


publication.policy = policy
if __name__ == '__main__':
    publication.prepare()
