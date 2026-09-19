"""Serial audio jobs with an enforced half-core cgroup quota on Linux/WSL."""
import fcntl
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

QUEUE_SECONDS = 600
WORK_SECONDS = 120


@contextmanager
def deadline(seconds, message):
    """Waiting and processing have separate budgets; sleeping waiters consume no CPU."""
    def expired(signum, frame):
        raise SystemExit(message)
    previous_handler = signal.signal(signal.SIGALRM, expired)
    started = time.monotonic()
    previous_timer = signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        if previous_timer[0]:
            remaining = max(.001, previous_timer[0] - (time.monotonic() - started))
            signal.setitimer(signal.ITIMER_REAL, remaining, previous_timer[1])


def serial(main, lock_path=None, wait_seconds=QUEUE_SECONDS, work_seconds=WORK_SECONDS):
    """Wait for the current job, then run with the full processing time allowance."""
    lock_path = lock_path or f'/tmp/voices-audio-{os.getuid()}.lock'
    with open(lock_path, 'a') as lock:
        with deadline(wait_seconds, 'Timed out waiting for the audio queue; source preserved.'):
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with deadline(work_seconds, 'Audio processing timed out; source preserved.'):
                return main()
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def quota():
    try:
        group = Path('/proc/self/cgroup').read_text().strip().split(':')[-1]
        limit, period = Path('/sys/fs/cgroup', group.lstrip('/'), 'cpu.max').read_text().split()
        return None if limit == 'max' else int(limit) / int(period)
    except (OSError, ValueError):
        return None


def run(command, seconds=WORK_SECONDS):
    """No unbounded fallback: failure to obtain the quota leaves sources untouched."""
    unit = 'voices-audio-' + uuid.uuid4().hex
    total_seconds = QUEUE_SECONDS + seconds
    args = ['systemd-run', '--user', '--wait', '--pipe', '--collect', '--quiet',
            '--unit=' + unit, '--working-directory=' + os.getcwd(),
            '-p', 'CPUQuota=50%', '-p', 'MemoryMax=512M', '-p', 'TasksMax=32',
            '-p', f'RuntimeMaxSec={total_seconds}s', '-p', 'TimeoutStopSec=3s',
            '-p', 'KillMode=control-group', *map(str, command)]
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=total_seconds + 10)
    finally:
        # Also clean up after interruption or a lost systemd-run client.
        subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True, timeout=10)


def cli(main):
    current_quota = quota()
    if current_quota is None or current_quota > .5:
        result = run([sys.executable, *sys.argv])
        print(result.stdout, end='')
        print(result.stderr, end='', file=sys.stderr)
        raise SystemExit(result.returncode)
    # Shared across lab instances, end-click repair, CLI cleanup and pack builds.
    serial(main)
