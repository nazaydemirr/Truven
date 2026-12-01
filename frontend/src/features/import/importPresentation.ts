export type ImportFile = {
  queueId?: string;
  name: string;
  size: string;
  state: "accepted" | "uploading" | "rejected" | "duplicate" | "limit_exceeded" | "password_protected" | "encoding_ambiguous" | "partial_choice";
  reason?: string;
};

const supportedExtensions = ["csv", "xlsx", "json", "pdf", "png", "jpg", "jpeg"];

export function importStepCopy(step: string) {
  return ({
    "import-uploaded": "Dosya yüklendi; işleme sırasına alındı.",
    "import-validating": "Dosyanın biçimi ve güvenlik sınırları doğrulanıyor.",
    "import-processing": "Kaynak yapısı okunuyor ve proje verisine hazırlanıyor.",
    "import-complete": "Kaynak projede kullanıma hazır.",
  } as Record<string, string>)[step] ?? "İçe aktarma işi arka planda ilerliyor.";
}

export function sourceTypeLabel(filename: string) {
  const extension = filename.split(".").pop()?.toLowerCase();
  if (extension === "pdf") return "Belge kaynağı";
  if (["png", "jpg", "jpeg"].includes(extension ?? "")) return "Görsel kaynak";
  if (extension === "json") return "JSON kaynağı";
  if (extension === "xlsx") return "Excel kaynağı";
  return "Tablo kaynağı";
}

export function toImportFile(file: File): ImportFile {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  const tooLarge = file.size > 50 * 1024 * 1024;
  if (extension === "xlsm") return { name: file.name, size: formatSize(file.size), state: "rejected", reason: "Makro içeren Excel dosyaları desteklenmez." };
  if (!supportedExtensions.includes(extension)) return { name: file.name, size: formatSize(file.size), state: "rejected", reason: "Bu dosya biçimi desteklenmiyor." };
  if (tooLarge) return { name: file.name, size: formatSize(file.size), state: "rejected", reason: "Dosya 50 MB varsayılan sınırını aşıyor." };
  return { name: file.name, size: formatSize(file.size), state: "accepted" };
}

function formatSize(bytes: number) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} MB`;
}
