// DOC1: the shot list of the technical proposal and the Bangla user manual. Data only: how each
// screen is reached is in screens.spec.ts (a plain URL here, or a step of the same id there).

export type Portal = 'public' | 'citizen' | 'officer' | 'documents' | 'mobile'
/** P = proposal, M = manual. */
export type Use = 'P' | 'M' | 'PM'

export interface Shot {
  id: string
  title_en: string
  title_bn: string
  portal: Portal
  /** Who is signed in: 'public', a citizen of context.json or a staff role of it. */
  role: string
  /** The path on its portal; `{a.b}` is filled from context.json. Absent: a step opens the page. */
  url?: string
  /** Full page (the screen is longer than the window). */
  full?: boolean
  /** Phone size, 390×844 at scale 2. */
  phone?: boolean
  /** Another signed-in person for one language (the stored messages keep their language). */
  roles?: Partial<Record<'en' | 'bn', string>>
  use: Use
  /** Why the shot is not taken (the feature does not exist). */
  skip?: string
  caption_en: string
  caption_bn: string
}

type Text = [en: string, bn: string]
function shot(
  id: string,
  portal: Portal,
  role: string,
  use: Use,
  [title_en, title_bn]: Text,
  [caption_en, caption_bn]: Text,
  extra: Partial<Pick<Shot, 'url' | 'full' | 'phone' | 'skip' | 'roles'>> = {},
): Shot {
  return { id, portal, role, use, title_en, title_bn, caption_en, caption_bn, ...extra }
}

