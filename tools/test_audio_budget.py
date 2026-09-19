"""Queue regressions using sleeping fixtures, without processing production audio."""
import fcntl
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import audio_budget as budget


class AudioQueueTests(unittest.TestCase):
    def waiter(self, lock, wait=3, work=.2):
        script = (
            'import audio_budget as b; '
            'print("waiting", flush=True); '
            f'b.serial(lambda: print("processed", flush=True), {str(lock)!r}, '
            f'wait_seconds={wait}, work_seconds={work})'
        )
        return subprocess.Popen([sys.executable, '-c', script], cwd=Path(__file__).parent,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_busy_job_waits_and_gets_full_processing_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'queue.lock'
            with lock.open('a') as holder:
                fcntl.flock(holder, fcntl.LOCK_EX)
                process = self.waiter(lock)
                try:
                    self.assertEqual(process.stdout.readline().strip(), 'waiting')
                    # Longer than its work budget: waiting must not consume that budget.
                    time.sleep(.35)
                    self.assertIsNone(process.poll())
                    fcntl.flock(holder, fcntl.LOCK_UN)
                    out, err = process.communicate(timeout=5)
                    self.assertEqual(process.returncode, 0, err)
                    self.assertEqual(out.strip(), 'processed')
                finally:
                    if process.poll() is None: process.kill()
                    process.communicate()

    def test_wait_timeout_does_not_run_work_or_unlock_other_job(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'queue.lock'
            with lock.open('a') as holder:
                fcntl.flock(holder, fcntl.LOCK_EX)
                process = self.waiter(lock, wait=.1)
                try:
                    out, err = process.communicate(timeout=5)
                    self.assertNotEqual(process.returncode, 0)
                    self.assertNotIn('processed', out)
                    self.assertIn('waiting for the audio queue', err)
                    with lock.open('a') as probe:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finally:
                    if process.poll() is None: process.kill()
                    process.communicate()

    def test_processing_timeout_releases_lock_for_next_job(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'queue.lock'
            with self.assertRaisesRegex(SystemExit, 'processing timed out'):
                budget.serial(lambda: time.sleep(.2), lock, work_seconds=.03)
            self.assertEqual(budget.serial(lambda: 'next job', lock), 'next job')

    def test_outer_service_budget_includes_wait_and_preserves_resource_limits(self):
        with patch.object(budget.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
            budget.run(['python3', 'fixture.py'])
        call = run.call_args_list[0]
        args = call.args[0]
        self.assertIn('RuntimeMaxSec=720s', args)
        self.assertIn('CPUQuota=50%', args)
        self.assertIn('MemoryMax=512M', args)
        self.assertIn('KillMode=control-group', args)
        self.assertEqual(call.kwargs['timeout'], 730)
        self.assertEqual(run.call_args_list[-1].args[0][:3], ['systemctl', '--user', 'stop'])


if __name__ == '__main__': unittest.main()
