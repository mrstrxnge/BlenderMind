"""One serial priority queue for model calls. Interactive requests win between jobs."""
from concurrent.futures import Future
from itertools import count
from queue import PriorityQueue
from threading import Thread
from time import monotonic


class Scheduler:
    def __init__(self):
        self.jobs = PriorityQueue()
        self.ids = count()
        self.worker = Thread(target=self.run, daemon=True)
        self.worker.start()

    def submit(self, priority, fn, *args, ttl=None):
        future = Future()
        self.jobs.put((-priority,next(self.ids),fn,args,future,monotonic()+ttl if ttl else None))
        return future

    def run(self):
        while True:
            _, _, fn, args, future, expiry = self.jobs.get()
            try:
                if fn is None:
                    return
                if expiry and monotonic() > expiry:
                    future.set_exception(TimeoutError("expired"))
                else:
                    future.set_result(fn(*args))
            except Exception as exc:
                future.set_exception(exc)
            finally:
                self.jobs.task_done()

    def close(self):
        self.submit(-1,None)
        self.worker.join()
