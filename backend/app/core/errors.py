from enum import Enum


class ErrorCode(str, Enum):
    UNSUPPORTED_FILE = "UNSUPPORTED_FILE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    ROW_LIMIT_EXCEEDED = "ROW_LIMIT_EXCEEDED"
    SHEET_LIMIT_EXCEEDED = "SHEET_LIMIT_EXCEEDED"
    PASSWORD_PROTECTED = "PASSWORD_PROTECTED"
    MACRO_FILE_UNSUPPORTED = "MACRO_FILE_UNSUPPORTED"
    CSV_PARSE_ERROR = "CSV_PARSE_ERROR"
    ENCODING_ERROR = "ENCODING_ERROR"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    PII_DETECTION_UNCERTAIN = "PII_DETECTION_UNCERTAIN"
    TOOL_VALIDATION_ERROR = "TOOL_VALIDATION_ERROR"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    SANDBOX_RESOURCE_LIMIT = "SANDBOX_RESOURCE_LIMIT"
    WORKFLOW_TIMEOUT = "WORKFLOW_TIMEOUT"
    USER_CANCELLED = "USER_CANCELLED"


class TruvenError(Exception):
    def __init__(self, code: ErrorCode, message: str, status_code: int = 400):
        self.code, self.message, self.status_code = code, message, status_code
        super().__init__(message)


RECOVERY_ACTIONS = {
    ErrorCode.UNSUPPORTED_FILE: "CSV veya XLSX biçiminde bir dosya yükleyin.",
    ErrorCode.MACRO_FILE_UNSUPPORTED: "Makrosuz .xlsx veya UTF-8 CSV dosyası yükleyin.",
    ErrorCode.FILE_TOO_LARGE: "Dosyayı küçültün veya daha küçük parçalara bölüp yeniden yükleyin.",
    ErrorCode.ROW_LIMIT_EXCEEDED: "Dosyayı daha küçük parçalara bölüp yeniden yükleyin.",
    ErrorCode.SHEET_LIMIT_EXCEEDED: "Çalışma kitabındaki sayfa sayısını azaltıp yeniden yükleyin.",
    ErrorCode.PASSWORD_PROTECTED: "Parola korumasını kaldırıp dosyayı yeniden yükleyin.",
    ErrorCode.CSV_PARSE_ERROR: "Başlık içeren, UTF-8 kodlu CSV dosyasını yeniden yükleyin.",
    ErrorCode.ENCODING_ERROR: "Dosyayı UTF-8 olarak kaydedin veya encoding seçimi için yeniden yükleyin.",
    ErrorCode.PII_DETECTION_UNCERTAIN: "Hassas alanları inceleyip güvenli bir karar verin.",
    ErrorCode.INSUFFICIENT_DATA: "Daha fazla kayıt ekleyin veya temizleme kararlarını gözden geçirin.",
    ErrorCode.TOOL_VALIDATION_ERROR: "Kaynak veya proje değişikliklerini gözden geçirip işlemi yeniden başlatın.",
    ErrorCode.TOOL_TIMEOUT: "Korunan girdilerle adımı yeniden deneyin.",
    ErrorCode.SANDBOX_RESOURCE_LIMIT: "Veri kapsamını küçültüp işlemi yeniden deneyin.",
    ErrorCode.WORKFLOW_TIMEOUT: "Korunan girdilerle adımı yeniden deneyin.",
    ErrorCode.USER_CANCELLED: "Gerekirse işlemi yeniden başlatın.",
}


def recovery_action(code: ErrorCode) -> str:
    return RECOVERY_ACTIONS.get(code, "İşlemi gözden geçirip yeniden deneyin.")
