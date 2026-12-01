"""Safety and recovery behavior of the local cold-volume backup command."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / 'scripts/local_backup.py'


@pytest.fixture
def module():
    spec = importlib.util.spec_from_file_location('local_backup', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def runtime():
    env = {'DATABASE_URL':'postgresql://test:secret@postgres:5432/test',
           'REDIS_URL':'redis://redis:6379/0', 'S3_ENDPOINT_URL':'http://minio:9000'}
    config = {'name':'truven', 'services':{}, 'volumes':{}}
    containers = []
    for name in ('web','api','worker','postgres','redis','minio'):
        settings = dict(env) if name in ('api','worker') else {}
        config['services'][name] = {'environment': settings}
        mounts = []
        if name in ('postgres','redis','minio'):
            logical = name + '_data'
            dest = '/var/lib/postgresql/data' if name == 'postgres' else '/data'
            config['volumes'][logical] = {'name':'truven_' + logical}
            mounts = [{'Type':'volume','Name':'truven_' + logical,'Destination':dest}]
        containers.append({'Id':name,'Image':'sha256:' + name,
            'Config':{'Env':[f'{k}={v}' for k,v in settings.items()],
                      'Labels':{'com.docker.compose.project':'truven','com.docker.compose.service':name}},
            'State':{'Running':True,'Health':{'Status':'healthy'}},'Mounts':mounts})
    return config, containers


def test_validates_actual_local_mounts_before_stopping(module, runtime):
    config, containers = runtime
    stores = module.validate_runtime(config, containers)
    assert stores['postgres']['volume'] == 'truven_postgres_data'
    assert stores['minio']['image'] == 'sha256:minio'


@pytest.mark.parametrize('key,url', [('DATABASE_URL','postgresql://u:p@remote/db'),
    ('REDIS_URL','redis://remote:6379/0'),('S3_ENDPOINT_URL','https://remote.example')])
def test_refuses_remote_store_connections(module, runtime, key, url):
    config, containers = runtime
    config['services']['api']['environment'][key] = url
    with pytest.raises(module.BackupError): module.validate_runtime(config, containers)


@pytest.mark.parametrize('change', ['stopped','unhealthy','wrong_project','wrong_volume','bind','stale_env','duplicate','missing','external_volume'])
def test_rejects_ambiguous_or_changed_runtime(module, runtime, change):
    config, containers = runtime
    pg = containers[3]
    if change == 'stopped': pg['State']['Running'] = False
    elif change == 'unhealthy': pg['State']['Health']['Status'] = 'unhealthy'
    elif change == 'wrong_project': pg['Config']['Labels']['com.docker.compose.project'] = 'another'
    elif change == 'wrong_volume': pg['Mounts'][0]['Name'] = 'another_volume'
    elif change == 'bind': pg['Mounts'][0]['Type'] = 'bind'
    elif change == 'stale_env': containers[1]['Config']['Env'] = ['DATABASE_URL=postgresql://other/db']
    elif change == 'duplicate': containers.append(copy.deepcopy(pg))
    elif change == 'missing': containers.pop()
    elif change == 'external_volume': config['volumes']['postgres_data']['external'] = True
    with pytest.raises(module.BackupError): module.validate_runtime(config, containers)


@pytest.mark.parametrize('failure', [None,'archive','stop','interrupt','restart'])
def test_service_recovery_and_completion_marker(module, tmp_path, failure):
    run = module.LocalBackup(tmp_path)
    calls = []
    run.preflight = lambda: ({'name':'truven'}, {name:{'volume':name,'image':'image'} for name in ('postgres','redis','minio')})
    def compose(*args):
        calls.append(args)
        if args[0] == 'stop' and failure == 'stop': raise module.BackupError('stop failed')
        if args[0] == 'start' and failure == 'restart': raise module.BackupError('restart failed')
        return b''
    run.compose = compose
    run.confirm_stopped = lambda: None
    def capture(store, destination):
        if failure == 'archive': raise module.BackupError('archive failed')
        if failure == 'interrupt': raise KeyboardInterrupt()
        destination.write_bytes(b'archive content')
        destination.chmod(0o600)
    run.capture = capture
    if failure:
        with pytest.raises((module.BackupError, KeyboardInterrupt)): run.run()
    else:
        backup = run.run()
        manifest = json.loads((backup/'manifest.json').read_text())
        assert manifest['status'] == 'complete'
        assert set(manifest['files']) == {'compose.config.json','postgres.tar.gz','redis.tar.gz','minio.tar.gz'}
        assert not (backup/'INCOMPLETE').exists()
        assert backup.stat().st_mode & 0o777 == 0o700
        assert (backup/'compose.config.json').stat().st_mode & 0o777 == 0o600
    starts = [c for c in calls if c[0] == 'start']
    assert len(starts) == 2  # attempt app recovery even if store recovery fails
    assert starts[0][-3:] == ('postgres','redis','minio')
    assert starts[1][-3:] == ('api','worker','web')
    if failure:
        backup = next(p for p in tmp_path.iterdir() if p.is_dir())
        assert (backup/'INCOMPLETE').exists()
        assert not (backup/'manifest.json').exists()


def test_preflight_failure_does_not_stop_services(module, tmp_path):
    run = module.LocalBackup(tmp_path)
    def fail(): raise module.BackupError('invalid runtime')
    run.preflight = fail
    run.compose = lambda *args: pytest.fail('must not mutate services')
    with pytest.raises(module.BackupError): run.run()
    assert list(tmp_path.iterdir()) == []


def test_archive_is_streamed_read_only_without_network_or_pull(module, tmp_path, monkeypatch):
    run = module.LocalBackup(tmp_path)
    calls = []
    def command(args, *, stdout=None):
        calls.append(args)
        stdout.write(b'archive')
        return b''
    monkeypatch.setattr(run, 'command', command)
    path = tmp_path/'postgres.tar.gz'
    run.capture({'volume':'local_postgres','image':'sha256:existing'}, path)
    args = calls[0]
    assert 'type=volume,source=local_postgres,target=/source,readonly' in args
    assert args[args.index('--network')+1] == 'none'
    assert '--pull=never' in args
    assert '--read-only' in args
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError): run.capture({'volume':'v','image':'i'}, path)


def test_private_config_and_command_errors_are_not_printed(module, tmp_path, monkeypatch):
    import subprocess
    run = module.LocalBackup(tmp_path)
    def failed(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 1, stdout=b'password=SECRET', stderr=b'token=SECRET')
    monkeypatch.setattr(module.subprocess,'run', failed)
    with pytest.raises(module.BackupError) as error: run.command(['docker','inspect','id'])
    assert 'SECRET' not in str(error.value)


def test_same_project_lock_prevents_overlapping_backups(module, tmp_path):
    with module.backup_lock(tmp_path/'lock'):
        with pytest.raises(module.BackupError):
            with module.backup_lock(tmp_path/'lock'): pytest.fail('overlap')


@pytest.mark.parametrize('running,exit_code', [(True,0),(False,137)])
def test_never_archives_running_or_uncleanly_stopped_stores(module, tmp_path, runtime, running, exit_code):
    _, containers = runtime
    for c in containers: c['State'].update(Running=False,ExitCode=0)
    containers[3]['State'].update(Running=running,ExitCode=exit_code)
    run = module.LocalBackup(tmp_path)
    run.compose = lambda *args: b'ids'
    run.command = lambda args: json.dumps(containers).encode()
    with pytest.raises(module.BackupError): run.confirm_stopped()


@pytest.mark.parametrize('error',[OSError('password=SECRET'),ValueError('token=SECRET')])
def test_cli_hides_uncontrolled_error_details(module, monkeypatch, capsys, error):
    import contextlib
    import sys
    monkeypatch.setattr(sys,'argv',[str(SCRIPT)])
    monkeypatch.setattr(module,'backup_lock',lambda path:contextlib.nullcontext())
    def fail(self): raise error
    monkeypatch.setattr(module.LocalBackup,'run',fail)
    assert module.main() == 1
    assert 'SECRET' not in capsys.readouterr().out


@pytest.mark.parametrize('error',[KeyboardInterrupt(),TimeoutError('archive timeout')])
def test_interrupted_archive_removes_only_its_generated_helper(module, tmp_path, error):
    calls=[]
    run=module.LocalBackup(tmp_path)
    def command(args, **kwargs):
        calls.append(args)
        if args[1] == 'run': raise error
        return b''
    run.command=command
    with pytest.raises(type(error)):
        run.capture({'volume':'v','image':'i'},tmp_path/'archive.tar.gz')
    name=calls[0][calls[0].index('--name')+1]
    assert name.startswith('truven-backup-') and len(name) == 46
    assert calls[1] == ['docker','rm','--force',name]
