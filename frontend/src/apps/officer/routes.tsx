import { lazy, type ReactNode } from 'react'
import type { RouteObject } from 'react-router'
import { OfficerLayout } from '@/shared/layout/OfficerLayout'
import { HomeGate } from '@/shared/layout/HomeGate'
import { PortalGate } from '@/features/manufacturer/components/PortalGate'
import { PlaceholderPage } from '@/shared/components/PlaceholderPage'
import { RequirePermission } from '@/shared/auth/RequirePermission'
import { ForbiddenPage, NotFoundPage } from '@/shared/pages/ErrorPages'
import { ALL_MENU_ITEMS, SETTINGS_HUB } from './menu'

const DashboardPage = lazy(() => import('@/features/dashboard/pages/DashboardPage'))
const RefundsPage = lazy(() => import('@/features/finance/pages/RefundsPage'))
const ChassisReviewPage = lazy(() => import('@/features/chassis/pages/ChassisReviewPage'))
const ManufacturerModelsPage = lazy(
  () => import('@/features/manufacturer/pages/ManufacturerModelsPage'),
)
const ManufacturerApplicationPage = lazy(
  () => import('@/features/manufacturer/pages/ManufacturerApplicationPage'),
)
const ManufacturerChipsPage = lazy(
  () => import('@/features/manufacturer/pages/ManufacturerChipsPage'),
)
const ManufacturerChassisPage = lazy(
  () => import('@/features/manufacturer/pages/ManufacturerChassisPage'),
)
const ManufacturerImportPage = lazy(
  () => import('@/features/manufacturer/pages/ManufacturerImportPage'),
)
const ReconciliationPage = lazy(() => import('@/features/finance/pages/ReconciliationPage'))
const CounterDayPage = lazy(() => import('@/features/finance/pages/CounterDayPage'))
const PaymentsPage = lazy(() => import('@/features/finance/pages/PaymentsPage'))
const CounterPaymentPage = lazy(() => import('@/features/finance/pages/CounterPaymentPage'))
const MapPage = lazy(() => import('@/features/map/pages/MapPage'))
const ZoneDashboardPage = lazy(() => import('@/features/dashboard/pages/ZoneDashboardPage'))
const ZoneIndexPage = lazy(() => import('@/features/dashboard/pages/ZoneIndexPage'))
const DrilldownListPage = lazy(() => import('@/features/dashboard/pages/DrilldownListPage'))
const AuditLogPage = lazy(() => import('@/features/audit/pages/AuditLogPage'))
const UsersPage = lazy(() => import('@/features/users/pages/UsersPage'))
const UserCreatePage = lazy(() => import('@/features/users/pages/UserCreatePage'))
const UserDetailPage = lazy(() => import('@/features/users/pages/UserDetailPage'))
const RolesPage = lazy(() => import('@/features/roles/pages/RolesPage'))
const RoleEditorPage = lazy(() => import('@/features/roles/pages/RoleEditorPage'))
const QrLandingPage = lazy(() => import('@/features/qr/pages/QrLandingPage'))
const MyProfilePage = lazy(() => import('@/features/staffProfile/pages/MyProfilePage'))
const SignatorySettingsPage = lazy(
  () => import('@/features/staffProfile/pages/SignatorySettingsPage'),
)
const SettingsHubPage = lazy(() => import('@/features/settings/pages/SettingsHubPage'))
const RulesPage = lazy(() => import('@/features/settings/pages/RulesPage'))
const FeesPage = lazy(() => import('@/features/settings/pages/FeesPage'))
const OffencesPage = lazy(() => import('@/features/enforcement/pages/OffencesPage'))
const TaxPage = lazy(() => import('@/features/settings/pages/TaxPage'))
const NumberFormatPage = lazy(() => import('@/features/settings/pages/NumberFormatPage'))
const CardSettingsPage = lazy(() => import('@/features/settings/pages/CardSettingsPage'))
const PlateSettingsPage = lazy(() => import('@/features/settings/pages/PlateSettingsPage'))
const CalendarPage = lazy(() => import('@/features/settings/pages/CalendarPage'))
const AppearancePage = lazy(() => import('@/features/appearance/pages/AppearancePage'))
const HomepageManagementPage = lazy(
  () => import('@/features/homepage/pages/HomepageManagementPage'),
)
const GeographyPage = lazy(() => import('@/features/geo/pages/GeographyPage'))
const OfficesPage = lazy(() => import('@/features/offices/pages/OfficesPage'))
const OwnersPage = lazy(() => import('@/features/owners/pages/OwnersPage'))
const DriversPage = lazy(() => import('@/features/drivers/pages/DriversPage'))
const PersonCreatePage = lazy(() => import('@/features/person/pages/PersonCreatePage'))
const PersonDetailPage = lazy(() => import('@/features/person/pages/PersonDetailPage'))
const PersonEditPage = lazy(() => import('@/features/person/pages/PersonEditPage'))
const VehiclesPage = lazy(() => import('@/features/vehicles/pages/VehiclesPage'))
const VehicleCreatePage = lazy(() => import('@/features/vehicles/pages/VehicleCreatePage'))
const FitnessPage = lazy(() => import('@/features/fitness/pages/FitnessPage'))
const BookingsPage = lazy(() => import('@/features/police/pages/BookingsPage'))
const PoliceDashboardPage = lazy(() => import('@/features/police/pages/DashboardPage'))
const PoliceMapPage = lazy(() => import('@/features/police/pages/FleetMapPage'))
const SlotsPage = lazy(() => import('@/features/police/pages/SlotsPage'))
const ChecklistPage = lazy(() => import('@/features/fitness/pages/ChecklistPage'))
const PoliceSetupPage = lazy(() => import('@/features/police/pages/SetupPage'))
const InspectionPage = lazy(() => import('@/features/fitness/pages/InspectionPage'))
const RegistrationsPage = lazy(() => import('@/features/registration/pages/RegistrationsPage'))
const AppealsPage = lazy(() => import('@/features/appeals/pages/AppealsPage'))
const AppealDecisionPage = lazy(() => import('@/features/appeals/pages/AppealDecisionPage'))
const RevenuePage = lazy(() => import('@/features/finance/pages/RevenuePage'))
const MushakPage = lazy(() => import('@/features/finance/pages/MushakPage'))
const NotificationsPage = lazy(() => import('@/features/notify/pages/NotificationsPage'))
const NotificationMatrixPage = lazy(() => import('@/features/notify/pages/NotificationMatrixPage'))
const SmsOutboxPage = lazy(() => import('@/features/notify/pages/SmsOutboxPage'))
const SmsLogPage = lazy(() => import('@/features/notify/pages/SmsLogPage'))
const UnansweredPage = lazy(() => import('@/features/assistant/pages/UnansweredPage'))
const CitizenAccountsPage = lazy(
  () => import('@/features/citizenAccounts/pages/CitizenAccountsPage'),
)
const CitizenAccountPage = lazy(() => import('@/features/citizenAccounts/pages/CitizenAccountPage'))
const NotificationSettingsPage = lazy(
  () => import('@/features/notify/pages/NotificationSettingsPage'),
)
const InboxPage = lazy(() => import('@/features/approvals/pages/InboxPage'))
const TaskReviewPage = lazy(() => import('@/features/approvals/pages/TaskReviewPage'))
const PolicyEditorPage = lazy(() => import('@/features/approvals/pages/PolicyEditorPage'))
const VehicleProfilePage = lazy(() => import('@/features/profiles/pages/VehicleProfilePage'))
const OwnerProfilePage = lazy(() => import('@/features/profiles/pages/OwnerProfilePage'))
const DriverProfilePage = lazy(() => import('@/features/profiles/pages/DriverProfilePage'))
const VehicleEditPage = lazy(() => import('@/features/vehicles/pages/VehicleEditPage'))
const GaragesPage = lazy(() => import('@/features/garages/pages/GaragesPage'))
const ChargingPointsPage = lazy(() => import('@/features/garages/pages/ChargingPointsPage'))
const ParkingAreasPage = lazy(() => import('@/features/garages/pages/ParkingAreasPage'))
const GarageFormPage = lazy(() =>
  import('@/features/garages/pages/PlaceFormPages').then((m) => ({ default: m.GarageFormPage })),
)
const ChargingPointFormPage = lazy(() =>
  import('@/features/garages/pages/PlaceFormPages').then((m) => ({
    default: m.ChargingPointFormPage,
  })),
)
const ParkingAreaFormPage = lazy(() =>
  import('@/features/garages/pages/PlaceFormPages').then((m) => ({
    default: m.ParkingAreaFormPage,
  })),
)
const FleetMastersPage = lazy(() => import('@/features/settings/pages/FleetMastersPage'))
const ChassisListPage = lazy(() => import('@/features/chassis/pages/ChassisListPage'))
const ChassisDetailPage = lazy(() => import('@/features/chassis/pages/ChassisDetailPage'))
const ApplicationsPage = lazy(() => import('@/features/applications/pages/ApplicationsPage'))
const WizardPage = lazy(() => import('@/features/applications/pages/WizardPage'))
const FormsOutsideSystemPage = lazy(
  () => import('@/features/applications/pages/FormsOutsideSystemPage'),
)
const ApplicationDetailPage = lazy(
  () => import('@/features/applications/pages/ApplicationDetailPage'),
)
const SubmittedPage = lazy(() => import('@/features/applications/pages/SubmittedPage'))
const AcknowledgementPage = lazy(() => import('@/features/applications/pages/AcknowledgementPage'))
const LoginEventsPage = lazy(() => import('@/features/users/pages/LoginEventsPage'))
const DevUploadPage = lazy(() => import('@/features/files/pages/DevUploadPage'))
const EnforcementPage = lazy(() => import('@/features/enforcement/pages/EnforcementPage'))
const CaseDetailPage = lazy(() => import('@/features/enforcement/pages/CaseDetailPage'))
const AccidentsPage = lazy(() => import('@/features/enforcement/pages/AccidentsPage'))
const AccidentFormPage = lazy(() => import('@/features/enforcement/pages/AccidentFormPage'))
const AccidentDetailPage = lazy(() => import('@/features/enforcement/pages/AccidentDetailPage'))
const FileCasePage = lazy(() => import('@/features/enforcement/pages/FileCasePage'))
const WatchPage = lazy(() => import('@/features/tags/pages/WatchPage'))
const LicencesPage = lazy(() => import('@/features/licences/pages/LicencesPage'))
const LicenceProfilePage = lazy(() => import('@/features/licences/pages/LicenceProfilePage'))
const AppointmentsPage = lazy(() => import('@/features/appointments/pages/AppointmentsPage'))
const CommitteesPage = lazy(() => import('@/features/committees/pages/CommitteesPage'))
const ModuleLandingPage = lazy(() => import('@/features/modules/pages/ModuleLandingPage'))
const CommitteeInboxPage = lazy(() => import('@/features/committees/pages/CommitteeInboxPage'))
const CommitteeRoundPage = lazy(() => import('@/features/committees/pages/CommitteeRoundPage'))
const PlacesPage = lazy(() => import('@/features/appointments/pages/PlacesPage'))
const SpeedometersPage = lazy(() => import('@/features/manufacturing/pages/SpeedometersPage'))
const RideTariffPage = lazy(() => import('@/features/ride/pages/TariffPage'))
const RideDriversPage = lazy(() => import('@/features/ride/pages/RideDriversPage'))
const RideDriverPage = lazy(() => import('@/features/ride/pages/RideDriverPage'))
const RidersPage = lazy(() => import('@/features/ride/pages/RidersPage'))
const RidePlacesPage = lazy(() => import('@/features/ride/pages/RidePlacesPage'))
const TagsPage = lazy(() => import('@/features/tags/pages/TagsPage'))
const ChecklistRunsPage = lazy(() => import('@/features/checklists/pages/ChecklistRunsPage'))
const ChecklistRunPage = lazy(() => import('@/features/checklists/pages/ChecklistRunPage'))
const ChecklistTemplatesPage = lazy(
  () => import('@/features/checklists/pages/ChecklistTemplatesPage'),
)
const LicenceAppReviewPage = lazy(() => import('@/features/licenceApps/pages/LicenceAppReviewPage'))
const DrivingCounterPage = lazy(() => import('@/features/driving/pages/DrivingCounterPage'))
const DrivingExamPage = lazy(() => import('@/features/driving/pages/DrivingExamPage'))
const GarageCounterPage = lazy(() => import('@/features/garage/pages/GarageCounterPage'))
const GarageSiteVisitPage = lazy(() => import('@/features/garage/pages/GarageSiteVisitPage'))
const ReportsPage = lazy(() => import('@/features/reports/pages/ReportsPage'))
const ReportBuilderPage = lazy(() => import('@/features/reports/pages/ReportBuilderPage'))
const RevenueByPayeePage = lazy(() => import('@/features/reports/pages/RevenueByPayeePage'))
const ManufacturerProductionPage = lazy(
  () => import('@/features/reports/pages/ManufacturerProductionPage'),
)
const FixedReportPage = lazy(() => import('@/features/reports/pages/FixedReportPage'))

