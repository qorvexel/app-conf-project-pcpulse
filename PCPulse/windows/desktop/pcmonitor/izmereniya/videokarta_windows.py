from collections import defaultdict
import ctypes as c
import math
import re
import uuid

U32, I32, U64 = c.c_uint32, c.c_int32, c.c_uint64
Ptr = c.c_void_p
P = c.POINTER


class Luid(c.Structure):
    _fields_ = [("low", U32), ("high", I32)]

    # Возвращает идентификатор видеокарты для сопоставления со счётчиками.
    @property
    def key(self):
        return self.high & 0xFFFFFFFF, self.low


class AdapterDesc(c.Structure):
    _fields_ = [
        ("name", c.c_wchar * 128), ("vendor", U32), ("device", U32),
        ("subsystem", U32), ("revision", U32), ("dedicated_video", c.c_size_t),
        ("dedicated_system", c.c_size_t), ("shared_system", c.c_size_t),
        ("luid", Luid), ("flags", U32),
    ]


# Вызывает метод системного интерфейса DXGI.
def _com(instance, slot, rezultat, *arguments):
    vtable = c.cast(instance, P(P(Ptr))).contents
    return c.WINFUNCTYPE(rezultat, Ptr, *arguments)(vtable[slot])


# Получает список видеокарт из Windows.
def adapters():
    factory_id = (c.c_ubyte * 16).from_buffer_copy(
        uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le
    )
    dxgi = c.WinDLL("dxgi")
    create = dxgi.CreateDXGIFactory1
    create.argtypes = [Ptr, P(Ptr)]
    create.restype = I32
    factory = Ptr()
    if create(c.byref(factory_id), c.byref(factory)) < 0:
        return []
    rezultat = []
    try:

        enumerate_adapter = _com(factory, 12, I32, U32, P(Ptr))
        for index in range(64):
            adapter = Ptr()
            if enumerate_adapter(factory, index, c.byref(adapter)) < 0:
                break
            try:
                desc = AdapterDesc()
                if _com(adapter, 10, I32, P(AdapterDesc))(adapter, c.byref(desc)) >= 0:
                    if not desc.flags & 2:
                        rezultat.append(desc)
            finally:
                _com(adapter, 2, U32)(adapter)
    finally:
        _com(factory, 2, U32)(factory)
    return sorted(rezultat, key=lambda entry: entry.dedicated_video, reverse=True)


class CounterValue(c.Union):
    _fields_ = [("number", c.c_double), ("integer", c.c_int64)]


class CounterItem(c.Structure):
    _fields_ = [("name", c.c_wchar_p), ("status", U32), ("value", CounterValue)]


class PerformanceCounters:
    # Подготавливает системный источник показаний GPU.
    def __init__(self):
        self.pdh = c.WinDLL("pdh")
        self.query = Ptr()
        self.counters = {}
        signatures = {
            "PdhOpenQueryW": [c.c_wchar_p, c.c_size_t, P(Ptr)],
            "PdhAddEnglishCounterW": [Ptr, c.c_wchar_p, c.c_size_t, P(Ptr)],
            "PdhCollectQueryData": [Ptr],
            "PdhGetFormattedCounterArrayW": [Ptr, U32, P(U32), P(U32), Ptr],
            "PdhCloseQuery": [Ptr],
        }
        for name, signature in signatures.items():
            function = getattr(self.pdh, name)
            function.argtypes = signature
            function.restype = U32
        if self.pdh.PdhOpenQueryW(None, 0, c.byref(self.query)):
            return
        for key, path in {
            "usage": r"\GPU Engine(*)\Utilization Percentage",
            "memory": r"\GPU Adapter Memory(*)\Dedicated Usage",
        }.items():
            handle = Ptr()
            if not self.pdh.PdhAddEnglishCounterW(self.query, path, 0, c.byref(handle)):
                self.counters[key] = handle
        self.collect()

    # Просит Windows обновить показания счётчиков.
    def collect(self):
        return bool(self.query) and self.pdh.PdhCollectQueryData(self.query) == 0

    # Читает значения выбранного счётчика Windows.
    def values(self, key):
        handle = self.counters.get(key)
        if not handle:
            return []
        size, count = U32(), U32()
        get_values = self.pdh.PdhGetFormattedCounterArrayW
        flags = 0x00000200 | 0x00001000
        rezultat = get_values(handle, flags, c.byref(size), c.byref(count), None)
        for _ in range(3):
            if rezultat != 0x800007D2 or not 0 < size.value <= 16 * 1024 * 1024:
                break
            buffer = c.create_string_buffer(size.value)
            rezultat = get_values(handle, flags, c.byref(size), c.byref(count), buffer)
            if rezultat == 0:
                items = c.cast(buffer, P(CounterItem))
                return [
                    (items[i].name, items[i].value.number)
                    for i in range(count.value)
                    if items[i].name and items[i].status in (0, 1)
                ]
        return []

    # Освобождает системный ресурс сборщика.
    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query = Ptr()


INSTANCE = re.compile(
    r"(?:^|_)luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)"
    r"(?:_eng_(\d+)(?:_engtype_([^#]+))?)?(?:#\d+)?$", re.I
)


