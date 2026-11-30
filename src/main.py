from client_factory import create_s3_client
from config import settings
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


def main():
    minio_client = create_s3_client(
        s3_connection=settings.minio, s3_client_config=settings.minio_client
    )

    minio_service = StorageService(
        s3_client=minio_client, bucket_name=settings.minio.bucket_name
    )

    minio_service.ensure_bucket_exists()


if __name__ == "__main__":
    main()
