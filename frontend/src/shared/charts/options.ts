import type { EChartsCoreOption } from 'echarts/core'
import type { ChartTokens } from './tokens'

/** Pure builders of ECharts options: all colours come from the theme tokens, all numbers through
 * the supplied formatters (Bangla digits in `bn`), so a theme or language switch is just a new
 * option object. */
export interface Format {
  /** axis and tooltip number */
  value: (n: number) => string
  /** axis label of a category (a date, a channel, ...) */
  label?: (s: string) => string
}

const base = (t: ChartTokens) => ({
  textStyle: { color: t.ink, fontFamily: 'inherit' },
  animation: false,
  grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
  tooltip: {
    trigger: 'axis' as const,
    backgroundColor: t.surface,
    borderColor: t.line,
    textStyle: { color: t.ink },
  },
})

export function barOption(
  t: ChartTokens,
  f: Format,
  data: { labels: string[]; values: number[] },
  color?: string,
): EChartsCoreOption {
  return {
    ...base(t),
    xAxis: {
      type: 'category',
      data: data.labels,
      axisLabel: { color: t.muted, formatter: f.label ?? ((s: string) => s) },
      axisLine: { lineStyle: { color: t.line } },
    },
    yAxis: {
      type: 'value',
      minInterval: 1, // half steps would be rounded to the same number twice
      axisLabel: { color: t.muted, hideOverlap: true, formatter: (v: number) => f.value(v) },
      splitLine: { lineStyle: { color: t.line } },
    },
    tooltip: { ...base(t).tooltip, valueFormatter: (v: number) => f.value(v) },
    series: [{ type: 'bar', data: data.values, itemStyle: { color: color ?? t.brand } }],
  }
}

/** Lines of whole words. The chart's own wrapping breaks Bangla in the middle of a word. */
export function wrapWords(text: string, max = 16): string {
  const lines: string[] = []
  for (const word of text.split(' ')) {
    const last = lines.at(-1)
    if (last !== undefined && last.length + 1 + word.length <= max)
      lines[lines.length - 1] = `${last} ${word}`
    else lines.push(word)
  }
  return lines.join('\n')
}

export function horizontalBarOption(
  t: ChartTokens,
  f: Format,
  data: { labels: string[]; values: number[] },
): EChartsCoreOption {
  return {
    ...base(t),
    xAxis: {
      type: 'value',
      minInterval: 1, // half steps would be rounded to the same number twice
      splitNumber: 3,
      axisLabel: { color: t.muted, hideOverlap: true, formatter: (v: number) => f.value(v) },
      splitLine: { lineStyle: { color: t.line } },
    },
    yAxis: {
      type: 'category',
      data: data.labels,
      inverse: true,
      axisLabel: {
        color: t.muted,
        formatter: (s: string) => wrapWords(f.label ? f.label(s) : s),
      },
      axisLine: { lineStyle: { color: t.line } },
    },
    tooltip: { ...base(t).tooltip, valueFormatter: (v: number) => f.value(v) },
    series: [{ type: 'bar', data: data.values, itemStyle: { color: t.brand } }],
  }
}

export function lineOption(
  t: ChartTokens,
  f: Format,
  data: { labels: string[]; values: number[] },
): EChartsCoreOption {
  return {
    ...base(t),
    xAxis: {
      type: 'category',
      data: data.labels,
      boundaryGap: false,
      axisLabel: { color: t.muted, formatter: f.label ?? ((s: string) => s) },
      axisLine: { lineStyle: { color: t.line } },
    },
    yAxis: {
      type: 'value',
      minInterval: 1, // half steps would be rounded to the same number twice
      axisLabel: { color: t.muted, hideOverlap: true, formatter: (v: number) => f.value(v) },
      splitLine: { lineStyle: { color: t.line } },
    },
    tooltip: { ...base(t).tooltip, valueFormatter: (v: number) => f.value(v) },
    series: [
      {
        type: 'line',
        data: data.values,
        smooth: false,
        symbolSize: 6,
        itemStyle: { color: t.brand },
        lineStyle: { color: t.brand, width: 2 },
      },
    ],
  }
}

export function funnelOption(
  t: ChartTokens,
  f: Format,
  data: { name: string; value: number }[],
): EChartsCoreOption {
  return {
    ...base(t),
    tooltip: {
      trigger: 'item',
      backgroundColor: t.surface,
      borderColor: t.line,
      textStyle: { color: t.ink },
      valueFormatter: (v: number) => f.value(v),
    },
    series: [
      {
        type: 'funnel',
        left: '4%',
        right: '4%',
        top: 8,
        bottom: 8,
        sort: 'none',
        gap: 3,
        label: {
          color: t.ink,
          formatter: (p: { name: string; value: number }) => `${p.name}: ${f.value(p.value)}`,
        },
        itemStyle: { color: t.brand, borderColor: t.surface },
        data: data.map((d, i) => ({
          ...d,
          itemStyle: { opacity: 1 - i * 0.14 },
        })),
      },
    ],
  }
}
