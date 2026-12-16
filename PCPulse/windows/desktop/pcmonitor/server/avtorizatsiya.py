from dataclasses import replace

from .svyaz_s_serverom import OshibkaAPI, Server, adres_servera


class Avtorizatsiya(Server):
    # Подключается к существующим /auth/* корневого API репозитория.
    def __init__(self, nastroiki):
        super().__init__(nastroiki)
        self.nastroiki = replace(nastroiki, auth_token="")
        self.base = adres_servera(nastroiki.auth_url)

    # Регистрирует аккаунт при необходимости, затем получает личный токен входа.
    def voiti(self, login, parol, registratsiya=False):
        dannye = {"username": login, "password": parol}
        if registratsiya:
            self.zapros("/auth/register", payload=dannye, timeout=10)
        try:
            otvet = self.zapros("/auth/login", payload=dannye, timeout=10)
        except OshibkaAPI as oshibka:
            if registratsiya:
                raise OshibkaAPI("Аккаунт создан. Перейдите на вкладку «Вход» и войдите в него. " + str(oshibka)) from None
            raise
        if not isinstance(otvet, dict) or not isinstance(otvet.get("access_token"), str) or not otvet["access_token"]:
            raise OshibkaAPI("Сервер вернул неверный ответ при входе.")
        session = Avtorizatsiya(replace(self.nastroiki, auth_token=otvet["access_token"]))
        account = session.zapros("/auth/me", timeout=10)
        if not isinstance(account, dict) or not isinstance(account.get("username"), str):
            raise OshibkaAPI("Сервер не подтвердил аккаунт.")
        return {"access_token": otvet["access_token"], "login": account["username"]}

    # Отзывает сеанс в корневом API. HTTP 204 означает успешный выход.
    def vyiti(self):
        try:
            self.zapros("/auth/logout", payload={}, timeout=3)
        finally:
            self.auth_token = ""