const placeholderRoutes: RouteObject[] = ALL_MENU_ITEMS.filter(
  (i) => i.path !== '/' && !i.ready,
).map((i) => ({
  path: i.path.slice(1),
  element: (
    <RequirePermission perm={i.permission}>
      <PlaceholderPage titleKey={`nav:item.${i.key}`} phase={i.phase} />
    </RequirePermission>
  ),
  handle: { titleKey: `nav:item.${i.key}` },
}))

function guarded(
  path: string,
  perm: string | string[],
  element: ReactNode,
  titleKey: string,
): RouteObject {
  return {
    path,
    element: <RequirePermission perm={perm}>{element}</RequirePermission>,
    handle: { titleKey },
  }
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <OfficerLayout />,
    children: [
      {
        index: true,
        element: (
          <HomeGate>
            <DashboardPage />
          </HomeGate>
        ),
        handle: { titleKey: 'nav:item.dashboard' },
      },
      guarded('admin/audit', 'page.audit', <AuditLogPage />, 'nav:item.audit'),
      guarded('admin/sms-log', 'notification.sms_log_view', <SmsLogPage />, 'nav:item.smsLog'),
      guarded(
        'admin/assistant-questions',
        'assistant.view_log',
        <UnansweredPage />,
        'nav:item.assistantLog',
      ),
      guarded('users', 'page.users', <UsersPage />, 'nav:item.users'),
      guarded(
        'citizen-accounts',
        'page.citizen_accounts',
        <CitizenAccountsPage />,
        'nav:item.citizenAccounts',
      ),
      guarded(
        'citizen-accounts/:id',
        'page.citizen_accounts',
        <CitizenAccountPage />,
        'nav:item.citizenAccounts',
      ),
      guarded('users/new', 'user.manage', <UserCreatePage />, 'iam:users.new'),
      guarded('users/:id', 'page.users', <UserDetailPage />, 'nav:item.users'),
      {
        path: 'q/:token',
        element: <QrLandingPage />,
        handle: { titleKey: 'profiles:qr.notFound.title' },
      },
      guarded('profile', 'staff.edit_own_profile', <MyProfilePage />, 'iam:staff.myTitle'),
      guarded(
        'settings/signatory',
        'settings.signatory_manage',
        <SignatorySettingsPage />,
        'iam:signatory.title',
      ),
      guarded('roles', 'page.roles', <RolesPage />, 'nav:item.roles'),
      guarded('roles/new', 'role.manage', <RoleEditorPage />, 'iam:roles.new'),
      guarded('roles/:id', 'page.roles', <RoleEditorPage />, 'nav:item.roles'),
      guarded('map', 'page.map', <MapPage />, 'map:title'),
      guarded('zone-dashboard', 'page.zone_dashboard', <ZoneIndexPage />, 'dashboard:zone.index'),
      guarded('zones/:code', 'page.zone_dashboard', <ZoneDashboardPage />, 'dashboard:zone.index'),
      guarded('dashboard/list/:kpi', 'page.dashboard', <DrilldownListPage />, 'dashboard:title'),
      guarded('revenue', 'page.revenue', <RevenuePage />, 'finance:title'),
      guarded('payments', 'page.revenue', <PaymentsPage />, 'finance:payments.title'),
      guarded('refunds', 'page.revenue', <RefundsPage />, 'finance:refunds.title'),
      guarded(
        'chassis-review',
        'page.chassis_review',
        <ChassisReviewPage />,
        'manufacturer:review.title',
      ),
      guarded(
        'manufacturer/models',
        'page.manufacturer',
        <PortalGate>
          <ManufacturerModelsPage />
        </PortalGate>,
        'manufacturer:models.title',
      ),
      guarded(
        'manufacturer/applications/:id',
        'page.manufacturer',
        <PortalGate>
          <ManufacturerApplicationPage />
        </PortalGate>,
        'manufacturer:models.title',
      ),
      guarded(
        'manufacturer/chassis',
        'page.manufacturer',
        <PortalGate>
          <ManufacturerChassisPage />
        </PortalGate>,
        'manufacturer:chassis.title',
      ),
      guarded(
        'manufacturer/chips',
        'tags.install',
        <PortalGate>
          <ManufacturerChipsPage />
        </PortalGate>,
        'tags:portal.title',
      ),
      guarded(
        'manufacturer/import',
        'page.manufacturer',
        <PortalGate>
          <ManufacturerImportPage />
        </PortalGate>,
        'manufacturer:import.title',
      ),
      guarded(
        'reconciliation',
        'reconciliation.manage',
        <ReconciliationPage />,
        'finance:recon.title',
      ),
      guarded('counter-day', 'payment.record_counter', <CounterDayPage />, 'finance:day.title'),
      guarded(
        'payments/counter',
        'payment.record_counter',
        <CounterPaymentPage />,
        'finance:counter.title',
      ),
      guarded('mushak', 'finance.mushak_view', <MushakPage />, 'finance:mushak.title'),
      guarded('settings', SETTINGS_HUB, <SettingsHubPage />, 'nav:item.settings'),
      {
        path: 'notifications',
        element: <NotificationsPage portal="officer" />,
        handle: { titleKey: 'notify:title' },
      },
      guarded(
        'settings/notifications',
        ['notification.templates_manage', 'notification.log_view'],
        <NotificationSettingsPage />,
        'notify:settings.title',
      ),
      guarded(
        'settings/notifications/matrix',
        'notification.manage',
        <NotificationMatrixPage />,
        'notify:matrix.title',
      ),
      guarded('dev/sms-outbox', 'notification.log_view', <SmsOutboxPage />, 'notify:outbox.title'),
      guarded('settings/rules', 'page.settings', <RulesPage />, 'settings:rules.title'),
      guarded('settings/fees', 'page.settings', <FeesPage />, 'settings:fees.title'),
      guarded(
        'settings/offences',
        'settings.police.enforcement',
        <OffencesPage />,
        'settings:offences.title',
      ),
      guarded('settings/tax', 'page.settings', <TaxPage />, 'settings:tax.title'),
      guarded(
        'settings/number-format',
        'page.settings',
        <NumberFormatPage />,
        'settings:numberFormat.title',
      ),
      guarded('settings/plate', 'page.settings', <PlateSettingsPage />, 'settings:plate.title'),
      guarded('settings/card', 'page.settings', <CardSettingsPage />, 'settings:card.title'),
      guarded('settings/calendar', 'page.settings', <CalendarPage />, 'settings:calendar.title'),
      guarded(
        'settings/appearance',
        'appearance.manage',
        <AppearancePage />,
        'settings:appearance.title',
      ),
      guarded('settings/homepage', 'homepage.manage', <HomepageManagementPage />, 'homepage:title'),
      guarded('settings/geography', 'page.settings', <GeographyPage />, 'nav:item.geography'),
      guarded('settings/offices', 'page.settings', <OfficesPage />, 'nav:item.offices'),
      guarded('appeals', 'appeal.decide', <AppealsPage />, 'nav:item.appeals'),
      guarded('appeals/:id', 'appeal.decide', <AppealDecisionPage />, 'nav:item.appeals'),
      guarded('registrations', 'page.vehicles', <RegistrationsPage />, 'nav:item.registrations'),
      guarded('fitness', 'page.fitness', <FitnessPage />, 'nav:item.fitness'),
      guarded(
        'police/dashboard',
        'page.police_dashboard',
        <PoliceDashboardPage />,
        'nav:item.policeDashboard',
      ),
      guarded('police/map', 'page.police_dashboard', <PoliceMapPage />, 'nav:item.policeMap'),
      guarded(
        'police/bookings',
        'page.police_bookings',
        <BookingsPage />,
        'nav:item.policeBookings',
      ),
      guarded('police/slots', 'slot.manage', <SlotsPage />, 'nav:item.policeSlots'),
      guarded(
        'police/checklist',
        'settings.police.fitness',
        <ChecklistPage />,
        'nav:item.policeChecklist',
      ),
      guarded('police/setup', 'division.manage', <PoliceSetupPage />, 'nav:item.policeSetup'),
      guarded(
        'fitness/inspections/:id',
        'page.fitness',
        <InspectionPage />,
        'fitness:inspection.title',
      ),
      guarded('approvals', 'page.approvals', <InboxPage />, 'nav:item.approvals'),
      guarded('approvals/:id', 'page.approvals', <TaskReviewPage />, 'nav:item.approvals'),
      guarded('settings/policies', 'page.settings', <PolicyEditorPage />, 'approvals:policy.title'),
      guarded('owners', 'page.owners', <OwnersPage />, 'nav:item.owners'),
      guarded('drivers', 'page.drivers', <DriversPage />, 'nav:item.drivers'),
      guarded('owners/:id', 'page.owners', <OwnerProfilePage />, 'nav:item.owners'),
      guarded('drivers/:id', 'page.drivers', <DriverProfilePage />, 'nav:item.drivers'),
      // /persons/new before /persons/:id so "new" is never read as an id
      guarded('persons/new', 'person.create', <PersonCreatePage />, 'person:new.title'),
      guarded(
        'persons/:id',
        ['page.owners', 'page.drivers'],
        <PersonDetailPage />,
        'person:detail.title',
      ),
      guarded('persons/:id/edit', 'person.edit', <PersonEditPage />, 'person:detail.edit'),
      guarded('vehicles', 'page.vehicles', <VehiclesPage />, 'nav:item.vehicles'),
      // /vehicles/new before /vehicles/:id so "new" is never read as an id
      guarded('vehicles/new', 'vehicle.manage', <VehicleCreatePage />, 'fleet:form.newTitle'),
      guarded('vehicles/:id', 'page.vehicles', <VehicleProfilePage />, 'fleet:detail.title'),
      guarded('vehicles/:id/edit', 'vehicle.manage', <VehicleEditPage />, 'fleet:form.editTitle'),
      guarded('garages', 'page.garages', <GaragesPage />, 'nav:item.garages'),
      // X7.3: a garage is created only by a licence, so there is no "new garage" page
      guarded('garages/:id/edit', 'garage.manage', <GarageFormPage />, 'fleet:place.editTitle'),
      guarded(
        'charging-points',
        'page.garages',
        <ChargingPointsPage />,
        'fleet:garages.kinds.charging_point',
      ),
      guarded(
        'charging-points/new',
        'garage.manage',
        <ChargingPointFormPage />,
        'fleet:place.newTitle.charging_point',
      ),
      guarded(
        'charging-points/:id/edit',
        'garage.manage',
        <ChargingPointFormPage />,
        'fleet:place.editTitle',
      ),
      guarded(
        'parking-areas',
        'page.garages',
        <ParkingAreasPage />,
        'fleet:garages.kinds.parking_area',
      ),
      guarded(
        'parking-areas/new',
        'garage.manage',
        <ParkingAreaFormPage />,
        'fleet:place.newTitle.parking_area',
      ),
      guarded(
        'parking-areas/:id/edit',
        'garage.manage',
        <ParkingAreaFormPage />,
        'fleet:place.editTitle',
      ),
      guarded('settings/fleet', ['page.settings'], <FleetMastersPage />, 'fleet:masters.title'),
      guarded('settings/chassis', 'chassis.view', <ChassisListPage />, 'fleet:chassis.title'),
      guarded('settings/chassis/:id', 'chassis.view', <ChassisDetailPage />, 'fleet:chassis.title'),
      guarded('applications', 'page.applications', <ApplicationsPage />, 'nav:item.applications'),
      guarded(
        'applications/forms-outside-system',
        ['report.operations', 'form.mark_legacy_paid'],
        <FormsOutsideSystemPage />,
        'applications:outside.title',
      ),
      // drafts before :id so "drafts" is never read as an application id
      guarded(
        'applications/drafts/:id',
        ['application.create_counter', 'application.edit_draft'],
        <WizardPage />,
        'applications:list.new',
      ),
      guarded(
        'applications/drafts/:id/:step',
        ['application.create_counter', 'application.edit_draft'],
        <WizardPage />,
        'applications:list.new',
      ),
      guarded(
        'applications/:id',
        ['page.applications', 'application.view'],
        <ApplicationDetailPage />,
        'applications:detail.title',
      ),
      guarded(
        'applications/:id/submitted',
        ['application.create_counter', 'page.applications'],
        <SubmittedPage />,
        'applications:done.title',
      ),
      guarded(
        'applications/:id/acknowledgement',
        ['page.applications', 'application.view'],
        <AcknowledgementPage />,
        'applications:done.ack',
      ),
      guarded('login-events', 'audit.view', <LoginEventsPage />, 'nav:item.loginEvents'),
      guarded(
        'enforcement',
        ['case.manage', 'case.view'],
        <EnforcementPage />,
        'nav:item.enforcement',
      ),
      guarded('enforcement/new', 'violation.record', <FileCasePage />, 'nav:item.fileCase'),
      guarded(
        'enforcement/accidents',
        ['accident.record', 'accident.manage', 'case.view'],
        <AccidentsPage />,
        'nav:item.accidents',
      ),
      guarded(
        'enforcement/accidents/new',
        'accident.record',
        <AccidentFormPage />,
        'nav:item.accidents',
      ),
      guarded(
        'enforcement/accidents/:id',
        ['accident.record', 'accident.manage', 'case.view'],
        <AccidentDetailPage />,
        'nav:item.accidents',
      ),
      guarded(
        'enforcement/:id',
        ['case.manage', 'case.view'],
        <CaseDetailPage />,
        'nav:item.enforcement',
      ),
      // X3.5: a module's landing page (each figure and link has its own permission)
      { path: 'modules/:module', element: <ModuleLandingPage />, handle: {} },
      // X3.4: licence committees
      guarded('committee', 'page.committee', <CommitteeInboxPage />, 'nav:item.committeeInbox'),
      guarded(
        'committee/rounds/:id',
        ['page.committee', 'page.applications'],
        <CommitteeRoundPage />,
        'nav:item.committeeInbox',
      ),
      guarded('admin/committees', 'committee.manage', <CommitteesPage />, 'nav:item.committees'),
      // X5.1: the BUET-approved speedometer master
      guarded('speedometers', 'page.speedometers', <SpeedometersPage />, 'nav:item.speedometers'),
      // X13.1: the registry of smart plates and chassis chips
      guarded('tags', 'tags.view', <TagsPage />, 'nav:item.tags'),
      // RD1.1: DSCC Ride, the tariff and the places
      guarded(
        'ride/tariff',
        ['ride.view', 'ride.tariff.edit', 'ride.tariff.approve'],
        <RideTariffPage />,
        'nav:item.rideTariff',
      ),
      guarded(
        'ride/places',
        ['ride.view', 'settings.dscc.ride'],
        <RidePlacesPage />,
        'nav:item.ridePlaces',
      ),
      guarded(
        'ride/drivers',
        ['ride.view', 'ride.manage_drivers'],
        <RideDriversPage />,
        'nav:item.rideDrivers',
      ),
      guarded(
        'ride/drivers/:id',
        ['ride.view', 'ride.manage_drivers'],
        <RideDriverPage />,
        'nav:item.rideDrivers',
      ),
      guarded(
        'ride/riders',
        ['ride.view', 'ride.manage_riders'],
        <RidersPage />,
        'nav:item.rideRiders',
      ),
      // X13.4: what the UHF readers flagged, for the police
      guarded('watch', 'page.watch', <WatchPage />, 'nav:item.watch'),
      // X3.3: appointments and scored checklists
      guarded('appointments', 'page.appointments', <AppointmentsPage />, 'nav:item.appointments'),
      guarded(
        'appointment-places',
        'appointment.manage_places',
        <PlacesPage />,
        'nav:item.appointmentPlaces',
      ),
      guarded('checklists', 'page.checklists', <ChecklistRunsPage />, 'nav:item.checklists'),
      guarded(
        'checklists/runs/:id',
        ['page.checklists', 'checklist.fill'],
        <ChecklistRunPage />,
        'nav:item.checklists',
      ),
      guarded(
        'checklist-templates',
        'checklist.manage_templates',
        <ChecklistTemplatesPage />,
        'nav:item.checklistTemplates',
      ),
      guarded('licences', 'page.licences', <LicencesPage />, 'nav:item.licences'),
      // X4.1: case officers open a driving licence from its QR to file a case
      guarded(
        'licences/:id',
        ['page.licences', 'violation.record'],
        <LicenceProfilePage />,
        'nav:item.licences',
      ),
      guarded(
        'licence-applications/:id',
        ['page.applications', 'page.approvals'],
        <LicenceAppReviewPage />,
        'nav:item.applications',
      ),
      // X6.1: the counter entry of a driving licence (the learner permit)
      guarded(
        'driving/counter',
        'application.create_counter',
        <DrivingCounterPage />,
        'nav:item.drivingCounter',
      ),
      // X6.2: the driving exam — the examiner gives a time and records the result
      guarded('driving/exam', 'page.driving_exam', <DrivingExamPage />, 'nav:item.drivingExam'),
      // X7.1: the counter entry of a garage and charging point licence
      guarded(
        'garage/counter',
        'application.create_counter',
        <GarageCounterPage />,
        'nav:item.garageCounter',
      ),
      // X7.2: the garage inspector's list — the site visits to the premises
      guarded(
        'garage/site-visit',
        'page.garages',
        <GarageSiteVisitPage />,
        'nav:item.garageSiteVisit',
      ),
      guarded('reports', 'page.reports', <ReportsPage />, 'nav:item.reports'),
      guarded('reports/new', 'page.reports', <ReportBuilderPage newReport />, 'nav:item.reports'),
      // X8.1: one of the thirteen pre-built reports. The route is two segments deep, so it is
      // never swallowed by the one-segment `reports/:id` below.
      guarded('reports/fixed/:key', 'page.reports', <FixedReportPage />, 'nav:item.reports'),
      guarded('reports/:id/run', 'page.reports', <ReportBuilderPage />, 'nav:item.reports'),
      guarded('reports/:id', 'page.reports', <ReportBuilderPage />, 'nav:item.reports'),
      guarded(
        'reports/revenue-by-payee',
        'report.revenue',
        <RevenueByPayeePage />,
        'nav:item.reports',
      ),
      // X5.5: production against quota and the chassis ↔ registration list.
      // DSCC staff (`report.operations`) and a manufacturer (`page.manufacturer`, its own rows).
      guarded(
        'reports/manufacturer-production',
        ['report.operations', 'page.manufacturer'],
        <ManufacturerProductionPage />,
        'nav:item.manufacturerProduction',
      ),
      // Development-only demo of the FileUpload component (not built into production bundles' routes)
      ...(import.meta.env.DEV ? [{ path: 'dev/upload', element: <DevUploadPage /> }] : []),
      ...placeholderRoutes,
      { path: '403', element: <ForbiddenPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
