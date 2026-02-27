export type PlayerType = "hitters" | "pitchers" | "both";
export type TimeWindow = "season" | "last30" | "last14";
export type NormalizationMethod = "zscore" | "minmax";

export interface StatDescriptor {
  key: string;
  label: string;
  playerType: "hitters" | "pitchers";
  inverse: boolean;
  defaultWeight: number;
}

export interface StatsSchemaResponse {
  normalizationOptions: NormalizationMethod[];
  presets: Record<"hitters" | "pitchers", Record<string, Record<string, number>>>;
  stats: StatDescriptor[];
}

export interface RankingFilters {
  positions: string[];
  teams: string[];
  minPA?: number;
  minIP?: number;
}

export interface RankingRequest {
  playerType: PlayerType;
  season: number;
  timeWindow: TimeWindow;
  filters: RankingFilters;
  normalization: NormalizationMethod;
  weights: Record<string, number>;
}

export interface RankedPlayer {
  rank: number;
  playerId: number;
  name: string;
  team: string;
  positions: string[];
  compositeScore: number;
  stats: Record<string, number | null>;
  normalized: Record<string, number>;
  contributions: Record<string, number>;
  missingStats: string[];
}

export interface RankingResponse {
  generatedAt: string;
  playerType: PlayerType;
  season: number;
  timeWindow: TimeWindow;
  count: number;
  results: RankedPlayer[];
}

export interface AdminRefreshResponse {
  generatedAt: string;
  season: number;
  players: number;
  statRows: number;
}
