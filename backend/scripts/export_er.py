"""ER-диаграмма базы в формате PlantUML, построенная из моделей SQLAlchemy.

Запуск (из папки backend):  python -m scripts.export_er
Результат: docs/uml/er-diagram.puml. Картинку из него строит плагин PlantUML
(VS Code, PyCharm) или сайт plantuml.com. Диаграмма всегда совпадает с моделями,
потому что строится из них, а не рисуется вручную.
"""
from pathlib import Path

from sqlalchemy.dialects import postgresql

import app.models  # noqa: F401 — импорт регистрирует все таблицы в Base.metadata
from app.db.base import Base

OUT = Path(__file__).resolve().parents[1] / "docs" / "uml" / "er-diagram.puml"


def column_type(column) -> str:
    """Тип столбца так, как его видит PostgreSQL, коротко: varchar(255), uuid, timestamptz."""
    text = column.type.compile(dialect=postgresql.dialect()).lower()
    return text.replace("timestamp with time zone", "timestamptz").replace("timestamp without time zone", "timestamp")


def entity(table) -> list[str]:
    lines = [f'entity "{table.name}" as {table.name} {{']
    keys = [c for c in table.columns if c.primary_key]
    others = [c for c in table.columns if not c.primary_key]
    for column in keys:
        marker = "<<PK, FK>>" if column.foreign_keys else "<<PK>>"
        lines.append(f"  * {column.name} : {column_type(column)} {marker}")
    lines.append("  --")
    for column in others:
        required = "* " if not column.nullable else ""
        marker = " <<FK>>" if column.foreign_keys else ""
        lines.append(f"  {required}{column.name} : {column_type(column)}{marker}")
    lines.append("}")
    return lines


def relations(table) -> list[str]:
    """Связь «родитель — дети»: ||--o{ — обязательная, |o--o{ — необязательная (столбец может быть NULL)."""
    lines = []
    for column in table.columns:
        for fk in column.foreign_keys:
            parent = fk.column.table.name
            left = "|o" if column.nullable else "||"
            lines.append(f"{parent} {left}--o{{ {table.name} : {column.name}")
    return lines


def main() -> None:
    tables = sorted(Base.metadata.sorted_tables, key=lambda t: t.name)
    lines = [
        "@startuml er-diagram",
        "' Сгенерировано: python -m scripts.export_er (не редактируйте вручную)",
        "hide circle",
        "skinparam linetype ortho",
        "skinparam shadowing false",
        "",
    ]
    for table in tables:
        lines += entity(table) + [""]
    for table in tables:
        lines += relations(table)
    lines.append("@enduml")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"ER-диаграмма: {len(tables)} таблиц → {OUT.relative_to(OUT.parents[2])}")


if __name__ == "__main__":
    main()
