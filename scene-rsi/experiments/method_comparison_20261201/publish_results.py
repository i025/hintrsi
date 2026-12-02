"""Prepare this study's GitHub copy and local-data index; never invoke Git."""
import datetime
import gzip
from html import escape, unescape
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / 'k2c-publish'
PREFIX = Path('scene-rsi/experiments/method_comparison_20261201')
DESTINATION = REPO / PREFIX
META = DESTINATION / 'publication'
PROTECTED = {'.git', '.codex', '.agents', '.aws', '.cache', '__pycache__',
             'home', 'backend_home', 'cli_home', 'tmp', 'cache', 'node_modules',
             '.venv', 'venv', 'env'}
CREDENTIAL_NAMES = {'auth.json', 'credentials.json', '.credentials.json', '.netrc',
                    'ssh_key', 'ssh_key.pub', 'id_rsa', 'id_ed25519'}
TEXT_SUFFIXES = {'.py', '.sh', '.md', '.txt', '.json', '.jsonl', '.log', '.sse',
                 '.diff', '.patch', '.toml', '.cfg', '.ini', '.yaml', '.yml', '.csv', '.tsv', '.html'}
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.svg'}
LARGE_DATA_SUFFIXES = {'.blend', '.blend1', '.blend2', '.exr', '.hdr', '.npy', '.npz',
                       '.zip', '.tar', '.tgz', '.gz', '.mp4', '.mov', '.bin'}
COMPRESS_TEXT_BYTES = 4 * 1024 ** 2
MAX_UPLOAD_BYTES = 90 * 1024 ** 2
PATTERNS = [
    re.compile(rb'(?<![A-Za-z0-9_-])(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,})'),
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(rb'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}'),
]
CREDENTIAL_FIELDS = (rb'x-api-key|api[_-]?key|'
                     rb'openai_api_key|anthropic_api_key|access_token|refresh_token|'
                     rb'id_token|client_secret|password|cookie|set-cookie')
FIELD_PATTERNS = [
    # Also match JSON serialized inside trajectory strings (escaped quotes).
    re.compile(rb'(?i)((?:\\*["\x27])(?:authorization|proxy-authorization)'
               rb'(?:\\*["\x27])\s*:\s*(?:\\*["\x27]))'
               rb'((?:Bearer|Basic)[ \t]+[^\\\r\n"\x27]+)(?=\\*["\x27])'),
    re.compile(rb'(?i)((?:\\*["\x27])(?:' + CREDENTIAL_FIELDS +
               rb')(?:\\*["\x27])\s*:\s*(?:\\*["\x27]))([^\\\r\n"\x27]+)(?=\\*["\x27])'),
    re.compile(rb'(?i)(\b(?:authorization|proxy-authorization)\s*:\s*)'
               rb'((?:Bearer|Basic)[ \t]+[^\s\\"\x27,;}]+)'),
    re.compile(rb'(?im)(^[ \t]*(?:export[ \t]+)?(?:' + CREDENTIAL_FIELDS +
               rb')[ \t]*[:=][ \t]*["\x27]?)([^\s\\"\x27,;}]+)'),
]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def policy(path):
    relative = path.relative_to(ROOT)
    parts = relative.parts
    if path.is_symlink():
        return 'excluded', 'Symbolic link; original target is not copied.'
    if (PROTECTED.intersection(parts) or path.name in CREDENTIAL_NAMES
            or path.name.startswith('.env') or path.suffix in {'.pem', '.key', '.pyc', '.sock', '.lock', '.sqlite'}
            or '.sqlite' in path.name or path.name.endswith('.pid')):
        return 'excluded', 'Authentication, cache, environment, process state or protected metadata.'
    if parts[0] == 'legacy_code_archive':
        return 'local', 'Earlier source archive; retain its local index without duplicating it.'
    if 'development_gt' in parts:
        return 'local', 'Authorized development GT remains local; role access is recorded separately.'
    if (path.suffix == '.blend' and path.stat().st_size <= 20 * 1024 ** 2
            and (parts[-3:] in [('student', 'workspace', 'scene.blend'),
                               ('student', 'workspace', 'initial.blend'),
                               ('student-continued-01', 'workspace', 'scene.blend'),
                               ('student-continued-01', 'workspace', 'initial.blend')]
                 or parts == ('inputs', 'initialization', 'initial.blend'))):
        return 'selected', 'Small editable final Student scene or RGB-only camera initialization.'
    if path.suffix in LARGE_DATA_SUFFIXES:
        return 'local', 'Full scene, numerical payload or archive remains local.'
    if parts[0] == 'versions':
        return ('selected', 'Recorded source version.') if path.suffix in TEXT_SUFFIXES or path.name == '.gitignore' else ('local', 'Non-source version payload.')
    if parts[0] == 'runtime':
        if any(part in {'acceptance', 'experiments', 'outputs'} for part in parts[1:]):
            return 'local', 'Inherited historical acceptance/output bundle; active source is published separately.'
        return ('selected', 'Actual shared execution source/configuration.') if path.suffix in TEXT_SUFFIXES or path.name == '.gitignore' else ('local', 'Runtime non-source payload.')
    if 'source_snapshot' in parts or 'inspection' in parts or 'seed' in parts:
        return 'local', 'Repeated source, inspection-tool or seed view; source versions and actual input records are retained.'
    for index, name in enumerate(parts[:-1]):
        folder = ROOT.joinpath(*parts[:index + 1])
        if name == 'runtime' and not (folder / 'capture').exists():
            return 'local', 'Repeated runtime source mount, not an execution session.'
        if name == 'evidence':
            preceding = parts[:index]
            evaluator_output = (preceding[-1:] == ('technical',)
                or preceding[-2:] == ('human_review', 'review'))
            if not evaluator_output:
                return 'local', 'Repeated authorized evidence view; original run records and index remain available.'
    if 'bridge' in parts and path.suffix in IMAGE_SUFFIXES:
        return 'local', 'Repeated model image attachment; actual student/evaluator images are published at their source.'
    if path.suffix in IMAGE_SUFFIXES:
        return ('selected', 'Actual reference, rendered checkpoint, inspection image or report figure.') if path.stat().st_size <= 10 * 1024 ** 2 else ('local', 'Large image remains local.')
    if path.suffix in TEXT_SUFFIXES or path.name == '.gitignore':
        return 'selected', 'Actual source, input, prompt, trajectory, status, feedback, cost or report; selection does not depend on outcome.'
    return 'local', 'Other binary or unclassified artifact remains indexed locally.'


