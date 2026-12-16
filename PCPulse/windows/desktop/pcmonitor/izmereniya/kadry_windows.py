import ctypes as c
import os
import struct
import threading
import time
import uuid

from .raschet_kadrov import BuferKadrov

U8, U16, U32, U64 = c.c_uint8, c.c_uint16, c.c_uint32, c.c_uint64
I64, Ptr, P = c.c_int64, c.c_void_p, c.POINTER


class Guid(c.Structure):
    _fields_ = [("data1", U32), ("data2", U16), ("data3", U16), ("data4", U8 * 8)]


DXGI = Guid.from_buffer_copy(uuid.UUID("ca11c036-0102-4a2d-a6ad-f03cfed5d3c9").bytes_le)
DXGI_PROVIDER = bytes(DXGI)
PRESENT_START = 42
PRESENT_STOP = 43
DXGI_PRESENT_TEST = 0x00000001
PROCESS_TRACE_MODE_REAL_TIME = 0x00000100
PROCESS_TRACE_MODE_RAW_TIMESTAMP = 0x00001000
PROCESS_TRACE_MODE_EVENT_RECORD = 0x10000000
INVALID_TRACE_HANDLE = (1 << 64) - 1
FRAME_SOURCE = "Windows ETW · DXGI Present"
WAITING_FOR_FRAMES = "FPS: ожидаем кадры DXGI"


class WnodeHeader(c.Structure):
    _fields_ = [
        ("buffer_size", U32), ("provider_id", U32), ("historical_context", U64),
        ("timestamp", I64), ("guid", Guid), ("client_context", U32), ("flags", U32),
    ]


class TraceProperties(c.Structure):
    _fields_ = [
        ("wnode", WnodeHeader),
        *[(name, U32) for name in (
            "buffer_size", "min_buffers", "max_buffers", "max_file_size",
            "mode", "flush_timer", "enable_flags", "age_limit", "number_of_buffers",
            "free_buffers", "events_lost", "buffers_written", "log_buffers_lost",
            "realtime_buffers_lost",
        )],
        ("logger_thread", Ptr), ("log_file_name_offset", U32), ("logger_name_offset", U32),
    ]


class EventDescriptor(c.Structure):
    _fields_ = [
        ("id", U16), ("version", U8), ("channel", U8), ("level", U8), ("opcode", U8),
        ("task", U16), ("keyword", U64),
    ]


class EventHeader(c.Structure):
    _fields_ = [
        ("size", U16), ("header_type", U16), ("flags", U16), ("event_property", U16),
        ("thread_id", U32), ("process_id", U32), ("timestamp", I64),
        ("provider", Guid), ("descriptor", EventDescriptor), ("cpu_time", U64),
        ("activity", Guid),
    ]


class EventRecord(c.Structure):
    _fields_ = [
        ("header", EventHeader), ("buffer_context", U32), ("extended_count", U16),
        ("data_length", U16), ("extended_data", Ptr), ("data", Ptr), ("user_context", Ptr),
    ]


class LegacyTraceHeader(c.Structure):
    _fields_ = [
        ("size", U16), ("field_type_flags", U16), ("version", U32),
        ("thread_id", U32), ("process_id", U32), ("timestamp", I64),
        ("guid", Guid), ("processor_time", U64),
    ]


class LegacyTrace(c.Structure):
    _fields_ = [
        ("header", LegacyTraceHeader), ("instance_id", U32), ("parent_instance_id", U32),
        ("parent_guid", Guid), ("mof_data", Ptr), ("mof_length", U32), ("buffer_context", U32),
    ]


class TraceLogHeader(c.Structure):
    _fields_ = [
        ("buffer_size", U32), ("version", U32), ("provider_version", U32),
        ("processors", U32), ("end_time", I64), ("timer_resolution", U32),
        ("maximum_file_size", U32), ("mode", U32), ("buffers_written", U32),
        ("instance_guid", Guid), ("logger_name", Ptr), ("log_file_name", Ptr),
        ("time_zone", U32 * 43), ("boot_time", I64), ("perf_freq", I64),
        ("start_time", I64), ("reserved_flags", U32), ("buffers_lost", U32),
    ]


class TraceLog(c.Structure):
    _fields_ = [
        ("log_file_name", c.c_wchar_p), ("logger_name", c.c_wchar_p),
        ("current_time", I64), ("buffers_read", U32), ("mode", U32),
        ("current_event", LegacyTrace), ("header", TraceLogHeader),
        ("buffer_callback", Ptr), ("buffer_size", U32), ("filled", U32),
        ("events_lost", U32), ("event_callback", Ptr), ("is_kernel_trace", U32),
        ("context", Ptr),
    ]


