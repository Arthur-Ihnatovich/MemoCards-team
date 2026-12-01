"""Выгрузка спецификации API в api/openapi.yaml.

    python -m scripts.export_openapi

Файл описывает все эндпоинты (то же, что показывает Swagger UI на /docs).
Изменение API = изменение этого файла в pull request.
"""
import os
from pathlib import Path

import yaml

os.environ.setdefault("LOG_TO_FILE", "false")

from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    target = ROOT / "api" / "openapi.yaml"
    target.parent.mkdir(exist_ok=True)
    spec = app.openapi()
    target.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"OpenAPI {spec['info']['version']}: {len(spec['paths'])} путей → {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
