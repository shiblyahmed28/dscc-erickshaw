import type { LucideIcon } from 'lucide-react'
import {
  BadgeCheck,
  Banknote,
  Bike,
  Boxes,
  Building2,
  Calculator,
  CalendarCheck,
  CalendarClock,
  ClipboardCheck,
  ClipboardList,
  FileBarChart,
  FileCheck2,
  FileSearch,
  ListChecks,
  Gauge,
  Nfc,
  Gavel,
  History,
  IdCard,
  Inbox,
  KeyRound,
  LayoutDashboard,
  Map,
  MapPinned,
  MessageSquare,
  PackagePlus,
  Radar,
  Upload,
  Receipt,
  Scale,
  Settings,
  ShieldAlert,
  Undo2,
  UserSearch,
  UserSquare,
  Users,
  UsersRound,
  Vote,
  FilePlus,
  TriangleAlert,
  Wallet,
  Warehouse,
} from 'lucide-react'

/** The modules of the system (REVISION_X §4); the same codes as the backend's `core.modules`. */
export const MODULES = [
  'registration',
  'police_fitness',
  'enforcement',
  'manufacturer',
  'driving',
  'garage',
  'licensing',
  'ride',
  'finance',
  'reports',
  'administration',
] as const
export type ModuleCode = (typeof MODULES)[number]

/** The rights that change a master setting (REVISION_X §3). The module tabs of the hub hold only
 * what such a right allows, and "select all" on the Roles page leaves them out. */
export const SETTINGS_ANY = [
  'settings.dscc.registration',
  'settings.dscc.citizen',
  'settings.dscc.city',
  'settings.dscc.appearance',
  'settings.dscc.garage',
  'settings.dscc.licence',
  'settings.dscc.nid_limits',
  'settings.dscc.driving',
  'settings.dscc.chassis',
  'settings.dscc.refund',
  'settings.dscc.ride',
  'settings.police.fitness',
  'settings.police.countersign',
  'settings.police.assignment',
  'settings.police.enforcement',
  'settings.system',
  'settings.rules_manage',
  'settings.fees_manage',
  'settings.geo_manage',
  'settings.card_manage',
  'settings.plate_manage',
  'settings.number_format_manage',
  'settings.signatory_manage',
  'settings.policies_manage',
  'settings.fleet_masters_manage',
  'finance.tax_manage',
  'appearance.manage',
  'appearance.publish',
  'homepage.manage',
  'homepage.publish',
]

/** Is this a right that changes a master setting? Every `settings.*` code is one, even one this
 * list does not name yet, so "select all" can never grant it (X10.3 audit, X3.5). */
export const isSettingsRight = (code: string): boolean =>
  code.startsWith('settings.') || SETTINGS_ANY.includes(code)

/** Who may open the settings hub: who may change a setting, and who may read the settings pages
 * (`page.settings`, the auditor), who finds only those read-only cards there (audit X3). */
export const SETTINGS_HUB = ['page.settings', ...SETTINGS_ANY]

export interface MenuItem {
  /** i18n key under `nav:item.<key>`. */
  key: string
  /** Path relative to the officer app basename. */
  path: string
  icon: LucideIcon
  /** Permission code, or several of which any one is enough (docs/RBAC.md). */
  permission: string | string[]
  /** One of these is needed as well: the page only acts, so reading it is not enough. */
  alsoAny?: string[]
  /** Sub-phase in which the real page arrives (shown on the placeholder). */
  phase: string
  /** True once the real page exists (no placeholder route is generated). */
  ready?: boolean
  /** Only for users of this kind of organisation (a permission alone is not enough: an
   * administrator holds every permission, but the manufacturer portal is not theirs). */
  organisationKind?: 'MANUFACTURER'
  /** Never shown to users of this organisation, whatever they hold (ADR-X85). */
  hiddenFor?: 'MANUFACTURER'
  /** The module the item belongs to: its group's (the top items report on the city). */
  module: ModuleCode
}

export interface MenuGroup {
  /** i18n key under `nav:group.<key>` (the module code); null = ungrouped (top of the menu). */
  key: ModuleCode | null
  items: MenuItem[]
}

interface GroupDefinition {
  key: ModuleCode | null
  module: ModuleCode
  items: Omit<MenuItem, 'module'>[]
}

