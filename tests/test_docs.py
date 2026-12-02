"""The documentation keeps up with the code: every environment variable the code reads is in the README's
configuration reference and in .env.example, and the files the quick start relies on work as described."""

import json
import os
import re
import shutil
import subprocess

import pytest

from .conftest import REPO

SRC = REPO / 'src' / 'alquist_trace'
# os.environ.get('X'), os.environ['X'], os.getenv('X') and the providers' setting('X', ...)
READS = re.compile(r"""(?:os\.environ\.get|os\.getenv|os\.environ\[|\bsetting)\(?\s*['"]([A-Z][A-Z0-9_]+)['"]""")


def variables_read_by_the_code() -> set[str]:
    return {name for path in SRC.rglob('*.py') for name in READS.findall(path.read_text(encoding='utf-8'))}


def configuration_reference() -> str:
    readme = (REPO / 'README.md').read_text(encoding='utf-8')
    section = re.search(r'^## Configuration reference\n(.*?)(?=^## )', readme, re.DOTALL | re.MULTILINE)
    assert section, 'README.md has no "## Configuration reference" section'
    return section.group(1)


def test_the_code_reads_the_variables_this_test_looks_for():
    assert {'LLM_PROVIDER', 'LLM_MODEL', 'TRACE_STORAGE', 'OPA_BIN'} <= variables_read_by_the_code()


def test_every_environment_variable_is_in_the_readme_configuration_reference_as_a_table_row():
    rows = set(re.findall(r'^\|\s*`([A-Z][A-Z0-9_]+)`\s*\|', configuration_reference(), re.MULTILINE))
    assert variables_read_by_the_code() - rows == set()


def test_every_environment_variable_is_in_env_example():
    example = (REPO / '.env.example').read_text(encoding='utf-8')
    listed = set(re.findall(r'^#?\s*([A-Z][A-Z0-9_]+)=', example, re.MULTILINE))
    assert variables_read_by_the_code() - listed == set()


def test_the_quick_start_answer_goes_through_a_run_with_the_file_provider(tmp_path, opa_binary, monkeypatch, capsys):
    """README quick start: LLM_PROVIDER=file with examples/t1_loan_answer.md on the demo pack's t1_loan, no API key.
    The answer passes the checks; its citations show each status the README describes."""
    from alquist_trace import cli, evaluate

    monkeypatch.setenv('LLM_PROVIDER', 'file')
    monkeypatch.setenv('LLM_ANSWER_FILE', str(REPO / 'examples' / 't1_loan_answer.md'))
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(REPO / 'packs' / 'demo_equipment_harbourlight'), 't1_loan', '--run-dir', str(run_dir)]) == 0

    verified = json.loads((run_dir / 'stages' / '04-verify.json').read_text(encoding='utf-8'))['data']
    assert (verified['valid'], verified['repaired'], verified['invalid']) == (5, 1, 1)
    assert evaluate.evaluate_runs([run_dir])['overall']['solved'] == 1


@pytest.mark.skipif(os.environ.get('TRACE_DOCKER_TESTS') != '1' or shutil.which('docker') is None, reason='opt-in: TRACE_DOCKER_TESTS=1 and docker')
def test_docker_compose_file_is_valid_and_publishes_the_app_on_port_8000():
    result = subprocess.run(['docker', 'compose', 'config', '--format', 'json'], cwd=REPO, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    service = json.loads(result.stdout)['services']['trace']
    assert [p['published'] for p in service['ports']] == ['8000']


def test_every_image_and_local_link_in_the_docs_exists():
    for page in [REPO / 'README.md', *(REPO / 'docs').glob('*.md')]:
        for target in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', page.read_text(encoding='utf-8')):
            if not target.startswith(('http://', 'https://')):
                assert (page.parent / target).exists(), f'{page.name} links to a missing {target}'


def test_the_norm_pack_guide_names_every_file_the_model_sees():
    from alquist_trace.packs import VISIBLE

    guide = (REPO / 'docs' / 'norm-packs.md').read_text(encoding='utf-8')
    assert [f for f in VISIBLE if f'`{f}`' not in guide] == []
