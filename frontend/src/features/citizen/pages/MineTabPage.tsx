import MyLicencesPage from '@/features/licences/pages/MyLicencesPage'
import VehiclesPage from './VehiclesPage'

/** X3.2: the citizen tab "My vehicles and licences": the e-rickshaws, then the licences. */
export default function MineTabPage() {
  return (
    <div className="grid gap-8">
      <VehiclesPage />
      <MyLicencesPage />
    </div>
  )
}