/** The menu by module (docs/UI_GUIDE.md §5, X3.5), filtered by permission when shown. */
const GROUPS: GroupDefinition[] = [
  {
    key: null,
    module: 'reports',
    items: [
      {
        key: 'dashboard',
        path: '/',
        icon: LayoutDashboard,
        permission: 'page.dashboard',
        hiddenFor: 'MANUFACTURER',
        phase: 'P5.2',
        ready: true,
      },
      {
        key: 'zoneDashboard',
        path: '/zone-dashboard',
        icon: Gauge,
        permission: 'page.zone_dashboard',
        phase: 'P5.2',
        ready: true,
      },
      {
        key: 'map',
        path: '/map',
        icon: Map,
        permission: 'page.map',
        phase: 'P5.3',
        ready: true,
      },
    ],
  },
  {
    key: 'registration',
    module: 'registration',
    items: [
      {
        key: 'applications',
        path: '/applications',
        icon: ClipboardList,
        permission: 'page.applications',
        phase: 'P3.1',
        ready: true,
      },
      {
        key: 'approvals',
        path: '/approvals',
        icon: Inbox,
        permission: 'page.approvals',
        phase: 'P3.2',
        ready: true,
      },
      {
        key: 'appeals',
        path: '/appeals',
        icon: Gavel,
        permission: 'appeal.decide',
        phase: 'P3.5',
        ready: true,
      },
      {
        key: 'vehicles',
        path: '/vehicles',
        icon: Bike,
        permission: 'page.vehicles',
        phase: 'P2.2',
        ready: true,
      },
      {
        key: 'registrations',
        path: '/registrations',
        icon: BadgeCheck,
        permission: 'page.vehicles',
        phase: 'P3.4',
        ready: true,
      },
      {
        key: 'owners',
        path: '/owners',
        icon: UserSquare,
        permission: 'page.owners',
        phase: 'P2.1',
        ready: true,
      },
      {
        key: 'drivers',
        path: '/drivers',
        icon: Users,
        permission: 'page.drivers',
        phase: 'P2.1',
        ready: true,
      },
    ],
  },
  {
    key: 'police_fitness',
    module: 'police_fitness',
    items: [
      {
        key: 'fitness',
        path: '/fitness',
        icon: CalendarCheck,
        permission: 'page.fitness',
        phase: 'P3.3',
        ready: true,
      },
      {
        key: 'policeDashboard',
        path: '/police/dashboard',
        icon: LayoutDashboard,
        permission: 'page.police_dashboard',
        phase: 'W6.3',
        ready: true,
      },
      {
        key: 'policeMap',
        path: '/police/map',
        icon: MapPinned,
        permission: 'page.police_dashboard',
        phase: 'W6.3',
        ready: true,
      },
      {
        key: 'policeBookings',
        path: '/police/bookings',
        icon: CalendarCheck,
        permission: 'page.police_bookings',
        phase: 'W6.1',
        ready: true,
      },
      {
        key: 'policeSlots',
        path: '/police/slots',
        icon: CalendarCheck,
        permission: 'slot.manage',
        phase: 'W6.1',
        ready: true,
      },
      {
        key: 'policeSetup',
        path: '/police/setup',
        icon: ShieldAlert,
        permission: 'division.manage',
        phase: 'W6.1',
        ready: true,
      },
      {
        key: 'policeChecklist',
        path: '/police/checklist',
        icon: ClipboardCheck,
        permission: 'settings.police.fitness',
        phase: 'W6.2',
        ready: true,
      },
    ],
  },
  {
    key: 'enforcement',
    module: 'enforcement',
    items: [
      {
        key: 'fileCase',
        path: '/enforcement/new',
        icon: FilePlus,
        permission: 'violation.record',
        phase: 'X4.1',
        ready: true,
      },
      {
        key: 'accidents',
        path: '/enforcement/accidents',
        icon: TriangleAlert,
        permission: ['accident.record', 'accident.manage', 'case.view'],
        phase: 'X4.2',
        ready: true,
      },
      {
        // X13.4: the vehicles and tags the UHF readers flagged
        key: 'watch',
        path: '/watch',
        icon: Radar,
        permission: 'page.watch',
        phase: 'X13.4',
        ready: true,
      },
      {
        key: 'enforcement',
        path: '/enforcement',
        icon: ShieldAlert,
        // the page lists cases, which only these two may read (audit X1)
        permission: ['case.manage', 'case.view'],
        phase: 'W10.1',
        ready: true,
      },
    ],
  },
  {
    key: 'manufacturer',
    module: 'manufacturer',
    items: [
      {
        key: 'speedometers',
        path: '/speedometers',
        icon: Gauge,
        permission: 'page.speedometers',
        phase: 'X5.1',
        ready: true,
      },
      {
        key: 'chassisReview',
        path: '/chassis-review',
        icon: ClipboardCheck,
        permission: 'page.chassis_review',
        alsoAny: ['chassis.verify', 'chassis.approve'],
        phase: 'W4.2',
        ready: true,
      },
      {
        key: 'modelsPortal',
        path: '/manufacturer/models',
        icon: Boxes,
        permission: 'page.manufacturer',
        phase: 'W4.1',
        ready: true,
        organisationKind: 'MANUFACTURER',
      },
      {
        key: 'chassisPortal',
        path: '/manufacturer/chassis',
        icon: PackagePlus,
        permission: 'page.manufacturer',
        phase: 'W4.1',
        ready: true,
        organisationKind: 'MANUFACTURER',
      },
      {
        key: 'chipsPortal',
        path: '/manufacturer/chips',
        icon: Nfc,
        permission: 'tags.install',
        phase: 'X13.2',
        ready: true,
        organisationKind: 'MANUFACTURER',
      },
      {
        key: 'importPortal',
        path: '/manufacturer/import',
        icon: Upload,
        permission: 'page.manufacturer',
        phase: 'W4.1',
        ready: true,
        organisationKind: 'MANUFACTURER',
      },
      {
        key: 'chassis',
        path: '/settings/chassis',
        icon: Boxes,
        permission: 'chassis.view',
        phase: 'R3.1',
        ready: true,
      },
    ],
  },
  {
    key: 'driving',
    module: 'driving',
    items: [
      {
        key: 'drivingCounter',
        path: '/driving/counter',
        icon: IdCard,
        permission: 'application.create_counter',
        phase: 'X6.1',
        ready: true,
      },
      {
        key: 'drivingExam',
        path: '/driving/exam',
        icon: ClipboardCheck,
        permission: 'page.driving_exam',
        phase: 'X6.2',
        ready: true,
      },
    ],
  },
  {
    key: 'garage',
    module: 'garage',
    items: [
      {
        key: 'garages',
        path: '/garages',
        icon: Warehouse,
        permission: 'page.garages',
        phase: 'P2.2',
        ready: true,
      },
      {
        // X7.1: the counter entry of a garage and charging point licence
        key: 'garageCounter',
        path: '/garage/counter',
        icon: IdCard,
        permission: 'application.create_counter',
        phase: 'X7.1',
        ready: true,
      },
      {
        // X7.2: the garage inspector's list — the site visits to the premises
        key: 'garageSiteVisit',
        path: '/garage/site-visit',
        icon: ClipboardCheck,
        permission: 'page.garages',
        phase: 'X7.2',
        ready: true,
      },
    ],
  },
  {
    key: 'licensing',
    module: 'licensing',
    items: [
      {
        key: 'licences',
        path: '/licences',
        icon: BadgeCheck,
        permission: 'page.licences',
        phase: 'X3.1',
        ready: true,
      },
      {
        key: 'appointments',
        path: '/appointments',
        icon: CalendarClock,
        permission: 'page.appointments',
        phase: 'X3.3',
        ready: true,
      },
      {
        key: 'appointmentPlaces',
        path: '/appointment-places',
        icon: MapPinned,
        permission: 'appointment.manage_places',
        phase: 'X3.3',
        ready: true,
      },
      {
        key: 'checklists',
        path: '/checklists',
        icon: ListChecks,
        permission: 'page.checklists',
        phase: 'X3.3',
        ready: true,
      },
      {
        key: 'checklistTemplates',
        path: '/checklist-templates',
        icon: FileCheck2,
        permission: 'checklist.manage_templates',
        phase: 'X3.3',
        ready: true,
      },
      {
        key: 'committeeInbox',
        path: '/committee',
        icon: Vote,
        permission: 'page.committee',
        phase: 'X3.4',
        ready: true,
      },
    ],
  },
  {
    // RD1.1: DSCC Ride (rideapp/docs/RIDE_SPEC.md §11.2); its other pages come with RD1.2 to RD1.5
    key: 'ride',
    module: 'ride',
    items: [
      {
        key: 'rideTariff',
        path: '/ride/tariff',
        icon: Banknote,
        permission: ['ride.view', 'ride.tariff.edit', 'ride.tariff.approve'],
        phase: 'RD1.1',
        ready: true,
      },
      {
        key: 'ridePlaces',
        path: '/ride/places',
        icon: MapPinned,
        permission: ['ride.view', 'settings.dscc.ride'],
        phase: 'RD1.1',
        ready: true,
      },
      {
        key: 'rideDrivers',
        path: '/ride/drivers',
        icon: IdCard,
        permission: ['ride.view', 'ride.manage_drivers'],
        phase: 'RD1.2',
        ready: true,
      },
      {
        key: 'rideRiders',
        path: '/ride/riders',
        icon: Users,
        permission: ['ride.view', 'ride.manage_riders'],
        phase: 'RD1.2',
        ready: true,
      },
    ],
  },
  {
    key: 'finance',
    module: 'finance',
    items: [
      {
        key: 'revenue',
        path: '/revenue',
        icon: Wallet,
        permission: 'page.revenue',
        phase: 'P4.1',
        ready: true,
      },
      {
        key: 'payments',
        path: '/payments',
        icon: Wallet,
        permission: 'page.revenue',
        phase: 'P4.2',
        ready: true,
      },
      {
        key: 'counterPayment',
        path: '/payments/counter',
        icon: Banknote,
        permission: 'payment.record_counter',
        phase: 'X2.3',
        ready: true,
      },
      {
        key: 'refunds',
        path: '/refunds',
        icon: Undo2,
        permission: 'page.revenue',
        phase: 'W3.2',
        ready: true,
      },
      {
        key: 'reconciliation',
        path: '/reconciliation',
        icon: Scale,
        permission: 'reconciliation.manage',
        phase: 'W3.2',
        ready: true,
      },
      {
        key: 'counterDay',
        path: '/counter-day',
        icon: Calculator,
        permission: 'payment.record_counter',
        phase: 'W3.2',
        ready: true,
      },
      {
        key: 'mushak',
        path: '/mushak',
        icon: Receipt,
        permission: 'finance.mushak_view',
        phase: 'R4.2',
        ready: true,
      },
    ],
  },
  {
    key: 'reports',
    module: 'reports',
    items: [
      {
        key: 'reports',
        path: '/reports',
        icon: FileBarChart,
        permission: 'page.reports',
        phase: 'W11.1',
        ready: true,
      },
      {
        key: 'manufacturerProduction',
        path: '/reports/manufacturer-production',
        icon: Boxes,
        // DSCC staff and a manufacturer (which sees only its own rows)
        permission: ['report.operations', 'page.manufacturer'],
        phase: 'X5.5',
        ready: true,
      },
    ],
  },
  {
    key: 'administration',
    module: 'administration',
    items: [
      {
        key: 'users',
        path: '/users',
        icon: Users,
        permission: 'page.users',
        phase: 'P1.2',
        ready: true,
      },
      {
        // X9.3: the accounts citizens made at /citizen/ (sign-up or counter)
        key: 'citizenAccounts',
        path: '/citizen-accounts',
        icon: UserSearch,
        permission: 'page.citizen_accounts',
        phase: 'X9.3',
        ready: true,
      },
      {
        key: 'roles',
        path: '/roles',
        icon: KeyRound,
        permission: 'page.roles',
        phase: 'P1.2',
        ready: true,
      },
      {
        key: 'committees',
        path: '/admin/committees',
        icon: UsersRound,
        permission: 'committee.manage',
        phase: 'X3.4',
        ready: true,
      },
      {
        key: 'geography',
        path: '/settings/geography',
        icon: MapPinned,
        permission: 'page.settings',
        phase: 'P1.3',
        ready: true,
      },
      {
        key: 'offices',
        path: '/settings/offices',
        icon: Building2,
        permission: 'page.settings',
        phase: 'P1.2',
        ready: true,
      },
      {
        key: 'settings',
        path: '/settings',
        icon: Settings,
        permission: SETTINGS_HUB,
        phase: 'P1.4',
        ready: true,
      },
      {
        key: 'audit',
        path: '/admin/audit',
        icon: FileSearch,
        permission: 'page.audit',
        phase: 'P1.1',
        ready: true,
      },
      {
        key: 'loginEvents',
        path: '/login-events',
        icon: History,
        permission: 'audit.view',
        phase: 'P1.2',
        ready: true,
      },
      {
        // X8.2: the SMS log — every text message the system sent or tried to send
        key: 'smsLog',
        path: '/admin/sms-log',
        icon: MessageSquare,
        permission: 'notification.sms_log_view',
        phase: 'X8.2',
        ready: true,
      },
      {
        // X13.1: smart plates and chassis chips: batches, tags, history
        key: 'tags',
        path: '/tags',
        icon: Nfc,
        permission: 'tags.view',
        phase: 'X13.1',
        ready: true,
      },
      {
        // X10.5: the questions the help assistant could not answer
        key: 'assistantLog',
        path: '/admin/assistant-questions',
        icon: MessageSquare,
        permission: 'assistant.view_log',
        phase: 'X10.5',
        ready: true,
      },
    ],
  },
]

export const OFFICER_MENU: MenuGroup[] = GROUPS.map(({ key, module, items }) => ({
  key,
  items: items.map((item) => ({ ...item, module })),
}))

export const ALL_MENU_ITEMS: MenuItem[] = OFFICER_MENU.flatMap((g) => g.items)
