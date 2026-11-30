from datetime import UTC, datetime

import pyarrow

from client_factory import create_s3_client
from config import settings
from iceberg_service import IcebergService
from logger import get_logger, setup_logger
from storage_service import StorageService

setup_logger()
logger = get_logger("main")


def test_work_s3(minio_service: StorageService) -> None:
    minio_service.upload_file(b"Hello, World!", "greetings/hello.txt")
    logger.info("Файл загружен")

    files = minio_service.list_files()
    logger.info(f"Файлы в бакете: {files}")

    content = minio_service.download_file("greetings/hello.txt")
    logger.info(f"Скачанный контент: {content}")

    missing = minio_service.download_file("no-such-file.txt")
    logger.info(f"Несуществующий файл вернул: {missing}")

    url = minio_service.generate_download_url("greetings/hello.txt")
    logger.info(f"Presigned URL: {url}")

    minio_service.delete_file("greetings/hello.txt")

    files = minio_service.list_files()
    logger.info(f"Файлы в бакете: {files}")


def test_work_iceberg(iceberg_service: IcebergService) -> None:
    namespace = "analytics"
    iceberg_service.create_namespace(namespace)
    table_identifier = f"{namespace}.users"

    # Создание таблицы
    schema = pyarrow.schema(
        [
            ("user_id", pyarrow.int64()),
            ("username", pyarrow.string()),
            ("balance", pyarrow.float64()),
            ("updated_at", pyarrow.timestamp("ms")),
        ]
    )
    table = iceberg_service.create_table(table_identifier, schema)
    logger.info(f"Таблица {table_identifier} создана")

    # Первый коммит (Снапшот 1) — overwrite, чтобы повторные запуски не накапливали строки
    data_v1 = pyarrow.table(
        {
            "user_id": [1, 2],
            "username": ["alice", "bob"],
            "balance": [100.0, 250.0],
            "updated_at": [datetime.now(), datetime.now()],
        }
    )
    iceberg_service.overwrite_data(table, data_v1)
    snapshot_id_1 = next(iter(table.snapshots())).snapshot_id
    logger.info(f"Добавлены alice и bob. ID снапшота: {snapshot_id_1}")

    # Метка времени сразу после первого коммита — по ней Nessie отдаст прошлое состояние
    ts_after_v1 = (
        datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )
    logger.info(f"Метка времени после первого коммита: {ts_after_v1}")

    # Второй коммит (Снапшот 2)
    data_v2 = pyarrow.table(
        {
            "user_id": [3],
            "username": ["charlie"],
            "balance": [500.0],
            "updated_at": [datetime.now()],
        }
    )
    iceberg_service.append_data(table, data_v2)
    logger.info("Добавлен charlie")

    # Чтение текущего состояния (3 записи)
    current_data = iceberg_service.read_data(table)
    logger.info(
        f"Текущие данные (всего строк: {current_data.num_rows}):\n{current_data}"
    )

    # Time Travel: Чтение прошлого состояния (2 записи) через метку времени Nessie
    # Кортеж, а не строка: иначе PyIceberg разрежет имя по точке в миллисекундах
    old_table = iceberg_service.load_table((namespace, f"users#{ts_after_v1}"))
    old_data = iceberg_service.read_data(old_table)
    logger.info(
        f"Данные на момент снапшота {snapshot_id_1} (всего строк: {old_data.num_rows}):\n{old_data}"
    )


def main():
    minio_client = create_s3_client(
        s3_connection=settings.minio, s3_client_config=settings.minio_client
    )
    minio_service = StorageService(
        s3_client=minio_client, bucket_name=settings.minio.bucket_name
    )
    minio_service.ensure_bucket_exists()

    warehouse_service = StorageService(
        s3_client=minio_client, bucket_name=settings.iceberg.warehouse_bucket
    )
    warehouse_service.ensure_bucket_exists()


if __name__ == "__main__":
    main()
