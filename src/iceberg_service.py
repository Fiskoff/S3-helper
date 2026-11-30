import pyarrow
from pyiceberg.catalog import Catalog
from pyiceberg.catalog.rest import RestCatalog
from pyiceberg.exceptions import NamespaceAlreadyExistsError, TableAlreadyExistsError
from pyiceberg.table import Table

from config import S3ConnectionSettings, settings


class IcebergService:
    def __init__(self, s3_connection: S3ConnectionSettings) -> None:
        self._catalog: Catalog = RestCatalog(
            "nessie",
            **{
                "uri": settings.iceberg.nessie_uri,
                "s3.endpoint": s3_connection.endpoint_url,
                "s3.access-key-id": s3_connection.access_key,
                "s3.secret-access-key": s3_connection.secret_key,
                "s3.region": s3_connection.region_name,
                "s3.path-style-access": "true",
            },
        )

    def create_namespace(self, namespace: str) -> None:
        try:
            self._catalog.create_namespace(namespace)
        except NamespaceAlreadyExistsError:
            pass

    def create_table(self, table_identifier: str, schema: pyarrow.Schema) -> Table:
        try:
            return self._catalog.create_table(table_identifier, schema)
        except TableAlreadyExistsError:
            return self._catalog.load_table(table_identifier)

    def load_table(self, table_identifier: str | tuple[str, ...]) -> Table:
        """Загружает таблицу. Кортеж обязателен, если в имени есть точки: ("analytics", "users#<ts>")"""
        return self._catalog.load_table(table_identifier)

    @staticmethod
    def append_data(table: Table, data: pyarrow.Table) -> None:
        """Добавляет данные (создаёт новый снапшот в текущей ветке)"""
        table.append(data)

    @staticmethod
    def overwrite_data(table: Table, data: pyarrow.Table) -> None:
        """Заменяет содержимое таблицы целиком (тоже новый снапшот)"""
        table.overwrite(data)

    @staticmethod
    def read_data(table: Table) -> pyarrow.Table:
        """Читает текущее состояние переданной таблицы"""
        return table.scan().to_arrow()
