from array import array
from collections import deque
import math


class BuferKadrov:
    # Создаёт хранилище интервалов между кадрами.
    def __init__(self):
        self.times = array("f")
        self.count = 0
        self.total_ms = 0.0
        self.recent = deque(maxlen=10000)
        self.last_at = 0.0
        self.capped = False

    # Сохраняет время одного кадра.
    def add(self, ms, now, *, retain_history=True):
        if not math.isfinite(ms) or not 0 < ms < 60_000:
            return
        self.count += 1
        self.total_ms += ms
        self.last_at = now
        self.recent.append((now, ms))
        if not retain_history:
            return
        if len(self.times) < 1_000_000:
            self.times.append(ms)
        else:
            self.capped = True

    # Убирает старые интервалы из буфера текущего FPS.
    def chislo_poslednih_kadrov(self, now):
        while self.recent and now - self.recent[0][0] > 2:
            self.recent.popleft()
        return len(self.recent)

    # Считает FPS по последним кадрам.
    def tekushchee(self):
        if not self.recent:
            return {"fps": None, "frame_time_ms": None}
        values = [ms for _, ms in self.recent]
        mean = sum(values) / len(values)
        return {
            "fps": round(1000 / mean, 1),
            "frame_time_ms": round(mean, 2),
            "frame_time_max_ms": round(max(values), 2),
        }

    # Считает средний FPS, время кадра и показатель 1% low.
    def summary(self):
        if not self.times:
            return None
        values = sorted(self.times)
        tail = values[-max(1, math.ceil(len(values) * 0.01)) :]
        return {
            "frame_count": self.count,
            "average_fps": round(self.count * 1000 / self.total_ms, 1),
            "one_percent_low_fps": round(1000 / (sum(tail) / len(tail)), 1),
            "mean_frame_time_ms": round(self.total_ms / self.count, 2),
            "p95_frame_time_ms": round(values[math.ceil(0.95 * len(values)) - 1], 2),
            "max_frame_time_ms": round(values[-1], 2),
            "percentiles_capped": self.capped,
        }
