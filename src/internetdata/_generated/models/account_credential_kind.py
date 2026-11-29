from enum import StrEnum


class AccountCredentialKind(StrEnum):
    APIKEY = "apikey"
    OAUTH = "oauth"

    def __str__(self) -> str:
        return str(self.value)
