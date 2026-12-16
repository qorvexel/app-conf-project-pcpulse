from threading import Lock

from .svyaz_s_serverom import OshibkaAPI, Server


class Hranilishche:
    # Подготавливает подключение и очередь отчётов, которые ещё не принял сервер.
    def __init__(self, nastroiki):
        self.backend = Server(nastroiki)
        self._blokirovka = Lock()
        self._ochered = {}

    # Возвращает число отчётов, ожидающих подтверждения сервера.
    @property
    def nesohranennye(self):
        with self._blokirovka:
            return len(self._ochered)

    # Ставит отчёт в очередь и пытается отправить его на сервер.
    def sohranit_otchet(self, sid, started, otchet, zamery):
        payload = {"started": started, "report": otchet, "samples": zamery}
        with self._blokirovka:
            self._ochered[sid] = payload
        self._otpravit_otchet(sid, payload)

    # Отправляет отчёт и убирает его из очереди после подтверждения.
    def _otpravit_otchet(self, sid, payload):
        otvet = self.backend.zapros(f"/api/v1/reports/{sid}", payload=payload, method="PUT")
        if not isinstance(otvet, dict) or otvet.get("saved") is not True:
            raise OshibkaAPI("Сервер не подтвердил сохранение отчёта. Проверьте версию PCPulse Server.")
        with self._blokirovka:
            self._ochered.pop(sid, None)

    # Повторяет отправку всех отчётов из очереди и сообщает о сбое.
    def povtorit_otpravku(self):
        with self._blokirovka:
            nesohranennye = list(self._ochered.items())
        poslednyaya_oshibka = None
        for sid, payload in nesohranennye:
            try:
                self._otpravit_otchet(sid, payload)
            except OshibkaAPI as oshibka:
                poslednyaya_oshibka = oshibka
        if poslednyaya_oshibka:
            raise poslednyaya_oshibka

    # Загружает все страницы истории и убирает повторы по идентификатору.
    def history(self):
        preduprezhdenie = ""
        try:
            self.povtorit_otpravku()
        except OshibkaAPI as oshibka:
            preduprezhdenie = str(oshibka)

        razmer_stranitsy = 100
        smeshchenie = 0
        otchety = {}
        while True:
            stranitsa = self.backend.zapros(
                "/api/v1/reports", params={"offset": smeshchenie, "limit": razmer_stranitsy}
            )
            if not isinstance(stranitsa, list) or any(
                not isinstance(otchet, dict) or not isinstance(otchet.get("id"), str)
                for otchet in stranitsa
            ):
                raise OshibkaAPI("Сервер вернул неверную историю сеансов.")
            # Если отчёт встретился на двух страницах, в истории он будет один раз.
            for otchet in stranitsa:
                otchety[otchet["id"]] = otchet
            if len(stranitsa) < razmer_stranitsy:
                return list(otchety.values()), preduprezhdenie
            smeshchenie += len(stranitsa)

    # Получает полный отчёт выбранного сеанса.
    def otchet(self, sid):
        return self.backend.zapros(f"/api/v1/reports/{sid}", max_response=8 * 1024 * 1024)

    # Загружает сохранённые настройки установки.
    def profile(self):
        data = self.backend.zapros("/api/v1/profile")
        if not isinstance(data, dict):
            raise OshibkaAPI("Сервер вернул неверную конфигурацию.")
        return data

    # Передаёт изменения настроек и сведения о компьютере.
    def sohranit_profil(self, changes, hardware=None):
        self.backend.zapros("/api/v1/profile", payload={"changes": changes, "hardware": hardware}, method="PATCH")
