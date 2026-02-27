import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { fetchStatsSchema, postAdminRefresh, postRankings } from "@/api/client";
import {
  NormalizationMethod,
  PlayerType,
  RankedPlayer,
  RankingRequest,
  StatsSchemaResponse,
  TimeWindow,
} from "@/api/types";
import { RankingsTable } from "@/components/rankings-table";
import { StatSlider } from "@/components/stat-slider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";

const HITTER_POSITIONS = ["C", "1B", "2B", "3B", "SS", "OF", "DH"];
const PITCHER_POSITIONS = ["SP", "RP"];

function defaultPositionsFor(playerType: PlayerType): string {
  if (playerType === "hitters") {
    return HITTER_POSITIONS.join(",");
  }
  if (playerType === "pitchers") {
    return PITCHER_POSITIONS.join(",");
  }
  return [...HITTER_POSITIONS, ...PITCHER_POSITIONS].join(",");
}

function buildCombinedPreset(schema: StatsSchemaResponse, presetName: string): Record<string, number> {
  const hitterWeights = schema.presets.hitters[presetName] ?? schema.presets.hitters.Balanced;
  const pitcherWeights = schema.presets.pitchers[presetName] ?? schema.presets.pitchers.Balanced;
  return { ...hitterWeights, ...pitcherWeights };
}