# Оставляет счётчики только для выбранной видеокарты.
def pokazaniya_adaptera(stroki, adapter):
    for instance, value in stroki:
        match = INSTANCE.search(instance)
        if not match or not math.isfinite(value) or value < 0:
            continue
        if (int(match[1], 16), int(match[2], 16)) == adapter:
            yield int(match[3]), match[4], match[5], value


# Собирает загрузку и память из счётчиков видеокарты.
def sobrat_schetchiki(usage, memory, adapter):
    engines = defaultdict(float)
    graphics_engines = set()
    for physical, engine, engine_type, value in pokazaniya_adaptera(usage, adapter):
        if engine is not None:
            key = (physical, int(engine))
            engines[key] += value
            if engine_type and engine_type.casefold() == "3d":
                graphics_engines.add(key)
    physical_memory = {}
    for physical, engine, _, value in pokazaniya_adaptera(memory, adapter):
        if engine is None:
            physical_memory[physical] = max(value, physical_memory.get(physical, 0))
    rezultat = {}
    if engines:

        rezultat["gpu_percent"] = round(min(100, max(engines.values())), 1)
    if physical_memory:
        rezultat["vram_used_mb"] = round(sum(physical_memory.values()) / 1024**2, 1)
    graphics_engine = max(sorted(graphics_engines), key=engines.get, default=None)
    return rezultat, graphics_engine


class OpenAdapter(c.Structure):
    _fields_ = [("luid", Luid), ("handle", U32)]


class AdapterQuery(c.Structure):
    _fields_ = [("handle", U32), ("kind", U32), ("data", Ptr), ("size", U32)]


class AdapterPerformance(c.Structure):
    _fields_ = [
        ("physical_index", U32), ("memory_hz", U64), ("max_memory_hz", U64),
        ("overclocked_memory_hz", U64), ("memory_bandwidth", U64),
        ("pcie_bandwidth", U64), ("fan_rpm", U32), ("power_percent_tenths", U32),
        ("temperature_tenths", U32), ("power_state_override", c.c_uint8),
    ]


class EnginePerformance(c.Structure):
    _fields_ = [
        ("ordinal", U32), ("physical_index", U32), ("frequency", U64),
        ("max_frequency", U64), ("overclocked_frequency", U64), ("voltage", U32),
        ("max_voltage", U32), ("overclocked_voltage", U32), ("max_latency", U64),
        ("reserved", U64),
    ]


class PokazateliGPU:
    # Подготавливает системный источник показаний GPU.
    def __init__(self, index):
        available = adapters()
        self.adapter = available[min(index, len(available) - 1)] if available else None
        self.counters = PerformanceCounters() if self.adapter is not None else None
        self.handle = U32()
        if self.adapter is None:
            return
        try:
            gdi = c.WinDLL("gdi32")
            open_adapter = gdi.D3DKMTOpenAdapterFromLuid
            self.query = gdi.D3DKMTQueryAdapterInfo
            self.close_adapter = gdi.D3DKMTCloseAdapter
        except (OSError, AttributeError):
            return
        for func, data_type in (
            (open_adapter, OpenAdapter), (self.query, AdapterQuery), (self.close_adapter, U32),
        ):
            func.argtypes = [P(data_type)]
            func.restype = I32
        data = OpenAdapter(self.adapter.luid)
        if open_adapter(c.byref(data)) == 0:
            self.handle = U32(data.handle)

    # Запрашивает показания драйвера через Windows.
    def _chitat_pokazaniya_draivera(self, kind, output):
        zapros = AdapterQuery(self.handle.value, kind, c.addressof(output), c.sizeof(output))
        return self.query(c.byref(zapros)) == 0

    # Читает загрузку, память и температуру видеокарты.
    def zamer(self):
        if self.adapter is None:
            return {"gpu_source": "Windows: адаптер GPU недоступен"}

        rezultat = {"gpu_source": "Windows WDDM · " + self.adapter.name}
        graphics_engine = None
        if self.counters.collect():
            counters, graphics_engine = sobrat_schetchiki(
                self.counters.values("usage"), self.counters.values("memory"), self.adapter.luid.key
            )
            rezultat.update(counters)
        if self.handle.value:
            physical, ordinal = graphics_engine or (0, None)
            perf = AdapterPerformance(physical_index=physical)
            if self._chitat_pokazaniya_draivera(62, perf) and 0 < perf.temperature_tenths <= 1500:
                rezultat["gpu_temp"] = perf.temperature_tenths / 10
            if ordinal is not None:
                engine = EnginePerformance(ordinal=ordinal, physical_index=physical)
                if self._chitat_pokazaniya_draivera(61, engine) and 0 < engine.frequency <= 10_000_000_000:
                    rezultat["gpu_clock_mhz"] = round(engine.frequency / 1_000_000, 1)
        return rezultat

    # Освобождает системный ресурс сборщика.
    def close(self):
        if self.counters:
            self.counters.close()
        if self.handle.value:
            self.close_adapter(c.byref(self.handle))
            self.handle = U32()
