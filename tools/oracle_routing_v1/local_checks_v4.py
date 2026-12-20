"""ORACLE v4 offline regression queue. No model calls or shell jobs."""
import argparse
import datetime as dt
import io
import json
from pathlib import Path
import sqlite3
import sys
import unittest

ROOT = Path(__file__).resolve().parent


def audit():
    # Deny connections and child processes in this Python worker.
    denied = []
    def guard(event, args):
        if event in ('socket.connect', 'socket.sendto', 'socket.getaddrinfo',
                     'subprocess.Popen', 'os.system'):
            denied.append(event)
            raise PermissionError(event)
    sys.addaudithook(guard)
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ['test_project_teacher', 'test_bbs2' if (ROOT/'test_bbs2.py').is_file() else 'test_bridge'])
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    report = dict(tests=result.testsRun, failures=len(result.failures),
                  errors=len(result.errors), skipped=len(result.skipped),
                  denied=denied, training=False, inference=False)
    report['ok'] = (result.wasSuccessful() and not result.skipped
                    and result.testsRun >= 14 and not denied)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['enqueue','tick','run','status','pause','resume'])
    args = parser.parse_args()
    state = ROOT / 'local-state-v4'
    state.mkdir(mode=0o700, exist_ok=True)
    db = sqlite3.connect(state/'checks.sqlite3', timeout=5)
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS jobs(slot TEXT PRIMARY KEY, result TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY)')
    now = dt.datetime.now(dt.timezone.utc)
    slot = now.strftime('%Y-%m-%dT%H')
    # One short local test suite per UTC hour. Crash before commit leaves it pending.
    with db:
        db.execute('BEGIN IMMEDIATE')
        if args.action == 'pause':
            db.execute("INSERT OR IGNORE INTO settings VALUES('paused')")
        if args.action == 'resume':
            db.execute("DELETE FROM settings WHERE key='paused'")
        paused = bool(db.execute("SELECT 1 FROM settings WHERE key='paused'").fetchone())
        if not paused and args.action in ('enqueue','tick'):
            db.execute('INSERT OR IGNORE INTO jobs VALUES(?,NULL)', (slot,))
    failed = False
    with db:
        db.execute('BEGIN IMMEDIATE')
        paused = bool(db.execute("SELECT 1 FROM settings WHERE key='paused'").fetchone())
        row = db.execute('SELECT slot FROM jobs WHERE result IS NULL ORDER BY slot LIMIT 1').fetchone()
        ran = False
        if row and not paused and args.action in ('run','tick'):
            report = audit()
            failed = not report['ok']
            db.execute('UPDATE jobs SET result=? WHERE slot=?',(json.dumps(report),row[0]))
            ran = True
        latest = db.execute('SELECT slot,result FROM jobs WHERE result IS NOT NULL ORDER BY slot DESC LIMIT 1').fetchone()
        print(json.dumps(dict(paused=paused, ran=ran,
            pending=db.execute('SELECT count(*) FROM jobs WHERE result IS NULL').fetchone()[0],
            completed=db.execute('SELECT count(*) FROM jobs WHERE result IS NOT NULL').fetchone()[0],
            latest=latest and [latest[0],json.loads(latest[1])])))
    db.close()
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
