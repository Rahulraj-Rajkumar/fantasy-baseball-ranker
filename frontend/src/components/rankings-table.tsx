import { Fragment, useMemo, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

import { RankedPlayer } from "@/api/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, Tbody, Td, Th, Thead } from "@/components/ui/table";

interface RankingsTableProps {
  results: RankedPlayer[];
  statColumns: string[];
}

export function RankingsTable({ results, statColumns }: RankingsTableProps) {
  const [expandedPlayerId, setExpandedPlayerId] = useState<number | null>(null);

  const visibleColumns = useMemo(() => statColumns.slice(0, 6), [statColumns]);

  if (!results.length) {
    return (
      <Card>
        <p className="text-sm text-muted-foreground">No players matched your filters.</p>
      </Card>
    );
  }

  return (
    <Card className="overflow-hidden">
      <div className="overflow-x-auto">
        <Table>
          <Thead>
            <tr>
              <Th>Rank</Th>
              <Th>Player</Th>
              <Th>Team</Th>
              <Th>Pos</Th>
              <Th>Score</Th>
              {visibleColumns.map((column) => (
                <Th key={column}>{column}</Th>
              ))}
              <Th className="w-20 text-right">Details</Th>
            </tr>
          </Thead>
          <Tbody>
            {results.map((player) => {
              const isExpanded = expandedPlayerId === player.playerId;

              const detailColSpan = 6 + visibleColumns.length;

              return (
                <Fragment key={player.playerId}>
                  <tr key={player.playerId} className="bg-white/65">
                    <Td className="font-semibold">{player.rank}</Td>
                    <Td>
                      <div className="font-semibold">{player.name}</div>
                    </Td>
                    <Td>{player.team}</Td>
                    <Td className="space-x-1">
                      {player.positions.map((position) => (
                        <Badge key={`${player.playerId}-${position}`}>{position}</Badge>
                      ))}
                    </Td>
                    <Td className="font-semibold">{player.compositeScore.toFixed(3)}</Td>
                    {visibleColumns.map((column) => {
                      const value = player.stats[column];
                      return <Td key={`${player.playerId}-${column}`}>{value == null ? "-" : value}</Td>;
                    })}
                    <Td className="text-right">
                      <Button
                        variant="ghost"
                        className="px-2"
                        onClick={() => setExpandedPlayerId(isExpanded ? null : player.playerId)}
                      >
                        {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                      </Button>
                    </Td>
                  </tr>
                  {isExpanded && (
                    <tr>
                      <Td colSpan={detailColSpan} className="bg-muted/40">
                        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                          {Object.keys(player.stats).map((statKey) => (
                            <div
                              key={`${player.playerId}-${statKey}-details`}
                              className="rounded-md border border-border/80 bg-white/80 px-3 py-2"
                            >
                              <p className="text-xs font-semibold text-muted-foreground">{statKey}</p>
                              <p className="text-xs">Value: {player.stats[statKey] ?? "N/A"}</p>
                              <p className="text-xs">Normalized: {player.normalized[statKey]?.toFixed(3) ?? "0.000"}</p>
                              <p className="text-xs">Contribution: {player.contributions[statKey]?.toFixed(3) ?? "0.000"}</p>
                            </div>
                          ))}
                        </div>
                        {!!player.missingStats.length && (
                          <p className="mt-2 text-xs text-muted-foreground">
                            Missing stats treated as league-average: {player.missingStats.join(", ")}
                          </p>
                        )}
                      </Td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </Tbody>
        </Table>
      </div>
    </Card>
  );
}