export const SHOTS: Shot[] = [
  // ---------------------------------------------------------------- public and sign-in
  shot(
    'S-01',
    'public',
    'public',
    'PM',
    ['Public homepage', 'সর্বসাধারণের হোমপেজ'],
    [
      'The public front page where anyone finds the services, fees, notices and sign-in.',
      'যে কেউ এখান থেকে সেবা, ফি, নোটিশ ও লগইন খুঁজে পান।',
    ],
    { url: '/', full: true },
  ),
  shot(
    'S-02',
    'public',
    'public',
    'P',
    ['Homepage on a phone', 'ফোনে হোমপেজ'],
    ['The same public front page fitted to a phone screen.', 'ফোনের পর্দার মাপে সাজানো একই হোমপেজ।'],
    { url: '/', phone: true },
  ),
  shot(
    'S-03',
    'public',
    'public',
    'M',
    ['Choosing how to sign in', 'কীভাবে লগইন করবেন তা বাছাই'],
    [
      'The visitor chooses whether to sign in as a citizen or as an officer.',
      'নাগরিক না কর্মকর্তা হিসেবে লগইন করবেন তা এখানে বেছে নেওয়া হয়।',
    ],
    { url: '/pages/signin.html' },
  ),
  shot(
    'S-03b',
    'public',
    'public',
    'M',
    ['Citizen sign-in', 'নাগরিক লগইন'],
    [
      'The citizen signs in with a mobile number or e-mail and a password.',
      'নাগরিক মোবাইল নম্বর বা ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করেন।',
    ],
  ),
  shot(
    'S-04',
    'citizen',
    'public',
    'PM',
    ['Citizen sign-up', 'নাগরিক অ্যাকাউন্ট খোলা'],
    [
      'A new citizen opens an account and chooses to get the code by SMS or e-mail.',
      'নতুন নাগরিক অ্যাকাউন্ট খোলেন এবং কোডটি এসএমএস না ইমেইলে নেবেন তা বেছে নেন।',
    ],
    { url: '/citizen/register' },
  ),

  // ---------------------------------------------------------------- citizen
  shot(
    'S-05',
    'citizen',
    'main',
    'PM',
    ['Citizen home', 'নাগরিকের হোম'],
    [
      'The citizen sees what to do next on each application.',
      'প্রতিটি আবেদনে এরপর কী করতে হবে, নাগরিক তা এখানে দেখেন।',
    ],
    { url: '/citizen/home' },
  ),
  shot(
    'S-06',
    'citizen',
    'profile',
    'PM',
    ['Owner details with the verified NID', 'যাচাই করা এনআইডিসহ মালিকের তথ্য'],
    [
      'The e-rickshaw owner’s details, linked to a National ID that has been verified.',
      'যাচাই করা জাতীয় পরিচয়পত্রের সঙ্গে যুক্ত ই-রিকশা মালিকের তথ্য।',
    ],
    { url: '/citizen/profile' },
  ),
  shot(
    'S-07',
    'citizen',
    'limit',
    'PM',
    ['Refusal at the per-NID limit', 'এনআইডি-প্রতি সীমায় প্রত্যাখ্যান'],
    [
      'With the limit set to refuse, an application beyond what one National ID may hold is turned down without showing any record (by default it is accepted and flagged for the officer).',
      'সীমাটি “প্রত্যাখ্যান” হিসেবে ঠিক করা থাকলে একটি এনআইডির অতিরিক্ত আবেদন কোনো তথ্য না দেখিয়ে ফিরিয়ে দেওয়া হয় (সাধারণ অবস্থায় আবেদন গ্রহণ করে কর্মকর্তার জন্য চিহ্নিত করা হয়)।',
    ],
  ),
  shot(
    'S-08',
    'citizen',
    'documents',
    'M',
    ['Uploading documents', 'নথি আপলোড'],
    [
      'The applicant uploads the NID copy, photographs and signature.',
      'আবেদনকারী এনআইডির কপি, ছবি ও স্বাক্ষর আপলোড করেন।',
    ],
    { url: '/citizen/apply/{apps.documentsDraft}/documents' },
  ),
  shot(
    'S-09',
    'citizen',
    'tracker',
    'PM',
    ['Application tracking', 'আবেদনের অগ্রগতি'],
    [
      'The application page shows each stage and where the application is now.',
      'আবেদনের পাতায় প্রতিটি ধাপ এবং আবেদনটি এখন কোথায় আছে তা দেখা যায়।',
    ],
    { url: '/citizen/applications/{apps.verification}', full: true },
  ),
  shot(
    'S-10',
    'citizen',
    'booking',
    'M',
    ['Booking the inspection', 'পরিদর্শনের সময় নেওয়া'],
    [
      'After the fitness fee the applicant chooses a time for the police inspection.',
      'ফিটনেস ফি দেওয়ার পর আবেদনকারী পুলিশ পরিদর্শনের সময় বেছে নেন।',
    ],
    { url: '/citizen/applications/{apps.booking}', full: true },
  ),
  shot(
    'S-11',
    'citizen',
    'main',
    'PM',
    ['Paying a due', 'বকেয়া পরিশোধ'],
    [
      'The citizen sees the amount due and pays it (shown with the test payment gateway).',
      'নাগরিক বকেয়ার অঙ্ক দেখে পরিশোধ করেন (পরীক্ষামূলক পেমেন্ট গেটওয়েতে দেখানো)।',
    ],
  ),
  shot(
    'S-12',
    'citizen',
    'main',
    'PM',
    ['Notifications', 'বিজ্ঞপ্তি'],
    [
      'Every message sent to the citizen about applications and payments, in one list.',
      'আবেদন ও পরিশোধ নিয়ে নাগরিককে পাঠানো সব বার্তা এক তালিকায়।',
    ],
    { url: '/citizen/notifications', roles: { en: 'booking' } },
  ),
  shot(
    'S-13',
    'citizen',
    'main',
    'PM',
    ['Help assistant', 'সহায়তা সহকারী'],
    [
      'The assistant answers about the citizen’s own status and refuses to show another person’s data.',
      'সহকারী নাগরিকের নিজের অবস্থা জানায় এবং অন্যের তথ্য দেখাতে অস্বীকার করে।',
    ],
  ),

  // ---------------------------------------------------------------- counter and officers
  shot(
    'S-14',
    'officer',
    'dscc_admin',
    'PM',
    ['Officer dashboard', 'কর্মকর্তার ড্যাশবোর্ড'],
    [
      'The city-wide figures of registrations, applications, revenue and cases.',
      'নিবন্ধন, আবেদন, রাজস্ব ও মামলার নগরব্যাপী হিসাব।',
    ],
    { url: '/officer/', full: true },
  ),
  shot(
    'S-15',
    'officer',
    'dscc_admin',
    'PM',
    ['Map view', 'মানচিত্র'],
    [
      'Zones, garages and registered e-rickshaws on one map.',
      'এক মানচিত্রে অঞ্চল, গ্যারেজ ও নিবন্ধিত ই-রিকশা।',
    ],
    { url: '/officer/map' },
  ),
  shot(
    'S-16',
    'officer',
    'data_entry_operator',
    'PM',
    ['Counter application: NID lookup', 'কাউন্টার আবেদন: এনআইডি খোঁজা'],
    [
      'The counter operator starts with the owner’s National ID, so a known person is not entered twice.',
      'কাউন্টার অপারেটর মালিকের এনআইডি দিয়ে শুরু করেন, তাই পরিচিত ব্যক্তি দুবার লেখা হয় না।',
    ],
  ),
  shot(
    'S-17',
    'officer',
    'collection_desk',
    'PM',
    ['Recording a payment at the counter', 'কাউন্টারে পরিশোধ নথিভুক্ত করা'],
    [
      'The counter records a payment against the invoice of an application.',
      'কাউন্টারে আবেদনের চালানের বিপরীতে পরিশোধ নথিভুক্ত করা হয়।',
    ],
  ),
  shot(
    'S-17b',
    'officer',
    'collection_desk',
    'PM',
    ['Money receipt', 'অর্থ রসিদ'],
    [
      'The money receipt of a recorded payment, ready to print.',
      'নথিভুক্ত পরিশোধের অর্থ রসিদ, ছাপার জন্য প্রস্তুত।',
    ],
  ),
  shot(
    'S-18',
    'officer',
    'officer',
    'M',
    ['DSCC verification', 'ডিএসসিসি যাচাই'],
    [
      'The officer checks the application and documents before it goes on.',
      'আবেদন এগোনোর আগে কর্মকর্তা আবেদন ও নথি যাচাই করেন।',
    ],
    { full: true },
  ),
  shot(
    'S-19',
    'officer',
    'police_inspector',
    'PM',
    ['Fitness inspection checklist', 'ফিটনেস পরিদর্শন চেকলিস্ট'],
    [
      'The police inspector records each item of the inspection.',
      'পুলিশ পরিদর্শক পরিদর্শনের প্রতিটি বিষয় লিপিবদ্ধ করেন।',
    ],
    { url: '/officer/fitness/inspections/{inspection}', full: true },
  ),
  shot(
    'S-20',
    'officer',
    'police_countersigner',
    'M',
    ['Police countersign', 'পুলিশের প্রতিস্বাক্ষর'],
    [
      'Passed inspections wait here for the police countersign.',
      'উত্তীর্ণ পরিদর্শনগুলো পুলিশের প্রতিস্বাক্ষরের জন্য এখানে অপেক্ষা করে।',
    ],
    { url: '/officer/fitness' },
  ),
  shot(
    'S-21',
    'officer',
    'officer',
    'M',
    ['Approvals queue', 'অনুমোদনের সারি'],
    [
      'The officer’s own list of applications waiting for a decision.',
      'সিদ্ধান্তের অপেক্ষায় থাকা আবেদনের কর্মকর্তার নিজস্ব তালিকা।',
    ],
    { url: '/officer/approvals' },
  ),
  shot(
    'S-22',
    'officer',
    'dscc_admin',
    'PM',
    ['Vehicle profile with QR', 'কিউআরসহ যানের প্রোফাইল'],
    [
      'Everything about one e-rickshaw: owner, driver, fitness, cases and its QR code.',
      'একটি ই-রিকশার সব তথ্য: মালিক, চালক, ফিটনেস, মামলা ও কিউআর কোড।',
    ],
    { url: '/officer/vehicles/{vehicle}', full: true },
  ),
  shot(
    'S-23',
    'officer',
    'case_officer',
    'PM',
    ['Case from a QR scan', 'কিউআর স্ক্যান থেকে মামলা'],
    [
      'A case filed after scanning the plate’s QR code, with the fine to be paid.',
      'প্লেটের কিউআর কোড স্ক্যান করে দায়ের করা মামলা, পরিশোধযোগ্য জরিমানাসহ।',
    ],
    { full: true },
  ),
  shot(
    'S-24',
    'officer',
    'case_officer',
    'M',
    ['Cases list', 'মামলার তালিকা'],
    ['All traffic cases with their status and fines.', 'অবস্থা ও জরিমানাসহ সব ট্রাফিক মামলা।'],
    { url: '/officer/enforcement' },
  ),

  // ---------------------------------------------------------------- manufacturer, quota, licences
  shot(
    'S-25',
    'officer',
    'manufacturer',
    'PM',
    ['Manufacturer models and model licence', 'প্রস্তুতকারকের মডেল ও মডেল লাইসেন্স'],
    [
      'The manufacturer sees its approved models and their licences.',
      'প্রস্তুতকারক তাদের অনুমোদিত মডেল ও লাইসেন্স দেখেন।',
    ],
    { url: '/officer/manufacturer/models', full: true },
  ),
  shot(
    'S-26',
    'officer',
    'manufacturer',
    'PM',
    ['Chassis entry within the quota', 'কোটার মধ্যে চ্যাসিস এন্ট্রি'],
    [
      'The manufacturer’s chassis list; new numbers are entered here, each taking one place of the model’s quota.',
      'নির্মাতার চেসিস তালিকা; নতুন নম্বর এখানে তোলা হয় এবং প্রতিটি মডেলের কোটার একটি স্থান নেয়।',
    ],
    { url: '/officer/manufacturer/chassis' },
  ),
  shot(
    'S-27',
    'officer',
    'committee_member',
    'M',
    ['Committee vote', 'কমিটির ভোট'],
    [
      'A committee member votes on a manufacturer’s licence application.',
      'কমিটির সদস্য প্রস্তুতকারকের লাইসেন্স আবেদনে ভোট দেন।',
    ],
    { url: '/officer/committee/rounds/{round}', full: true },
  ),
  shot(
    'S-28',
    'officer',
    'dl_examiner',
    'PM',
    ['Driving licence exam scores', 'ড্রাইভিং লাইসেন্স পরীক্ষার নম্বর'],
    [
      'The examiner records the written, oral and practical marks of a learner.',
      'পরীক্ষক শিক্ষানবিশের লিখিত, মৌখিক ও ব্যবহারিক নম্বর লিপিবদ্ধ করেন।',
    ],
    { url: '/officer/checklists/runs/{examRun}', full: true },
  ),
  shot(
    'S-29',
    'officer',
    'garage_inspector',
    'M',
    ['Garage licence site visit', 'গ্যারেজ লাইসেন্সের সরেজমিন পরিদর্শন'],
    [
      'The inspector records the site visit of a garage or charging point.',
      'পরিদর্শক গ্যারেজ বা চার্জিং পয়েন্টের সরেজমিন পরিদর্শন লিপিবদ্ধ করেন।',
    ],
    { url: '/officer/checklists/runs/{checklistRun}', full: true },
  ),

  // ---------------------------------------------------------------- reports and administration
  shot(
    'S-30',
    'officer',
    'dscc_admin',
    'PM',
    ['Reports', 'প্রতিবেদন'],
    [
      'The list of reports an officer may open and export.',
      'কর্মকর্তা যে প্রতিবেদনগুলো খুলতে ও রপ্তানি করতে পারেন তার তালিকা।',
    ],
    { url: '/officer/reports', full: true },
  ),
  shot(
    'S-31',
    'officer',
    'dscc_admin',
    'P',
    ['Zone revenue and charts', 'অঞ্চলের রাজস্ব ও চার্ট'],
    [
      'One zone’s fee collection as a chart, beside its application pipeline and registrations.',
      'একটি অঞ্চলের ফি আদায় চার্টে, পাশে আবেদনের ধাপ ও নিবন্ধনের চিত্র।',
    ],
    { url: '/officer/zones/{zoneCode}', full: true },
  ),
  shot(
    'S-32',
    'officer',
    'dscc_admin',
    'PM',
    ['Roles and permissions', 'ভূমিকা ও অনুমতি'],
    [
      'An administrator builds a role: which pages and actions it has and in which zones.',
      'প্রশাসক একটি ভূমিকা তৈরি করেন: কোন পাতা ও কাজ, এবং কোন অঞ্চলে।',
    ],
    { url: '/officer/roles/{role}', full: true },
  ),
  shot(
    'S-33',
    'officer',
    'limited',
    'PM',
    ['Menu of a limited role', 'সীমিত ভূমিকার মেনু'],
    [
      'An officer with a limited role sees only the pages that role allows.',
      'সীমিত ভূমিকার কর্মকর্তা শুধু সেই ভূমিকায় অনুমোদিত পাতাগুলো দেখেন।',
    ],
    { url: '/officer/applications' },
  ),
  shot(
    'S-34',
    'officer',
    'dscc_admin',
    'PM',
    ['Audit log', 'অডিট লগ'],
    [
      'Every change is recorded with who made it, when and what changed.',
      'কে, কখন, কী পরিবর্তন করেছেন তা প্রতিটি ক্ষেত্রে লিপিবদ্ধ থাকে।',
    ],
    { url: '/officer/audit' },
  ),
  shot(
    'S-35',
    'officer',
    'dscc_admin',
    'M',
    ['SMS log', 'এসএমএস লগ'],
    [
      'The text messages the system has sent and their delivery status.',
      'সিস্টেম থেকে পাঠানো এসএমএস ও সেগুলোর অবস্থা।',
    ],
  ),
  shot(
    'S-36',
    'officer',
    'dscc_admin',
    'M',
    ['Master settings', 'মাস্টার সেটিংস'],
    [
      'Fees, limits and deadlines are changed here by an administrator, not in the program.',
      'ফি, সীমা ও সময়সীমা প্রোগ্রামে নয়, প্রশাসক এখান থেকে পরিবর্তন করেন।',
    ],
    { url: '/officer/settings' },
  ),

  // ---------------------------------------------------------------- not built yet
  shot(
    'S-37',
    'officer',
    'dscc_admin',
    'PM',
    ['RFID / NFC plate register', 'আরএফআইডি / এনএফসি প্লেট রেজিস্টার'],
    ['', ''],
    {
      skip: 'not built (X13)',
    },
  ),
  shot(
    'S-38',
    'officer',
    'police_inspector',
    'PM',
    ['Chassis chip check at inspection', 'পরিদর্শনে চ্যাসিস চিপ যাচাই'],
    ['', ''],
    {
      skip: 'not built (X13)',
    },
  ),
  shot(
    'S-39',
    'officer',
    'officer',
    'P',
    ['Officer AI assistant', 'কর্মকর্তার এআই সহকারী'],
    ['', ''],
    {
      skip: 'not built (X15)',
    },
  ),
  shot(
    'S-40',
    'officer',
    'dscc_admin',
    'P',
    ['UI style switch (classic, nothi, poth)', 'ইউআই স্টাইল বদল'],
    ['', ''],
    {
      skip: 'not built (X12)',
    },
  ),

  // ---------------------------------------------------------------- generated documents (page 1)
  shot(
    'D-01',
    'documents',
    'dscc_admin',
    'PM',
    ['Registration card with QR', 'কিউআরসহ নিবন্ধন কার্ড'],
    [
      'The registration card printed for the owner, with its QR code.',
      'মালিকের জন্য ছাপা নিবন্ধন কার্ড, কিউআর কোডসহ।',
    ],
  ),
  shot(
    'D-02',
    'documents',
    'dscc_admin',
    'PM',
    ['Blue Book, page 1', 'ব্লু বুক, প্রথম পাতা'],
    ['The first page of the e-rickshaw’s Blue Book.', 'ই-রিকশার ব্লু বুকের প্রথম পাতা।'],
  ),
  shot(
    'D-03',
    'documents',
    'dscc_admin',
    'P',
    ['Number plate (Form-3)', 'নম্বর প্লেট (ফরম-৩)'],
    [
      'The number plate form with the registration number and QR code.',
      'নিবন্ধন নম্বর ও কিউআর কোডসহ নম্বর প্লেট ফরম।',
    ],
  ),
  shot(
    'D-04',
    'documents',
    'dscc_admin',
    'PM',
    ['Money receipt', 'অর্থ রসিদ'],
    ['The receipt given for a payment.', 'পরিশোধের বিপরীতে দেওয়া রসিদ।'],
  ),
  shot(
    'D-05',
    'documents',
    'dscc_admin',
    'P',
    ['Driving licence', 'ড্রাইভিং লাইসেন্স'],
    ['The e-rickshaw driving licence.', 'ই-রিকশা চালানোর লাইসেন্স।'],
  ),
  shot(
    'D-06',
    'documents',
    'dscc_admin',
    'M',
    ['Inspection checklist', 'পরিদর্শন চেকলিস্ট'],
    ['The signed checklist of a garage site visit.', 'গ্যারেজ সরেজমিন পরিদর্শনের স্বাক্ষরিত চেকলিস্ট।'],
  ),

  // ---------------------------------------------------------------- mobile app (mobile_shots.sh)
  shot(
    'A-01',
    'mobile',
    'officer',
    'PM',
    ['Officer app sign-in', 'কর্মকর্তা অ্যাপে লগইন'],
    ['The first screen of the officer’s mobile app.', 'কর্মকর্তার মোবাইল অ্যাপের প্রথম পর্দা।'],
  ),
  shot(
    'A-02',
    'mobile',
    'officer',
    'PM',
    ['Scan screen', 'স্ক্যান পর্দা'],
    [
      'The officer scans the QR code on a plate or card.',
      'কর্মকর্তা প্লেট বা কার্ডের কিউআর কোড স্ক্যান করেন।',
    ],
  ),
  shot(
    'A-03',
    'mobile',
    'officer',
    'PM',
    ['Scan result: vehicle and owner', 'স্ক্যানের ফল: যান ও মালিক'],
    ['The vehicle and owner found by the scanned code.', 'স্ক্যান করা কোড থেকে পাওয়া যান ও মালিক।'],
  ),
  shot(
    'A-04',
    'mobile',
    'officer',
    'PM',
    ['Filing a case', 'মামলা দেওয়া'],
    ['The officer files a traffic case from the phone.', 'কর্মকর্তা ফোন থেকেই ট্রাফিক মামলা দেন।'],
  ),
  ...(
    [
      ['A-05', 'Citizen app: home', 'নাগরিক অ্যাপ: হোম'],
      ['A-06', 'Citizen app: application status', 'নাগরিক অ্যাপ: আবেদনের অবস্থা'],
      ['A-07', 'Citizen app: dues', 'নাগরিক অ্যাপ: বকেয়া'],
      ['A-08', 'Citizen app: notifications', 'নাগরিক অ্যাপ: বিজ্ঞপ্তি'],
    ] as const
  ).map(([id, en, bn]) =>
    shot(id, 'mobile', 'citizen', 'PM', [en, bn], ['', ''], {
      skip: 'not built: the citizen app has sign-in only (mobile M3)',
    }),
  ),
]
