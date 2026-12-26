import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import settings from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import type { JsonSchema } from '../types'
import { RuleValueInput } from './RuleValueInput'

function Harness({ schema, initial }: { schema: JsonSchema; initial: unknown }) {
  const [value, setValue] = useState<unknown>(initial)
  return (
    <>
      <RuleValueInput schema={schema} value={value} onChange={setValue} label="Value" />
      <output data-testid="value">{JSON.stringify(value) ?? 'undefined'}</output>
    </>
  )
}
const out = () => screen.getByTestId('value').textContent

describe('RuleValueInput', () => {
  it('renders an integer input and reports numbers (empty = undefined)', async () => {
    renderWithProviders(<Harness schema={{ type: 'integer', minimum: 1 }} initial={30} />)
    const input = screen.getByLabelText('Value')
    expect(input).toHaveAttribute('type', 'number')
    expect(input).toHaveAttribute('min', '1')
    await userEvent.clear(input)
    expect(out()).toBe('undefined')
    await userEvent.type(input, '25')
    expect(out()).toBe('25')
  })

  it('renders a checkbox for booleans', async () => {
    renderWithProviders(<Harness schema={{ type: 'boolean' }} initial={false} />)
    await userEvent.click(screen.getByRole('checkbox', { name: 'Value' }))
    expect(out()).toBe('true')
  })

  it('renders a select for enums', async () => {
    renderWithProviders(<Harness schema={{ enum: ['off', 'manual', 'api'] }} initial="manual" />)
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      settings.rules.word.off,
      settings.rules.word.manual,
      settings.rules.word.api,
    ])
    await userEvent.selectOptions(screen.getByLabelText('Value'), 'api')
    expect(out()).toBe('"api"')
  })

  it('renders a comma list for integer lists and parses it', async () => {
    renderWithProviders(
      <Harness schema={{ type: 'array', items: { type: 'integer' } }} initial={[60, 30, 7]} />,
    )
    const input = screen.getByLabelText('Value')
    expect(input).toHaveValue('60, 30, 7')
    await userEvent.clear(input)
    await userEvent.type(input, '90, 14')
    expect(out()).toBe('[90,14]')
    await userEvent.type(input, ', x')
    expect(out()).toBe('undefined') // incomplete or invalid text is not a value
  })

  it('renders a comma list for string lists', async () => {
    renderWithProviders(
      <Harness schema={{ type: 'array', items: { type: 'string' } }} initial={['REG_2P']} />,
    )
    await userEvent.type(screen.getByLabelText('Value'), ', REG_4P')
    expect(out()).toBe('["REG_2P","REG_4P"]')
  })

  it('renders one field per property for objects', async () => {
    const schema: JsonSchema = {
      type: 'object',
      properties: { limit: { type: 'integer', minimum: 1 }, mode: { enum: ['WARN', 'BLOCK'] } },
    }
    renderWithProviders(<Harness schema={schema} initial={{ limit: 5, mode: 'WARN' }} />)
    await userEvent.selectOptions(screen.getByLabelText(/^(mode|পদ্ধতি)$/i), 'BLOCK')
    expect(out()).toBe('{"limit":5,"mode":"BLOCK"}')
    await userEvent.clear(screen.getByLabelText(/^(limit|সীমা)$/i))
    await userEvent.type(screen.getByLabelText(/^(limit|সীমা)$/i), '7')
    expect(out()).toBe('{"limit":7,"mode":"BLOCK"}')
  })
})
