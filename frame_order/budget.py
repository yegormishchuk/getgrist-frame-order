from time import monotonic


class Budget:
    def __init__(self, seconds, clock=monotonic, started=None):
        self.clock = clock
        self.deadline = (clock() if started is None else started) + seconds

    def can_work(self, reserve_seconds=0):
        return self.clock() + reserve_seconds < self.deadline
