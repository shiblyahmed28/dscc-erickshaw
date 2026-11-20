import { PlaceFormPage } from './PlaceFormPage'

export function GarageFormPage() {
  return <PlaceFormPage kind="garage" />
}
export function ChargingPointFormPage() {
  return <PlaceFormPage kind="charging_point" />
}
export function ParkingAreaFormPage() {
  return <PlaceFormPage kind="parking_area" />
}
