from enum import StrEnum


class DeliveryMode(StrEnum):
    ARCHIVE = "archive"
    MIRROR = "mirror"

    def __str__(self) -> str:
        return str(self.value)
