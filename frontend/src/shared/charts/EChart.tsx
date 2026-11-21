import { useEffect, useRef } from 'react'
import type { EChartsCoreOption } from 'echarts/core'

interface Props {
  option: EChartsCoreOption
  /** What the chart shows, for screen readers (the text summary sits under the chart). */
  label: string
  height?: number
}

type Instance = {
  setOption: (o: EChartsCoreOption, notMerge?: boolean) => void
  resize: () => void
  dispose: () => void
}

let loader: Promise<typeof import('echarts/core')> | null = null
/** ECharts is loaded on first use, with only the chart types the dashboard needs. */
async function load() {
  loader ??= (async () => {
    const core = await import('echarts/core')
    const [{ BarChart, LineChart, FunnelChart }, comps, { SVGRenderer }] = await Promise.all([
      import('echarts/charts'),
      import('echarts/components'),
      import('echarts/renderers'),
    ])
    core.use([
      BarChart,
      LineChart,
      FunnelChart,
      comps.GridComponent,
      comps.TooltipComponent,
      SVGRenderer,
    ])
    return core
  })()
  return loader
}

export function EChart({ option, label, height = 220 }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const chart = useRef<Instance | null>(null)
  const optionRef = useRef(option)
  useEffect(() => {
    optionRef.current = option
  })
  const signature = JSON.stringify(option)
  useEffect(() => {
    let dead = false
    let observer: ResizeObserver | undefined
    void load()
      .then((echarts) => {
        if (dead || !box.current) return
        chart.current = echarts.init(box.current, undefined, {
          renderer: 'svg',
        }) as unknown as Instance
        chart.current.setOption(optionRef.current, true)
        if (typeof ResizeObserver !== 'undefined') {
          observer = new ResizeObserver(() => chart.current?.resize())
          observer.observe(box.current)
        }
      })
      .catch(() => undefined) // no chart is better than a broken page; the data table remains
    return () => {
      dead = true
      observer?.disconnect()
      chart.current?.dispose()
      chart.current = null
    }
  }, [])
  useEffect(() => {
    chart.current?.setOption(optionRef.current, true)
  }, [signature])
  return (
    <div
      ref={box}
      role="img"
      aria-label={label}
      style={{ height }}
      className="w-full"
      data-testid="echart"
    />
  )
}
