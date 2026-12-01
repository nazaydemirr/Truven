#!/usr/bin/env python3
"""Verify cold backup/restore using only two generated synthetic Compose projects."""
import json
from pathlib import Path
import shutil
import subprocess

from local_backup import LocalBackup, ROOT, backup_lock, private_write
from local_release_check import Rehearsal

SNAPSHOT = '''import hashlib,json,os,boto3,redis
from sqlalchemy import text
from app.db import create_database_engine
report={}
with create_database_engine(os.environ['DATABASE_URL']).connect() as c:
    c.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'))
    for table in c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")).scalars().all():
        rows=c.execute(text('SELECT row_to_json(t)::text FROM "'+table+'" t ORDER BY row_to_json(t)::text')).scalars().all()
        report[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
r=redis.Redis.from_url(os.environ['REDIS_URL'])
keys=sorted(r.scan_iter())
report['redis']={'keys':len(keys),'sha256':hashlib.sha256(b''.join(k+b'\\0'+(r.dump(k) or b'') for k in keys)).hexdigest()}
s=boto3.client('s3',endpoint_url=os.environ['S3_ENDPOINT_URL'],aws_access_key_id=os.environ['S3_ACCESS_KEY'],aws_secret_access_key=os.environ['S3_SECRET_KEY'])
objects=[]
for page in s.get_paginator('list_objects_v2').paginate(Bucket=os.environ['S3_BUCKET']):
    for obj in page.get('Contents',[]):
        body=s.get_object(Bucket=os.environ['S3_BUCKET'],Key=obj['Key'])['Body']
        h=hashlib.sha256()
        try:
            for chunk in iter(lambda:body.read(1024*1024),b''):h.update(chunk)
        finally:body.close()
        objects.append((obj['Key'],obj['Size'],h.hexdigest()))
report['minio']={'objects':len(objects),'sha256':hashlib.sha256(json.dumps(sorted(objects)).encode()).hexdigest()}
print(json.dumps(report,sort_keys=True))
'''


def main():
    source, target = Rehearsal(), Rehearsal()
    backup = None
    backup_root = ROOT / 'backups' / source.project
    report = {'status':'failed','source_project':source.project,'restore_project':target.project,
              'synthetic_data_only':True,'existing_application_mutated':False,'cleanup_completed':False}
    output = ROOT / 'test-artifacts/local-backup'
    output.mkdir(parents=True, exist_ok=True)
    try:
        print('Creating isolated synthetic source: ' + source.project, flush=True)
        source.compose('up','-d','--build','api','worker','web')
        source.ready()
        source.e2e()
        # e2e restarts API/worker; wait for Docker's worker health probe as well.
        source.compose('start','--wait','--wait-timeout','120','postgres','redis','minio','api','worker','web')
        source.compose('exec','-T','api','python','-c',
            "import os,redis; r=redis.Redis.from_url(os.environ['REDIS_URL']); r.set('backup-check:value','sentinel'); r.rpush('backup-check:list','first','second')")
        before = json.loads(source.compose('exec','-T','api','python','-c',SNAPSHOT))
        print('Taking a cold backup and checking source recovery...', flush=True)
        with backup_lock(ROOT / '.local-backup.lock'):
            backup = LocalBackup(backup_root, project=source.project,
                env_file=ROOT / '.env.example',env=source.env).run()
        after = json.loads(source.compose('exec','-T','api','python','-c',SNAPSHOT))
        assert before == after, 'Source data changed during cold backup'
        manifest = json.loads((backup/'manifest.json').read_text())
        # Restore only into newly created volumes belonging to another generated project.
        target.env.update(source.env)
        target.env.update(TRUVEN_API_PORT=target.origin.rsplit(':',1)[1],
                          TRUVEN_WEB_PORT=target.web_origin.rsplit(':',1)[1])
        # The target's original console port must remain distinct from the source.
        from local_release_check import free_port
        target.env['TRUVEN_MINIO_CONSOLE_PORT'] = str(free_port())
        print('Restoring three archives into: ' + target.project, flush=True)
        for service, store in manifest['stores'].items():
            logical = service + '_data'
            volume = target.project + '_' + logical
            subprocess.run(['docker','volume','create','--label','com.docker.compose.project='+target.project,
                            '--label','com.docker.compose.volume='+logical,volume],
                            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with (backup/(service+'.tar.gz')).open('rb') as archive:
                subprocess.run(['docker','run','--rm','-i','--pull=never','--network','none','--read-only',
                    '--mount','type=volume,source='+volume+',target=/restore','--entrypoint','tar',
                    store['archive_image'],'-C','/restore','-xzf','-'], stdin=archive,check=True,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=300)
        ids = source.compose('ps','-q',*('api','worker','web','postgres','redis','minio')).decode().split()
        containers = json.loads(subprocess.run(['docker','inspect',*ids],check=True,capture_output=True).stdout)
        images = {c['Config']['Labels']['com.docker.compose.service']:c['Image'] for c in containers}
        images['migrate'] = images['api']
        override = backup/'restore-images.json'
        private_write(override,json.dumps({'services':{s:{'image':image} for s,image in images.items()}}))
        target.compose('--file',str(override),'up','-d','--no-build','--pull','never','api','worker','web')
        target.ready()
        restored = json.loads(target.compose('exec','-T','api','python','-c',SNAPSHOT))
        assert before == restored, 'Restored store content differs'
        report.update(status='passed',source_recovered_unchanged=True,all_store_hashes_equal=True,
                      table_count=len(before)-2,redis_keys=before['redis']['keys'],
                      object_count=before['minio']['objects'],archive_files=manifest['files'])
        print('All table, Redis and object-content hashes match.',flush=True)
    except BaseException as error:
        report['failure_type'] = type(error).__name__
        raise
    finally:
        results=[]
        for run in (target,source):
            try:
                run.compose('down','--volumes','--remove-orphans')
                results.append(True)
            except Exception:
                results.append(False)
        # Remove only this run's generated synthetic backup (never a user backup).
        if backup_root.exists() and backup_root.parent == ROOT/'backups' and backup_root.name == source.project:
            shutil.rmtree(backup_root)
        report['cleanup_completed'] = all(results)
        (output/'restore-check.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Evidence: ' + str(output/'restore-check.json'),flush=True)
    if not report['cleanup_completed']:
        raise RuntimeError('Synthetic backup test cleanup failed')


if __name__ == '__main__':
    main()
