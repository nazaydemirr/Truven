export type QualityIssue = {
  row: number | null;
  column: string | null;
  type: string;
  action: string;
  reasonCode: string;
};

export type QualitySnapshot = {
  profile: { row_count: number; columns: Array<{ name: string }> };
  qualityIssues: QualityIssue[];
};

type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export async function fetchQuality(datasetVersionId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<QualitySnapshot> {
  const url = apiPath(`/dataset-versions/${encodeURIComponent(datasetVersionId)}/quality`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kalite bilgisi yüklenemedi.");
  return {
    profile: payload.profile,
    qualityIssues: payload.quality_issues.map((issue: { row: number | null; column: string | null; type: string; action: string; reason_code: string }) => ({
      row: issue.row,
      column: issue.column,
      type: issue.type,
      action: issue.action,
      reasonCode: issue.reason_code,
    })),
  };
}
import { apiPath } from "../../api";
