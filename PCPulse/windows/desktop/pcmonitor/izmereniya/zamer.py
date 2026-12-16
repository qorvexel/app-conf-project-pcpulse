import threading
import time
from uuid import uuid4

from ..server.svyaz_s_serverom import OshibkaAPI
from ..otchety.sborka_otcheta import sobrat_otchet
from .datchiki import Sborshchik


class Zamer:
    # Подготавливает состояние рабочего потока и сигнал остановки.
    def __init__(self, nastroiki, hranilishche, events):
        self.nastroiki = nastroiki
        self.hranilishche = hranilishche
        self.sobytiya = events
        self.stop_event = threading.Event()
        self.thread = None

    # Проверяет, работает ли поток замера и подготовки отчёта.
    @property
    def zamer_idet(self):
        return self.thread is not None and self.thread.is_alive()

    # Проверяет длительность и запускает замер в отдельном потоке.
    def start(self, context, sekundy):
        if self.zamer_idet:
            raise RuntimeError("Сеанс уже идёт.")
        if sekundy <= 0:
            raise ValueError("Некорректная длительность.")
        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._provesti_zamer, args=(context, sekundy), daemon=True
        )
        self.thread.start()

    # Запрашивает досрочное завершение сбора с сохранением результата.
    def stop(self):
        self.stop_event.set()

    # Периодически собирает показания, затем формирует и сохраняет отчёт.
    def _provesti_zamer(self, context, sekundy):
        sborshchik = None
        zamery = []
        sid, started = uuid4().hex, time.time()
        try:
            sborshchik = Sborshchik(self.nastroiki)
            pid = context.get("pid")
            sborshchik.nachat_sbor_kadrov(pid)
            nachalo = time.monotonic()
            self.sobytiya.put(("collection_started", (nachalo, sekundy)))
            konets = nachalo + sekundy
            # Опрос прекращается по кнопке «Стоп» или по истечении времени.
            while not self.stop_event.is_set():
                if time.monotonic() >= konets:
                    break
                zamer = sborshchik.zamer(pid)
                zamer["elapsed_seconds"] = round(time.monotonic() - nachalo, 2)
                zamery.append(zamer)
                self.sobytiya.put(("sample", zamer))
                ostalos = max(0, konets - time.monotonic())
                self.stop_event.wait(min(self.nastroiki.interval, ostalos))
            dlitelnost = time.monotonic() - nachalo
            self.sobytiya.put(("collection_complete", self.stop_event.is_set()))
            self.sobytiya.put(
                ("status", "Сбор завершён. Получение требований и подготовка отчёта…")
            )
            statistika_kadrov = sborshchik.ostanovit_sbor_kadrov().summary()
            otchet = sobrat_otchet(
                self.nastroiki,
                context,
                zamery,
                dlitelnost,
                frame_stats=statistika_kadrov,
            )
            otchet["stopped_early"] = self.stop_event.is_set()
            try:
                self.hranilishche.sohranit_otchet(sid, started, otchet, zamery)
            except OshibkaAPI as oshibka:
                self.sobytiya.put(("unsaved_report", (otchet, str(oshibka))))
            else:
                self.sobytiya.put(("report", otchet))
        except Exception:
            self.sobytiya.put(("error", "Не удалось завершить замер."))
        finally:
            if sborshchik:
                sborshchik.close()
            self.sobytiya.put(("finished", None))
