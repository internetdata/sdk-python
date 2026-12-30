from enum import StrEnum


class UsageSeriesBy(StrEnum):
    KEY = "key"
    STATUS = "status"

    def __str__(self) -> str:
        return str(self.value)
