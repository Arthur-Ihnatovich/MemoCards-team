"""Схема OpenAPI (Swagger и api/openapi.yaml) в едином формате ошибок.

FastAPI сам добавляет к каждому маршруту с параметрами ответ 422 в своём формате
(HTTPValidationError: {"detail": [...]}). Но наш сервер отвечает на ошибки проверки данных
в общем формате {"error": {"code", "message", "fields"}} — см. app/api/error_handlers.py.
Здесь описание этих ответов заменяется, чтобы документация совпадала с тем, что сервер
действительно присылает.
"""
from fastapi import FastAPI

from app.schemas.client_log import ClientLogBatch

ERROR_SCHEMA = {"$ref": "#/components/schemas/ErrorResponse"}
# Тела запросов, которые маршрут разбирает сам (см. app/api/routes/client_logs.py):
# FastAPI не знает о них, поэтому схемы добавляются в документацию вручную
EXTRA_MODELS = [ClientLogBatch]
VALIDATION_DESCRIPTION = "Ошибка в данных; в fields — сообщения по полям"
FASTAPI_ERROR_SCHEMAS = ("HTTPValidationError", "ValidationError")


def unify_validation_errors(schema: dict) -> dict:
    for path in schema.get("paths", {}).values():
        for operation in path.values():
            response = operation.get("responses", {}).get("422")
            if response is None:
                continue
            response["description"] = VALIDATION_DESCRIPTION
            response["content"] = {"application/json": {"schema": ERROR_SCHEMA}}
    components = schema.get("components", {}).get("schemas", {})
    for name in FASTAPI_ERROR_SCHEMAS:
        components.pop(name, None)
    return schema


def add_extra_models(schema: dict) -> dict:
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    for model in EXTRA_MODELS:
        model_schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        for name, definition in model_schema.pop("$defs", {}).items():
            components.setdefault(name, definition)
        components.setdefault(model.__name__, model_schema)
    return schema


def install(app: FastAPI) -> None:
    """Подменяет app.openapi: схема строится как обычно, затем исправляются ответы 422."""
    build_default = app.openapi

    def openapi() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = add_extra_models(unify_validation_errors(build_default()))
        return app.openapi_schema

    app.openapi = openapi