class FilterDescriptor(c.Structure):
    _fields_ = [("ptr", U64), ("size", U32), ("type", U32)]


class EnableParameters(c.Structure):
    _fields_ = [
        ("version", U32), ("property", U32), ("control_flags", U32),
        ("source", Guid), ("filter", P(FilterDescriptor)), ("filter_count", U32),
    ]


# Подключает системные функции Windows для чтения событий ETW.
def _funktsii_windows():
    library = c.WinDLL("advapi32", use_last_error=True)
    signatures = {
        "StartTraceW": (U32, P(U64), c.c_wchar_p, P(TraceProperties)),
        "ControlTraceW": (U32, U64, c.c_wchar_p, P(TraceProperties), U32),
        "EnableTraceEx2": (U32, U64, P(Guid), U32, U8, U64, U64, U32, P(EnableParameters)),
        "OpenTraceW": (U64, P(TraceLog)),
        "ProcessTrace": (U32, P(U64), U32, Ptr, Ptr),
        "CloseTrace": (U32, U64),
    }
    for name, (rezultat, *args) in signatures.items():
        function = getattr(library, name)
        function.restype = rezultat
        function.argtypes = args
    return library


class SborKadrov:
    # Запоминает процесс игры и создаёт буфер кадров.
    def __init__(self, pid, *, live=False):
        self.pid = int(pid or 0)
        self.live = live
        self.status = WAITING_FOR_FRAMES if self.pid else "FPS: выберите процесс игры"
        self.lock = threading.Lock()
        self.nesohranennye = {}
        self.streams = {}
        self.controller = U64()
        self.consumer = U64(INVALID_TRACE_HANDLE)
        self.end = float("inf")
        self.thread = None
        self.loss = 0

    # Подписывается на события отрисовки кадров выбранного процесса.
    def start(self):
        if not self.pid:
            return
        if os.name != "nt" or c.sizeof(Ptr) != 8:
            self.status = "FPS недоступен"
            return
        try:
            self.api = _funktsii_windows()
            kernel = c.WinDLL("kernel32", use_last_error=True)
            frequency, counter = I64(), I64()
            kernel.QueryPerformanceFrequency(c.byref(frequency))
            kernel.QueryPerformanceCounter(c.byref(counter))
            self.origin = time.monotonic()
            self.qpc = counter.value
            self.frequency = frequency.value
            if not self.frequency:
                raise OSError("QPC unavailable")

            self.name = f"PCPulse-{os.getpid()}-{uuid.uuid4().hex}"
            self.buffer = c.create_string_buffer(c.sizeof(TraceProperties) + 1024)
            self.properties = c.cast(self.buffer, P(TraceProperties))
            properties = self.properties.contents
            properties.wnode.buffer_size = c.sizeof(self.buffer)
            properties.wnode.client_context = 1
            properties.wnode.flags = 0x00020000
            properties.wnode.guid = Guid.from_buffer_copy(uuid.uuid4().bytes_le)
            properties.mode = 0x00000100
            properties.buffer_size = 64
            properties.flush_timer = 1
            properties.logger_name_offset = c.sizeof(TraceProperties)
            oshibka = self.api.StartTraceW(c.byref(self.controller), self.name, self.properties)
            if oshibka:
                self.controller = U64()
                raise c.WinError(oshibka)

            self.callback = c.WINFUNCTYPE(None, P(EventRecord))(self._obrabotat_sobytie)
            self.log = TraceLog()
            self.log.logger_name = self.name
            self.log.mode = (
                PROCESS_TRACE_MODE_EVENT_RECORD
                | PROCESS_TRACE_MODE_REAL_TIME
                | PROCESS_TRACE_MODE_RAW_TIMESTAMP
            )
            self.log.event_callback = c.cast(self.callback, Ptr)
            self.consumer = U64(self.api.OpenTraceW(c.byref(self.log)))
            if self.consumer.value == INVALID_TRACE_HANDLE:
                raise c.WinError(c.get_last_error())

            pid = U32(self.pid)
            scope = FilterDescriptor(c.addressof(pid), c.sizeof(pid), 0x80000004)
            params = EnableParameters(version=2, filter=c.pointer(scope), filter_count=1)
            oshibka = self.api.EnableTraceEx2(
                self.controller, c.byref(DXGI), 1, 5, 0, 0, 2000, c.byref(params)
            )
            if oshibka:
                raise c.WinError(oshibka)
            self.thread = threading.Thread(target=self._chitat_sobytiya, name="PCPulse ETW", daemon=True)
            self.thread.start()
        except (OSError, AttributeError):
            self.status = "Не удалось запустить сбор FPS"
            self.stop()

    # Читает события Windows в отдельном потоке.
    def _chitat_sobytiya(self):
        oshibka = self.api.ProcessTrace(c.byref(self.consumer), 1, None, None)
        if oshibka not in (0, 1223) and self.end == float("inf"):
            self.status = "Не удалось считать FPS"

    # Получает событие выбранного процесса и передаёт его в обработчик.
    def _obrabotat_sobytie(self, pointer):
        event = pointer.contents
        header = event.header
        if header.process_id != self.pid or bytes(header.provider) != DXGI_PROVIDER:
            return
        event_id = header.descriptor.id
        if event_id not in (PRESENT_START, PRESENT_STOP) or not event.data:
            return
        stamp = self.origin + (header.timestamp - self.qpc) / self.frequency
        data = c.string_at(event.data, event.data_length)
        with self.lock:
            if stamp <= self.end:
                self._sohranit_interval_kadra(event_id, header.thread_id, header.flags, data, stamp)

    # Связывает события отрисовки и сохраняет интервал между кадрами.
    def _sohranit_interval_kadra(self, event_id, thread, event_flags, data, stamp):
        if event_id == PRESENT_START:
            self.nesohranennye.pop(thread, None)
            layout = "<II" if event_flags & 0x20 else "<QI"
            if len(data) >= struct.calcsize(layout):
                chain, flags = struct.unpack_from(layout, data)
                if chain and not flags & DXGI_PRESENT_TEST:
                    if len(self.nesohranennye) >= 256:
                        self.nesohranennye.pop(next(iter(self.nesohranennye)))
                    self.nesohranennye[thread] = (chain, stamp)
            return

        started = self.nesohranennye.pop(thread, None)
        if started is None or len(data) < 4 or stamp < started[1]:
            return
        if struct.unpack_from("<I", data)[0] != 0:
            return
        chain, stamp = started
        stream = self.streams.get(chain)
        if stream is None:
            if len(self.streams) == 16:
                if not self.live:
                    return
                oldest = min(self.streams, key=lambda key: self.streams[key][0])
                del self.streams[oldest]
            self.streams[chain] = (stamp, BuferKadrov())
            return

        predydushchee, bucket = stream
        if stamp <= predydushchee:
            return
        bucket.add((stamp - predydushchee) * 1000, stamp, retain_history=not self.live)
        self.streams[chain] = (stamp, bucket)

    # Возвращает текущий FPS и время кадра для графика.
    def snapshot(self):
        now = time.monotonic()
        with self.lock:
            active = (
                bucket for _, bucket in self.streams.values()
                if now - bucket.last_at <= 3
            )
            main = max(active, key=lambda bucket: bucket.chislo_poslednih_kadrov(now), default=None)
            if main and main.recent:
                return {**main.tekushchee(), "frame_source": FRAME_SOURCE}
        return {"fps": None, "frame_time_ms": None, "frame_source": self.status}

    # Закрывает подписку на события Windows.
    def stop(self):
        if not self.controller.value and self.consumer.value == INVALID_TRACE_HANDLE:
            return
        self.end = time.monotonic()
        if self.controller.value:
            status = self.api.ControlTraceW(self.controller, None, self.properties, 1)
            self.controller = U64()
            properties = self.properties.contents
            self.loss = properties.events_lost + properties.realtime_buffers_lost
            if status and self.consumer.value != INVALID_TRACE_HANDLE:
                self.api.CloseTrace(self.consumer)
                self.consumer = U64(INVALID_TRACE_HANDLE)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)
        if self.consumer.value != INVALID_TRACE_HANDLE:
            self.api.CloseTrace(self.consumer)
            self.consumer = U64(INVALID_TRACE_HANDLE)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)

    # Возвращает итоговый FPS и показатели времени кадра.
    def summary(self):
        with self.lock:
            buckets = (bucket for _, bucket in self.streams.values() if bucket.times)
            main = max(buckets, key=lambda bucket: bucket.count, default=None)
            summary = main.summary() if main else None
        if not summary:
            reason = self.status
            if reason == WAITING_FOR_FRAMES:
                reason = "Windows не зарегистрировала кадры DXGI для выбранного процесса."
            return {"available": False, "reason": reason, "source": FRAME_SOURCE}
        return {
            **summary,
            "available": True,
            "source": FRAME_SOURCE,
            "sampling_mode": "per_frame_buffer",
            "events_or_buffers_lost": self.loss,
        }
