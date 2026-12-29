"""Recover the preceding main watch artifact. No issue or matter data is fetched."""
import hashlib
import io
import os
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

from .json_input import load_bytes, load_file, MAX_BYTES
from .source_watch_engine import (ROOT, _configuration, _hash, _replay, _require, _write,
                                  advance, initial_state, load_state)

# Last verified pre-migration source watch, also documented in research/source-watch.
LEGACY_SHA = '71b2e9cf1e465750647cc1794b9935b4fe4bff84064304a715b65893f7ac537c'
LEGACY_URLS = 'f39121c6b4b3e7145979fb16dc1d006180b1b2fd10bb1f50cb0cfaab709540d2'


def restore(raw, expected_sha256, urls, clock_urls):
    """Check transport integrity before reading explicit files. Never extract arbitrary paths."""
    _require(len(raw) <= 8 * MAX_BYTES and hashlib.sha256(raw).hexdigest() == expected_sha256)
    with ZipFile(io.BytesIO(raw)) as archive:
        def read(name):
            _require(archive.namelist().count(name) == 1)
            _require(archive.getinfo(name).file_size <= MAX_BYTES)
            with archive.open(name) as stream:
                return load_bytes(stream.read(MAX_BYTES + 1))
        if expected_sha256 == LEGACY_SHA:
            _require(_hash(urls) == LEGACY_URLS)
            baseline = read('baseline.json')
            _require(set(baseline) == set(urls))
            legacy = initial_state(urls, baseline, 'artifact:17452022208:sha256:' + LEGACY_SHA)
            state = advance(legacy, read('observed.json'), [], '2026-12-21')['state']
            clocks = initial_state(clock_urls, {}, 'unreviewed clock registry enrolment')
        else:
            state, clocks = read('watch-state.json'), read('clocks/watch-state.json')
        for item, expected in ((state, urls), (clocks, clock_urls)):
            _replay(item)
            _require(item['urls'] == expected)
    return state, clocks


def _api(path):
    repo = os.environ['GITHUB_REPOSITORY']
    _require(re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo))
    return subprocess.run(['gh', 'api', f'repos/{repo}/' + path], stdout=subprocess.PIPE,
                          check=True, timeout=60).stdout


def _previous():
    run_id = int(os.environ['GITHUB_RUN_ID'])
    repo_id = int(os.environ['GITHUB_REPOSITORY_ID'])
    runs = load_bytes(_api('actions/workflows/source-watch.yml/runs?branch=main&per_page=30'))['workflow_runs']
    valid = [r for r in runs if r['id'] < run_id and r['head_branch'] == 'main'
             and r['event'] in ('schedule', 'workflow_dispatch') and r['status'] == 'completed'
             and r['head_repository']['id'] == repo_id]
    _require(valid)
    prior = max(valid, key=lambda r: r['id'])
    choices = load_bytes(_api(f"actions/runs/{prior['id']}/artifacts"))['artifacts']
    matches = [a for a in choices if a['name'] == 'public-source-watch' and a['expired'] is False]
    _require(len(matches) == 1)
    artifact = matches[0]
    _require(artifact['size_in_bytes'] <= 8 * MAX_BYTES and artifact['digest'].startswith('sha256:'))
    return _api(f"actions/artifacts/{int(artifact['id'])}/zip"), artifact['digest'][7:]


def recover(output):
    _require(os.environ.get('GITHUB_REF') == 'refs/heads/main')
    urls, clock_urls = _configuration(False)[1], _configuration(True)[1]
    # A one-run, explicitly reviewed recovery survives an expired/deleted artifact.
    override = ROOT / 'knowledge/source-watch-recovery.json'
    if override.exists() and load_file(override).get('run_number') == int(os.environ['GITHUB_RUN_NUMBER']):
        state = load_state(ROOT / 'knowledge/source-state-recovery.json', urls)
        clocks = load_state(ROOT / 'knowledge/clock-state-recovery.json', clock_urls)
        origin = 'repository recovery'
    else:
        raw, sha = _previous()
        state, clocks = restore(raw, sha, urls, clock_urls)
        origin = 'artifact:sha256:' + sha
    output.mkdir(exist_ok=False)
    (output / 'clocks').mkdir()
    _write(output / 'watch-state.json', state)
    _write(output / 'clocks/watch-state.json', clocks)
    _write(output / 'recovery.json', dict(origin=origin, run_id=os.environ['GITHUB_RUN_ID']))


if __name__ == '__main__':
    recover(Path('source-snapshots'))
