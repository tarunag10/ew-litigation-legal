"""Read the pinned package version from the repository manifests; no network."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = 'ew-litigation-legal'
MANIFESTS = (ROOT / 'plugin.json', ROOT / '.codex-plugin' / 'plugin.json')


def manifest_version(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('name') != NAME:
        raise ValueError('invalid plugin manifest')
    version = data.get('version')
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('invalid plugin version')
    return version


def version():
    """Return one version only when every repository manifest agrees."""
    values = {manifest_version(path) for path in MANIFESTS}
    if len(values) != 1:
        raise ValueError('plugin manifests disagree on version')
    return values.pop()


def add_version(parser):
    """Attach a consistent --version flag to an argparse entry point."""
    try:
        value = version()
    except (OSError, ValueError):
        value = 'unavailable'
    parser.add_argument('--version', action='version',
                        version='%(prog)s ' + NAME + ' ' + value)
    return parser


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='emit structured metadata')
    args = parser.parse_args()
    try:
        value = version()
    except (OSError, ValueError):
        raise SystemExit('unable to read consistent plugin manifests')
    if args.json:
        print(json.dumps({'name': NAME, 'version': value, 'manifests': len(MANIFESTS)},
                         sort_keys=True))
    else:
        print(NAME + ' ' + value)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
