"""One serial priority queue for model calls. Interactive requests win between jobs."""
from concurrent.futures import Future
from itertools import count
from queue import PriorityQueue
from threading import Lock, Thread
from time import monotonic


class Scheduler:
    def __init__(self):
        self.lock = Lock()
        self.closed = False
        self.jobs = PriorityQueue()
        self.ids = count()
        self.worker = Thread(target=self.run, daemon=True)
        self.worker.start()

    def submit(self, priority, fn, *args, ttl=None):
        future = Future()
        if not callable(fn):
            raise TypeError("Job must be callable")
        with self.lock:
            if self.closed:
                raise RuntimeError("Scheduler closed")
            expiry = monotonic() + ttl if ttl is not None else None
            self.jobs.put((-priority, next(self.ids), fn, args, future, expiry))
        return future

    def run(self):
        while True:
            _, _, fn, args, future, expiry = self.jobs.get()
            try:
                if fn is None:
                    return
                if not future.set_running_or_notify_cancel():
                    continue
                if expiry is not None and monotonic() >= expiry:
                    future.set_exception(TimeoutError("expired"))
                else:
                    future.set_result(fn(*args))
            except Exception as exc:
                future.set_exception(exc)
            finally:
                self.jobs.task_done()

    def close(self):
        with self.lock:
            if not self.closed:
                self.closed = True
                self.jobs.put((float("inf"), next(self.ids), None, (), None, None))
        self.worker.join()
