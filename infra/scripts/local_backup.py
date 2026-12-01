#!/usr/bin/env python3
"""Create a private, consistent cold backup of the three local Compose volumes."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
SERVICES = ('web', 'api', 'worker', 'postgres', 'redis', 'minio')
STORES = {'postgres': ('postgres_data', '/var/lib/postgresql/data'),
          'redis': ('redis_data', '/data'), 'minio': ('minio_data', '/data')}


class BackupError(RuntimeError):
    pass


def validate_runtime(config, containers):
    """Refuse remote, stale, partial or unexpected mounts before any downtime."""
    project = config.get('name')
    if not project:
        raise BackupError('Compose proje adı bulunamadı.')
    indexed = {}
    for container in containers:
        labels = container.get('Config', {}).get('Labels', {}) or {}
        service = labels.get('com.docker.compose.service')
        if service not in SERVICES:
            continue
        if labels.get('com.docker.compose.project') != project or service in indexed:
            raise BackupError('Container proje kapsamı belirsiz.')
        state = container.get('State', {})
        if not state.get('Running') or state.get('Health', {}).get('Status', 'healthy') != 'healthy':
            raise BackupError('Tüm yerel servisler çalışır ve sağlıklı olmalı.')
        indexed[service] = container
        actual_env = dict(item.split('=', 1) for item in container['Config'].get('Env', []) if '=' in item)
        expected_env = config['services'][service].get('environment', {})
        if any(actual_env.get(key) != str(value) for key, value in expected_env.items()):
            raise BackupError('Çalışan servis ayarı Compose ayarıyla eşleşmiyor; önce servisleri güncelleyin.')
        if service in ('api', 'worker'):
            for key, host in (('DATABASE_URL', 'postgres'), ('REDIS_URL', 'redis'), ('S3_ENDPOINT_URL', 'minio')):
                try:
                    valid = urlsplit(actual_env.get(key, '')).hostname == host
                except ValueError:
                    valid = False
                if not valid:
                    raise BackupError('Yalnız yerel Compose veri depoları yedeklenebilir.')
    if set(indexed) != set(SERVICES):
        raise BackupError('Altı yerel servisin tamamı çalışıyor olmalı.')
    stores = {}
    for service, (logical, destination) in STORES.items():
        definition = config.get('volumes', {}).get(logical, {})
        name = definition.get('name')
        if not name or definition.get('external') or definition.get('driver_opts') or definition.get('driver', 'local') != 'local':
            raise BackupError('Yalnız Compose tarafından yönetilen yerel named volume desteklenir.')
        matches = [m for m in indexed[service].get('Mounts', []) if m.get('Destination') == destination]
        if len(matches) != 1 or matches[0].get('Type') != 'volume' or matches[0].get('Name') != name:
            raise BackupError('Çalışan veri volume eşlemesi beklenenden farklı.')
        stores[service] = {'volume': name, 'image': indexed[service]['Image']}
    # The PostgreSQL Alpine image contains tar/gzip; MinIO need not contain a shell.
    for store in stores.values():
        store['archive_image'] = indexed['postgres']['Image']
    return stores


@contextmanager
def backup_lock(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BackupError('Başka bir yerel yedekleme çalışıyor.') from None
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def private_write(path, content):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())


def file_info(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return {'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


class LocalBackup:
    def __init__(self, output_dir, *, project=None, env_file=None, env=None):
        self.output_dir = Path(output_dir)
        self.env = dict(os.environ if env is None else env)
        self.base = ['docker', 'compose', '--file', str(ROOT / 'docker-compose.yml'),
                     '--project-directory', str(ROOT)]
        if env_file is not None:
            self.base += ['--env-file', str(Path(env_file).resolve())]
        if project is not None:
            self.base += ['--project-name', project]
        self.phase = 'ön kontrol'

    def command(self, args, *, stdout=None):
        result = subprocess.run(args, cwd=ROOT, env=self.env,
                                stdout=subprocess.PIPE if stdout is None else stdout,
                                stderr=subprocess.PIPE, timeout=300)
        if result.returncode:
            # Compose/inspect output may contain credentials. Never echo it.
            raise BackupError('Yerel yedekleme komutu başarısız: ' + self.phase)
        return result.stdout

    def compose(self, *args):
        return self.command(self.base + list(args))

    def preflight(self):
        config = json.loads(self.compose('config', '--format', 'json'))
        ids = self.compose('ps', '-q', *SERVICES).decode().split()
        if not ids:
            raise BackupError('Çalışan yerel servis bulunamadı.')
        containers = json.loads(self.command(['docker', 'inspect', *ids]))
        return config, validate_runtime(config, containers)

    def capture(self, store, destination):
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        helper = 'truven-backup-' + uuid4().hex
        with os.fdopen(fd, 'wb') as handle:
            try:
                self.command(['docker', 'run', '--name', helper, '--rm', '--pull=never', '--network', 'none',
                              '--read-only', '--security-opt', 'no-new-privileges:true',
                              '--mount', 'type=volume,source=' + store['volume'] + ',target=/source,readonly',
                              '--entrypoint', 'tar', store.get('archive_image', store['image']),
                              '-C', '/source', '-czf', '-', '.'], stdout=handle)
            except BaseException:
                try:
                    self.command(['docker', 'rm', '--force', helper])
                except Exception:
                    pass  # It may already have exited and been removed by --rm.
                raise
            handle.flush()
            os.fsync(handle.fileno())

    def confirm_stopped(self):
        ids = self.compose('ps', '--all', '-q', *SERVICES).decode().split()
        containers = json.loads(self.command(['docker', 'inspect', *ids])) if ids else []
        if len(containers) != len(SERVICES) or any(c['State']['Running'] for c in containers):
            raise BackupError('Arşivleme öncesi tüm servisler durmamış.')
        for container in containers:
            service = container['Config']['Labels']['com.docker.compose.service']
            if service in STORES and container['State']['ExitCode'] != 0:
                raise BackupError('Veri deposu düzgün kapanmadı; yedek alınmadı.')

    def restart(self):
        self.phase = 'servisleri yeniden başlatma'
        print('Veri ve uygulama servisleri yeniden başlatılıyor...', flush=True)
        try:
            self.compose('start', '--wait', '--wait-timeout', '120', 'postgres', 'redis', 'minio')
        finally:
            self.compose('start', '--wait', '--wait-timeout', '120', 'api', 'worker', 'web')

    def run(self):
        config, stores = self.preflight()
        self.output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        backup = self.output_dir / ('truven-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid4().hex[:8])
        backup.mkdir(mode=0o700)
        print('Yedek hedefi: ' + str(backup), flush=True)
        private_write(backup / 'INCOMPLETE', 'Bu yedek henüz tamamlanmadı. manifest.json olmadan tamamlandı sayılmaz.\n')
        private_write(backup / 'compose.config.json', json.dumps(config, ensure_ascii=False, indent=2) + '\n')
        self.phase = 'servisleri durdurma'
        try:
            # Set recovery scope before stop: even a partial stop must be recovered.
            print('Bakım aralığı başladı; yerel servisler durduruluyor...', flush=True)
            self.compose('stop', '--timeout', '120', *SERVICES)
            self.confirm_stopped()
            self.phase = 'veri arşivleme'
            for service, store in stores.items():
                print('Volume arşivleniyor: ' + service, flush=True)
                self.capture(store, backup / (service + '.tar.gz'))
        finally:
            self.restart()
        files = {path.name: file_info(path) for path in sorted(backup.iterdir()) if path.name != 'INCOMPLETE'}
        manifest = {'format_version': 1, 'status': 'complete', 'kind': 'local-cold-volume-backup',
                    'created_at': datetime.now(timezone.utc).isoformat(), 'project': config['name'],
                    'stores': stores, 'files': files, 'services_restarted': True,
                    'contains_sensitive_data': True, 'encrypted': False}
        private_write(backup / 'manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        (backup / 'INCOMPLETE').unlink()
        return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'backups')
    parser.add_argument('--project', help='Mevcut Compose proje adı; varsayılan Compose ayarından alınır.')
    parser.add_argument('--env-file', type=Path, help='Varsayılan proje .env dosyası yerine kullanılacak dosya.')
    args = parser.parse_args()
    try:
        with backup_lock(ROOT / '.local-backup.lock'):
            result = LocalBackup(args.output_dir, project=args.project, env_file=args.env_file).run()
        print('Yedek tamamlandı; servisler yeniden hazır: ' + str(result))
        return 0
    except KeyboardInterrupt:
        print('Yedekleme kesildi. Servisleri docker compose ps ile kontrol edin; INCOMPLETE yedeği kullanmayın.')
        return 130
    except BackupError as error:
        print(str(error))
        print('Yedek tamamlanamadı. Servisleri docker compose ps ile kontrol edin; INCOMPLETE yedeği kullanmayın.')
        return 1
    except (OSError, ValueError, subprocess.TimeoutExpired):
        print('Yedek tamamlanamadı. Servisleri docker compose ps ile kontrol edin; INCOMPLETE yedeği kullanmayın.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
