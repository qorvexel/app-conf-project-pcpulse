import threading

from .datchiki import Sborshchik


class Monitoring:
    # Подготавливает фоновый поток текущих показаний.
    def __init__(self, nastroiki, events):
        self.config, self.events = nastroiki, events
        self.pid = None
        self.paused = False
        self.capture_frames = False
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self._sobirat_pokazaniya, daemon=True)

    # Запускает фоновый мониторинг.
    def start(self):
        self.thread.start()

    # Запрашивает остановку потока и ждёт его завершения до пяти секунд.
    def close(self):
        self.stopping.set()
        self.thread.join(timeout=5)

    # Читает датчики и передаёт интерфейсу показания для текущих настроек.
    def _sobirat_pokazaniya(self):
        sborshchik = None
        tekushchie_nastroiki = None
        try:
            while not self.stopping.is_set():
                if self.paused:
                    if sborshchik:
                        sborshchik.ostanovit_sbor_kadrov()
                else:
                    nastroiki, pid, capture_frames = self.config, self.pid, self.capture_frames
                    try:
                        if nastroiki is not tekushchie_nastroiki:
                            if sborshchik:
                                sborshchik.close()
                                sborshchik = None
                            sborshchik = Sborshchik(nastroiki, live=True)
                            tekushchie_nastroiki = nastroiki
                        zamer = sborshchik.zamer(pid, capture_frames=capture_frames)
                        if (
                            not self.paused
                            and not self.stopping.is_set()
                            and capture_frames == self.capture_frames
                            and pid == self.pid
                            and nastroiki is self.config
                        ):
                            self.events.put(("live_sample", zamer))
                    except Exception:
                        # Сбой чтения датчика пропускает один опрос. Следующий опрос повторит чтение.
                        pass
                self.stopping.wait(max(0.1, self.config.interval))
        finally:
            if sborshchik:
                sborshchik.close()