def inventory():
    selected, local, excluded = [], [], []
    for parent, folders, names in os.walk(ROOT, followlinks=False):
        parent = Path(parent)
        for name in list(folders):
            directory = parent / name
            if name in PROTECTED or directory.is_symlink():
                excluded.append({'source': str(directory), 'relative_source': str(directory.relative_to(ROOT)),
                    'kind': 'directory', 'reason': 'Protected runtime directory or symbolic link; contents are not inspected.'})
                folders.remove(name)
        for name in sorted(names):
            path = parent / name
            if not path.is_file() and not path.is_symlink():
                continue
            kind, reason = policy(path)
            row = {'source': str(path), 'relative_source': str(path.relative_to(ROOT)),
                   'bytes': path.lstat().st_size, 'reason': reason}
            {'selected': selected, 'local': local, 'excluded': excluded}[kind].append(row)
    return selected, local, excluded


def redact(raw):
    count = 0
    for pattern in PATTERNS:
        raw, n = pattern.subn(b'REDACTED_CREDENTIAL', raw)
        count += n
    raw, n = re.subn(rb'(https?://)[^\s/<>"\x27]{1,100}:[^\s/@<>"\x27]{1,150}@',
                    rb'\1REDACTED_CREDENTIAL@', raw)
    count += n

    def redact_field(match):
        nonlocal count
        # The local proxy's documented placeholder is not a service credential.
        if match[2] in (b'local-scene', b'REDACTED_CREDENTIAL'):
            return match[0]
        count += 1
        return match[1] + b'REDACTED_CREDENTIAL'

    for pattern in FIELD_PATTERNS:
        raw = pattern.sub(redact_field, raw)
    return raw, count


def rewrite_links(text, source, destination, mapping, local_sources, external):
    """Resolve document links against the source, then use the published filename."""
    def link_target(target):
        url = urlsplit(target)
        if url.scheme or url.netloc or not url.path:
            return target
        path = re.sub(r':\d+$', '', unquote(url.path))
        original = os.path.abspath(source.parent / path)
        published = mapping.get(original)
        if published is None:
            if original not in local_sources and original not in external:
                external.append(original)
            published = PREFIX / ('publication/local-files.json' if original in local_sources
                                  else 'publication/external-references.json')
        relative = quote(os.path.relpath(REPO / published, destination.parent), safe='/')
        return urlunsplit(('', '', relative, url.query, url.fragment))

    def markdown_link(match):
        target = match[2]
        if target.startswith('<'):
            target = '<' + link_target(target[1:-1]) + '>'
        else:
            target = link_target(target)
        return match[1] + target + match[3]

    def html_link(match):
        target = unescape(match[3])
        rewritten = link_target(target)
        if rewritten == target:
            return match[0]
        return match[1] + match[2] + escape(rewritten, quote=True) + match[2]

    if source.suffix == '.md':
        text = re.sub(r'(\]\()(<[^>\n]+>|[^\s)\n]+)([^)\n]*\))', markdown_link, text)
    return re.sub(r'(\b(?:href|src)\s*=\s*)(["\x27])(.*?)\2', html_link, text,
                  flags=re.IGNORECASE)


