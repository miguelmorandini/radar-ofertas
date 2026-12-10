"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatBRL, formatDateBR } from "@/lib/format";
import type { PricePoint } from "@/lib/types";

const MARKET_COLORS = ["#155e3b", "#c2410c", "#1d4ed8", "#7c2d12", "#0f766e"];

interface ChartProps {
  timeline: PricePoint[];
  historicalAvg: number | null;
}

export function PriceHistoryChart({ timeline, historicalAvg }: ChartProps) {
  if (!timeline.length) {
    return (
      <div className="empty-state">
        Ainda não há histórico suficiente para traçar a evolução de preço.
      </div>
    );
  }

  const markets = Array.from(new Set(timeline.map((pt) => pt.supermarket_name)));

  // Pivot by date so each supermarket becomes its own series
  const byDate = new Map<string, Record<string, string | number>>();
  for (const pt of timeline) {
    const row = byDate.get(pt.date) ?? { date: pt.date, label: formatDateBR(pt.date) };
    row[pt.supermarket_name] = pt.effective_best_price;
    byDate.set(pt.date, row);
  }
  const chartData = Array.from(byDate.values());

  return (
    <div style={{ width: "100%", height: 340 }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 14, right: 20, left: 4, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5dfd3" />
          <XAxis dataKey="label" stroke="#71717a" fontSize={12} />
          <YAxis
            stroke="#71717a"
            fontSize={12}
            width={68}
            domain={["auto", "auto"]}
            tickFormatter={(val) => `R$ ${Number(val).toFixed(2).replace(".", ",")}`}
          />
          <Tooltip
            formatter={(val) => formatBRL(Number(val))}
            labelFormatter={(label) => `Tabloide de ${label}`}
            contentStyle={{
              backgroundColor: "#ffffff",
              border: "1px solid #cfc6b5",
              borderRadius: "10px",
              fontSize: "0.85rem",
            }}
          />
          <Legend />
          {historicalAvg !== null && (
            <ReferenceLine
              y={historicalAvg}
              stroke="#71717a"
              strokeDasharray="5 5"
              label={{
                value: `Média ${formatBRL(historicalAvg)}`,
                position: "insideTopRight",
                fill: "#52525b",
                fontSize: 11,
              }}
            />
          )}
          {markets.map((market, idx) => (
            <Line
              key={market}
              type="monotone"
              dataKey={market}
              stroke={MARKET_COLORS[idx % MARKET_COLORS.length]}
              strokeWidth={2.5}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
