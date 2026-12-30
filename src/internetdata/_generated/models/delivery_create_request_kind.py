from enum import StrEnum


class DeliveryCreateRequestKind(StrEnum):
    AZURE_BLOB = "azure_blob"
    FTPS = "ftps"
    GCS = "gcs"
    S3 = "s3"
    S3_COMPATIBLE = "s3_compatible"
    SFTP = "sftp"
    WEBHOOK = "webhook"

    def __str__(self) -> str:
        return str(self.value)