export function RankingsPage() {
  const [playerType, setPlayerType] = useState<PlayerType>("both");
  const [season, setSeason] = useState<number>(2025);
  const [timeWindow, setTimeWindow] = useState<TimeWindow>("season");
  const [normalization, setNormalization] = useState<NormalizationMethod>("zscore");
  const [positionsText, setPositionsText] = useState<string>(defaultPositionsFor("both"));
  const [teamsText, setTeamsText] = useState<string>("");
  const [minPA, setMinPA] = useState<string>("120");
  const [minIP, setMinIP] = useState<string>("20");
  const [preset, setPreset] = useState<string>("Balanced");
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [lastRankingRequest, setLastRankingRequest] = useState<RankingRequest | null>(null);

  const schemaQuery = useQuery({
    queryKey: ["stats-schema"],
    queryFn: fetchStatsSchema,
  });

  const rankingMutation = useMutation({
    mutationFn: (payload: RankingRequest) => postRankings(payload),
  });
  const refreshMutation = useMutation({
    mutationFn: postAdminRefresh,
    onSuccess: async () => {
      await schemaQuery.refetch();
      if (lastRankingRequest) {
        await rankingMutation.mutateAsync(lastRankingRequest);
      }
    },
  });

  const schema = schemaQuery.data;

  const availablePresets = useMemo(() => {
    if (!schema) {
      return ["Balanced"];
    }

    if (playerType === "hitters") {
      return Object.keys(schema.presets.hitters);
    }

    if (playerType === "pitchers") {
      return Object.keys(schema.presets.pitchers);
    }

    const hitterPresetNames = new Set(Object.keys(schema.presets.hitters));
    return Object.keys(schema.presets.pitchers).filter((name) => hitterPresetNames.has(name));
  }, [playerType, schema]);

  const activeStats = useMemo(() => {
    if (!schema) {
      return [];
    }

    if (playerType === "both") {
      return schema.stats;
    }

    return schema.stats.filter((stat) => stat.playerType === playerType);
  }, [playerType, schema]);

  useEffect(() => {
    if (!schema) {
      return;
    }

    const defaultPreset = availablePresets.includes("Balanced")
      ? "Balanced"
      : availablePresets[0] ?? "Balanced";
    setPreset(defaultPreset);

    if (playerType === "hitters") {
      setWeights(schema.presets.hitters[defaultPreset] ?? schema.presets.hitters.Balanced);
      return;
    }

    if (playerType === "pitchers") {
      setWeights(schema.presets.pitchers[defaultPreset] ?? schema.presets.pitchers.Balanced);
      return;
    }

    setWeights(buildCombinedPreset(schema, defaultPreset));
  }, [playerType, schema, availablePresets]);

  const handlePresetChange = (nextPreset: string) => {
    if (!schema) {
      return;
    }

    if (nextPreset === "Custom") {
      setPreset("Custom");
      return;
    }

    setPreset(nextPreset);

    if (playerType === "hitters") {
      setWeights(schema.presets.hitters[nextPreset] ?? schema.presets.hitters.Balanced);
      return;
    }

    if (playerType === "pitchers") {
      setWeights(schema.presets.pitchers[nextPreset] ?? schema.presets.pitchers.Balanced);
      return;
    }

    setWeights(buildCombinedPreset(schema, nextPreset));
  };

  const handleSliderChange = (statKey: string, value: number) => {
    setPreset("Custom");
    setWeights((current) => ({ ...current, [statKey]: Number(value.toFixed(1)) }));
  };

  const handlePlayerTypeChange = (nextPlayerType: PlayerType) => {
    setPlayerType(nextPlayerType);
    setPositionsText(defaultPositionsFor(nextPlayerType));

    if (nextPlayerType === "hitters") {
      setMinPA("120");
      setMinIP("");
      return;
    }

    if (nextPlayerType === "pitchers") {
      setMinPA("");
      setMinIP("20");
      return;
    }

    setMinPA("120");
    setMinIP("20");
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const positions = positionsText
      .split(",")
      .map((value) => value.trim().toUpperCase())
      .filter(Boolean);
    const teams = teamsText
      .split(",")
      .map((value) => value.trim().toUpperCase())
      .filter(Boolean);

    const request: RankingRequest = {
      playerType,
      season,
      timeWindow,
      normalization,
      filters: {
        positions,
        teams,
        minPA: minPA ? Number(minPA) : undefined,
        minIP: minIP ? Number(minIP) : undefined,
      },
      weights,
    };

    setLastRankingRequest(request);
    await rankingMutation.mutateAsync(request);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-primary">Fantasy Baseball</p>
        <h1 className="text-3xl font-extrabold tracking-tight">Player Ranking Workbench</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Tune category weights, apply filters, and generate explainable rankings.
        </p>
      </header>

      {schemaQuery.isLoading && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </div>
      )}

      {schemaQuery.error && (
        <Alert>
          Failed to load stat schema: {(schemaQuery.error as Error).message}
        </Alert>
      )}

      {schema && (
        <form onSubmit={handleSubmit} className="space-y-6">
          <Card className="bg-field">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Player Type
                </label>
                <Select value={playerType} onChange={(event) => handlePlayerTypeChange(event.target.value as PlayerType)}>
                  <option value="hitters">Hitters</option>
                  <option value="pitchers">Pitchers</option>
                  <option value="both">Both</option>
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Preset
                </label>
                <Select value={preset} onChange={(event) => handlePresetChange(event.target.value)}>
                  {availablePresets.map((presetOption) => (
                    <option key={presetOption} value={presetOption}>
                      {presetOption}
                    </option>
                  ))}
                  <option value="Custom">Custom</option>
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Season
                </label>
                <Input
                  type="number"
                  value={season}
                  onChange={(event) => setSeason(Number(event.target.value))}
                  min={2000}
                  max={2100}
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Time Window
                </label>
                <Select value={timeWindow} onChange={(event) => setTimeWindow(event.target.value as TimeWindow)}>
                  <option value="season">Season to Date</option>
                  <option value="last30">Last 30</option>
                  <option value="last14">Last 14</option>
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Normalization
                </label>
                <Select
                  value={normalization}
                  onChange={(event) => setNormalization(event.target.value as NormalizationMethod)}
                >
                  {schema.normalizationOptions.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Positions (CSV)
                </label>
                <Input value={positionsText} onChange={(event) => setPositionsText(event.target.value)} />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Teams (CSV)
                </label>
                <Input value={teamsText} onChange={(event) => setTeamsText(event.target.value)} placeholder="SEA,LAD" />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Min PA
                  </label>
                  <Input value={minPA} onChange={(event) => setMinPA(event.target.value)} type="number" min={0} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Min IP
                  </label>
                  <Input value={minIP} onChange={(event) => setMinIP(event.target.value)} type="number" min={0} />
                </div>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-3">
              <Button type="submit" disabled={rankingMutation.isPending}>
                {rankingMutation.isPending ? "Generating..." : "Generate Rankings"}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => refreshMutation.mutate()}
                disabled={refreshMutation.isPending || rankingMutation.isPending}
              >
                {refreshMutation.isPending ? "Refreshing..." : "Refresh Stats"}
              </Button>
            </div>
          </Card>

          <Card>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">Stat Weights</h2>
              <p className="text-xs text-muted-foreground">Slider range: 0.0 to 5.0</p>
            </div>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {activeStats.map((stat) => (
                <StatSlider
                  key={stat.key}
                  statKey={stat.key}
                  label={stat.label}
                  inverse={stat.inverse}
                  value={weights[stat.key] ?? stat.defaultWeight}
                  onChange={handleSliderChange}
                />
              ))}
            </div>
          </Card>
        </form>
      )}

      {rankingMutation.error && (
        <Alert className="mt-6">Ranking request failed: {(rankingMutation.error as Error).message}</Alert>
      )}
      {refreshMutation.error && (
        <Alert className="mt-6">Stats refresh failed: {(refreshMutation.error as Error).message}</Alert>
      )}
      {refreshMutation.data && !refreshMutation.error && (
        <Alert className="mt-6">
          Refreshed {refreshMutation.data.players} players ({refreshMutation.data.statRows} stat rows) for season{" "}
          {refreshMutation.data.season} at {new Date(refreshMutation.data.generatedAt).toLocaleString()}.
        </Alert>
      )}

      <section className="mt-6">
        {rankingMutation.isPending && (
          <Card>
            <Skeleton className="mb-2 h-6 w-40" />
            <Skeleton className="mb-2 h-10" />
            <Skeleton className="h-10" />
          </Card>
        )}

        {rankingMutation.data && (
          <>
            <div className="mb-3 text-sm text-muted-foreground">
              Generated {new Date(rankingMutation.data.generatedAt).toLocaleString()} | {rankingMutation.data.count} players
            </div>
            <RankingsTable
              results={rankingMutation.data.results as RankedPlayer[]}
              statColumns={activeStats.map((stat) => stat.key)}
            />
          </>
        )}
      </section>
    </div>
  );
}
