"""Serial audio jobs with an enforced quarter-core cgroup quota on Linux/WSL."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import uuid


def quota():
    try:
        group = Path('/proc/self/cgroup').read_text().strip().split(':')[-1]
        limit, period = Path('/sys/fs/cgroup', group.lstrip('/'), 'cpu.max').read_text().split()
        return None if limit == 'max' else int(limit) / int(period)
    except (OSError, ValueError):
        return None


def run(command, seconds=120):
    """No unbounded fallback: failure to obtain the quota leaves sources untouched."""
    unit = 'voices-audio-' + uuid.uuid4().hex
    args = ['systemd-run', '--user', '--wait', '--pipe', '--collect', '--quiet',
            '--unit=' + unit, '--working-directory=' + os.getcwd(),
            '-p', 'CPUQuota=25%', '-p', 'MemoryMax=512M', '-p', 'TasksMax=32',
            '-p', f'RuntimeMaxSec={seconds}s', '-p', 'TimeoutStopSec=3s',
            '-p', 'KillMode=control-group', *map(str, command)]
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=seconds + 10)
    finally:
        # Also clean up after interruption or a lost systemd-run client.
        subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True, timeout=10)


def cli(main):
    if quota() is None or quota() > .25:
        result = run([sys.executable, *sys.argv])
        print(result.stdout, end='')
        print(result.stderr, end='', file=sys.stderr)
        raise SystemExit(result.returncode)
    # Shared across lab instances, CLI cleanup and pack builds. Never queue unbounded jobs.
    with open(f'/tmp/voices-audio-{os.getuid()}.lock', 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Another audio job is active. Retry when it has finished.')
        main()
