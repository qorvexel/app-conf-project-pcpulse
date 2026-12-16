from typing import Any

from fastapi import FastAPI

CREDENTIALS = {"username": "demo_player", "password": "ExamplePass123"}
USER = {"id": 1, "username": "demo_player"}
REPORT = {
    "title": "Game session",
    "cpu_percent": 40,
    "gpu_percent": 80,
    "ram_percent": 50,
    "fps": 60,
    "duration_seconds": 120,
}
REPORT_VIEW = {**REPORT, "id": 7, "user_id": 1}
UPDATED_REPORT = {**REPORT, "title": "Updated session"}
UPDATED_VIEW = {**REPORT_VIEW, "title": "Updated session"}
UNAUTHORIZED = {"detail": "Authentication required"}
CONFLICT = {"detail": "Username or report title already exists"}
NOT_FOUND = {"detail": "Report not found"}


def validation_error(location: list[str], message: str, kind: str) -> dict[str, Any]:
    return {"detail": [{"loc": location, "msg": message, "type": kind}]}


AUTH_BODY_ERROR = validation_error(["body", "username"], "Field required", "missing")
REPORT_BODY_ERROR = validation_error(["body", "title"], "Field required", "missing")
REPORT_ID_ERROR = validation_error(
    ["path", "report_id"],
    "Input should be a valid integer, unable to parse string as an integer",
    "int_parsing",
)
LIMIT_ERROR = validation_error(
    ["query", "limit"],
    "Input should be greater than or equal to 1",
    "greater_than_equal",
)


class DocumentedFastAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        report_path = "/api/v1/reports/{report_id}"
        examples: list[
            tuple[str, str, dict[str, Any] | None, dict[str, dict[str, Any]]]
        ] = [
            (
                "/auth/register",
                "post",
                CREDENTIALS,
                {"201": USER, "409": CONFLICT, "422": AUTH_BODY_ERROR},
            ),
            (
                "/auth/login",
                "post",
                CREDENTIALS,
                {
                    "200": {
                        "access_token": "example-only",
                        "token_type": "bearer",
                        "expires_in": 86400,
                    },
                    "401": {"detail": "Invalid username or password"},
                    "422": AUTH_BODY_ERROR,
                },
            ),
            ("/auth/me", "get", None, {"200": USER, "401": UNAUTHORIZED}),
            ("/auth/logout", "post", None, {"401": UNAUTHORIZED}),
            (
                "/api/v1/reports",
                "post",
                REPORT,
                {
                    "201": REPORT_VIEW,
                    "401": UNAUTHORIZED,
                    "409": CONFLICT,
                    "422": REPORT_BODY_ERROR,
                },
            ),
            (
                "/api/v1/reports",
                "get",
                None,
                {
                    "200": {
                        "items": [REPORT_VIEW],
                        "total": 1,
                        "limit": 20,
                        "offset": 0,
                    },
                    "401": UNAUTHORIZED,
                    "422": LIMIT_ERROR,
                },
            ),
            (
                report_path,
                "get",
                None,
                {
                    "200": REPORT_VIEW,
                    "401": UNAUTHORIZED,
                    "404": NOT_FOUND,
                    "422": REPORT_ID_ERROR,
                },
            ),
            (
                report_path,
                "put",
                UPDATED_REPORT,
                {
                    "200": UPDATED_VIEW,
                    "401": UNAUTHORIZED,
                    "404": NOT_FOUND,
                    "409": CONFLICT,
                    "422": REPORT_BODY_ERROR,
                },
            ),
            (
                report_path,
                "delete",
                None,
                {"401": UNAUTHORIZED, "404": NOT_FOUND, "422": REPORT_ID_ERROR},
            ),
            ("/", "get", None, {"200": {"message": "Hello World"}}),
            (
                "/health",
                "get",
                None,
                {
                    "200": {"status": "healthy", "database": "ok"},
                    "503": {"status": "unhealthy", "database": "unavailable"},
                },
            ),
            (
                "/version",
                "get",
                None,
                {"200": {"version": self.version, "team": self.title}},
            ),
        ]
        parameter_examples = {"limit": 20, "offset": 0, "report_id": 7}
        for path, method, request, responses in examples:
            operation = schema["paths"][path][method]
            for parameter in operation.get("parameters", []):
                parameter["example"] = parameter_examples[parameter["name"]]
            if request is not None:
                content = operation["requestBody"]["content"]
                content["application/json"]["example"] = request
            for status, example in responses.items():
                response = operation["responses"][status]
                content = response.setdefault("content", {})
                content.setdefault("application/json", {})["example"] = example
        return schema
