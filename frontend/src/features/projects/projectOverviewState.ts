export type ProjectOverviewStatusInput = {
  sourceCount: number;
  reviewSourceCount: number;
  structuredCount: number;
  eligibleSourceCount: number;
  reviewCount: number;
  insightCount: number;
};

export type ProjectOverviewStatus = {
  tone: "empty" | "review" | "preparing" | "ready" | "complete";
  label: string;
  description: string;
  actionTitle: string;
  actionDescription: string;
  actionLabel: string;
  actionTarget: "data" | "reviews" | "insights";
  flow: Array<{ label: string; value: string; state: "complete" | "active" | "pending" }>;
};

export function getProjectOverviewStatus(input: ProjectOverviewStatusInput): ProjectOverviewStatus {
  const hasStructuredOutput = input.structuredCount > 0 || input.eligibleSourceCount > 0 || input.insightCount > 0;
  const flow: ProjectOverviewStatus["flow"] = [
    {
      label: "Kaynaklar",
      value: input.sourceCount ? `${input.sourceCount} kaynak` : "Bekliyor",
      state: input.sourceCount ? "complete" : "active",
    },
    {
      label: "Veri hazırlığı",
      value: input.reviewSourceCount ? `${input.reviewSourceCount} doğrulama` : hasStructuredOutput ? "Hazır" : "Bekliyor",
      state: hasStructuredOutput && !input.reviewSourceCount ? "complete" : input.sourceCount ? "active" : "pending",
    },
    {
      label: "Analiz",
      value: input.insightCount ? "Tamamlandı" : hasStructuredOutput ? "Hazır" : "Bekliyor",
      state: input.insightCount ? "complete" : hasStructuredOutput ? "active" : "pending",
    },
    {
      label: "İçgörü",
      value: input.insightCount ? `${input.insightCount} hazır` : "Bekliyor",
      state: input.insightCount ? "complete" : "pending",
    },
  ];

  if (input.reviewCount > 0) {
    return {
      tone: "review",
      label: "Karar bekliyor",
      description: `${input.reviewCount} işlem önerisi sizin kararınızı bekliyor.`,
      actionTitle: `${input.reviewCount} kararınızı bekliyor`,
      actionDescription: "Belirsiz veya hassas işlem önerilerini inceleyerek çalışmayı ilerletin.",
      actionLabel: "Kararları incele",
      actionTarget: "reviews",
      flow,
    };
  }

  if (input.sourceCount === 0) {
    return {
      tone: "empty",
      label: "Kaynak bekliyor",
      description: "Projenin analize başlayabilmesi için ilk veri kaynağını ekleyin.",
      actionTitle: "İlk kaynağı ekleyin",
      actionDescription: "Görsel, belge veya tablo yükleyerek projenin veri hazırlık sürecini başlatın.",
      actionLabel: "Kaynak ekle",
      actionTarget: "data",
      flow,
    };
  }

  if (input.reviewSourceCount > 0) {
    return {
      tone: "review",
      label: "Doğrulama gerekli",
      description: `${input.reviewSourceCount} kaynak analize katılmadan önce incelenmeli.`,
      actionTitle: "Kaynak doğrulamasını tamamlayın",
      actionDescription: "İşaretlenen kaynakların yapısını ve çıkarılan alanlarını kontrol edin.",
      actionLabel: "Kaynakları doğrula",
      actionTarget: "data",
      flow,
    };
  }

  if (!hasStructuredOutput) {
    return {
      tone: "preparing",
      label: "Hazırlanıyor",
      description: "Kaynaklar eklendi; yapılandırılmış çıktının hazırlanması gerekiyor.",
      actionTitle: "Kaynakları analize hazırlayın",
      actionDescription: "Eklenen kaynakların durumunu kontrol ederek yapılandırma adımını tamamlayın.",
      actionLabel: "Veri hazırlığını aç",
      actionTarget: "data",
      flow,
    };
  }

  if (input.insightCount === 0) {
    return {
      tone: "ready",
      label: "Analize hazır",
      description: `${input.sourceCount} kaynak yapılandırıldı ve analiz için hazır.`,
      actionTitle: "İlk analizi başlatın",
      actionDescription: "Hazır kaynakları seçerek analiz planını oluşturun ve çalıştırın.",
      actionLabel: "Analize geç",
      actionTarget: "data",
      flow,
    };
  }

  return {
    tone: "complete",
    label: "İçgörüler hazır",
    description: `${input.insightCount} içgörü karar vermeniz için hazır.`,
    actionTitle: "İçgörüleri değerlendirin",
    actionDescription: "Analiz sonuçlarını kanıtlarıyla inceleyin ve sonraki kararı belirleyin.",
    actionLabel: "İçgörüleri aç",
    actionTarget: "insights",
    flow,
  };
}