def prepare():
    """Refresh only the dedicated publication prefix; leave every other checkout path alone."""
    selected, local, excluded = inventory()
    mapping = {row['source']: PREFIX / (row['relative_source'] +
        ('.gz' if row['bytes'] > COMPRESS_TEXT_BYTES and Path(row['source']).suffix in TEXT_SUFFIXES else ''))
        for row in selected}
    local_sources = {row['source'] for row in local}
    previous = json.loads((META / 'file-manifest.json').read_text()) if (META / 'file-manifest.json').exists() else []
    records, external = [], []

    for row in selected:
        source = Path(row['source'])
        published = mapping[row['source']]
        destination = REPO / published
        destination.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        redactions = 0
        if source.suffix in TEXT_SUFFIXES:
            raw, redactions = redact(raw)
        if source.suffix in {'.md', '.html'}:
            raw = rewrite_links(raw.decode('utf-8'), source, destination,
                                mapping, local_sources, external).encode()
        wrapped = published.suffix == '.gz'
        if wrapped:
            with destination.open('wb') as stream:
                with gzip.GzipFile(fileobj=stream, mode='wb', mtime=0, compresslevel=6) as output:
                    output.write(raw)
        else:
            destination.write_bytes(raw)
        if destination.stat().st_size > MAX_UPLOAD_BYTES:
            destination.unlink()
            local.append(dict(row, reason='Publication payload exceeds the per-file size bound; original remains local.'))
            continue
        records.append(dict(row, published=str(published), uploaded_bytes=destination.stat().st_size,
            gzip_wrapped=wrapped, credential_redactions=redactions))
    published_now = {row['published'] for row in records}
    for row in previous:
        old = Path(row['published'])
        if old.is_relative_to(PREFIX) and str(old) not in published_now:
            (REPO / old).unlink(missing_ok=True)
    write(META / 'file-manifest.json', records)
    write(META / 'local-files.json', local)
    write(META / 'excluded-files.json', excluded)
    write(META / 'external-references.json', [{'source': path,
        'reason': 'Outside this study publication; a local path is not a GitHub download URL.'} for path in external])
    summary = {'prepared_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'local_source': str(ROOT), 'destination': str(DESTINATION), 'repository_prefix': str(PREFIX),
        'selected_files': len(records), 'uploaded_bytes': sum(row['uploaded_bytes'] for row in records),
        'local_only_files': len(local), 'excluded_entries': len(excluded),
        'credential_redactions': sum(row['credential_redactions'] for row in records),
        'git_commands_executed': False, 'source_artifacts_modified': False,
        'other_checkout_paths_modified': False, 'selection_uses_quality_scores': False,
        'hash_or_checksum_added': False,
        'limitations': 'This is a publication snapshot of available records. In-progress, interrupted and failed attempts remain present. Historical absolute paths are evidence, not portable execution paths.'}
    write(META / 'summary.json', summary)
    (META / 'README.md').write_text(
        '# Publication record\n\n'
        'This copy includes available source versions, prompts, configurations, engineering checks, '
        'student code, selected images, trajectories, feedback, failure/stop states and costs. '
        'No attempt is selected by score. The experiment report remains authoritative about scientific limitations.\n\n'
        '`file-manifest.json` maps local source files to published files. Text above 4 MiB is gzip-wrapped; '
        'decompress in an analysis copy to restore its original filename. `local-files.json` indexes full scenes, '
        'GT, large data, historical code archives and repeated evidence/runtime views kept on the server. '
        '`excluded-files.json` records credential, cache and environment exclusions. '
        'No credentials or runtime homes are published. `external-references.json` lists references outside this study.\n\n'
        'Only this dedicated publication prefix is refreshed. No Git command, commit, upload, '
        'historical-output restoration or edit to the original experiment is performed by this script.\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    prepare()
