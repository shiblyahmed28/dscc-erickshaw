import { useEffect, type ReactNode } from 'react'
import { applyCity, useCity } from './city'

/** Fetches the city (public endpoint) and puts its words into every translated string (X2.5). */
export function CityProvider({ children }: { children: ReactNode }) {
  const city = useCity()
  useEffect(() => {
    applyCity(city)
  }, [city])
  return <>{children}</>
}
