import { createContext, useContext } from 'react'

/** The same step components serve the counter wizard and the Citizen Portal. */
export type WizardMode = 'counter' | 'citizen'

const WizardModeContext = createContext<WizardMode>('counter')
export const WizardModeProvider = WizardModeContext.Provider
export const useWizardMode = (): WizardMode => useContext(WizardModeContext)

/** Where each mode reads its lookups and sends uploads. */
export const WIZARD_PATHS = {
  counter: {
    zones: '/workflow/wizard/zones/',
    garages: '/workflow/wizard/garages/',
    models: '/workflow/wizard/models/',
    wards: '/workflow/wizard/wards/',
    chassis: '/workflow/wizard/chassis/',
    upload: undefined,
  },
  citizen: {
    zones: '/citizen/zones/',
    garages: '/citizen/garages/approved/',
    models: '/citizen/models/',
    wards: '/citizen/wards/',
    chassis: '/citizen/chassis/',
    upload: '/citizen/files/',
  },
} as const
