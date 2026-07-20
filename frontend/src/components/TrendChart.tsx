import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { init, use } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";

import type { AssetHistoryPoint } from "../api/types";

interface TrendChartProps {
  history: AssetHistoryPoint[];
  mode: "points" | "price";
}

use([LineChart, GridComponent, TooltipComponent, SVGRenderer]);

export function TrendChart({ history, mode }: TrendChartProps) {
  const chartRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = chartRef.current;
    if (!element || element.clientWidth === 0) return;
    const chart = init(element, undefined, { renderer: "svg" });
    chart.setOption(chartOptions(history, mode));
    const resize = () => chart.resize();
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      chart.dispose();
    };
  }, [history, mode]);
  return <div ref={chartRef} className="trend-chart" role="img" aria-label="资产趋势图" />;
}

function chartOptions(history: AssetHistoryPoint[], mode: "points" | "price") {
  const isPrice = mode === "price";
  return {
    backgroundColor: "transparent",
    grid: { left: 42, right: 20, top: 24, bottom: 36 },
    tooltip: { trigger: "axis" },
    xAxis: {
      type: "category",
      data: history.map((point) => `R${point.roundNumber}`),
      axisLabel: { color: "#8ea0b9" },
    },
    yAxis: { type: "value", axisLabel: { color: "#8ea0b9" }, splitLine: { lineStyle: { color: "#23334a" } } },
    series: [
      {
        type: "line",
        smooth: true,
        showSymbol: history.length < 8,
        lineStyle: { width: 3, color: "#4be0b4" },
        areaStyle: { color: "rgba(75, 224, 180, .10)" },
        data: history.map((point) => (isPrice ? point.priceTenths / 10 : point.seasonPoints)),
      },
    ],
  };
}
