import { AdminRefreshResponse, RankingRequest, RankingResponse, StatsSchemaResponse } from "@/api/types";

async function parseJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.text();
    throw new Error(payload || `Request failed with status ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchStatsSchema(): Promise<StatsSchemaResponse> {
  const response = await fetch("/api/stats/schema");
  return parseJson<StatsSchemaResponse>(response);
}

export async function postRankings(body: RankingRequest): Promise<RankingResponse> {
  const response = await fetch("/api/rankings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });

  return parseJson<RankingResponse>(response);
}

export async function postAdminRefresh(): Promise<AdminRefreshResponse> {
  const response = await fetch("/api/admin/refresh", {
    method: "POST",
  });
  return parseJson<AdminRefreshResponse>(response);
}
