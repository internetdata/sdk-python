from enum import StrEnum


class UsageTopBy(StrEnum):
    ASN = "asn"
    CLIENT_IP = "client_ip"
    COMPANY_TYPE = "company_type"
    COUNTRY = "country"
    DATASET = "dataset"
    KEY = "key"
    KIND = "kind"
    STATUS = "status"
    USER_AGENT = "user_agent"

    def __str__(self) -> str:
        return str(self.value)
