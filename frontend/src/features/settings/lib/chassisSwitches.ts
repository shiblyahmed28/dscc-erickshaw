import type { SettingEntry } from '../api/settingsApi'

/** The ordinary settings each switch controls: shown under it, greyed out while it is off. */
export const CHASSIS_CHILDREN: Record<string, string[]> = {
  CHASSIS_PROTECT_SALE_CODE: [
    'CHASSIS_SALE_CODE_LENGTH',
    'CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS',
  ],
  CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS: [
    'CHASSIS_FAILED_ATTEMPTS_FREEZE',
    'CHASSIS_FAILED_WINDOW_HOURS',
  ],
  CHASSIS_PROTECT_CHIP: ['CHASSIS_CHIP_REQUIRED', 'CHASSIS_CHIP_REQUIRED_FROM'],
}

/** Is a setting greyed out because the switch above it is off? */
export function greyedOut(key: string, entries: SettingEntry[]): boolean {
  return Object.entries(CHASSIS_CHILDREN).some(
    ([parent, kids]) =>
      kids.includes(key) && entries.find((e) => e.key === parent)?.value === false,
  )
}
