"""Bilingual messages for the error envelope (API.md §1): code -> (bn, en)."""

from .i18n import bn_digits

MESSAGES: dict[str, tuple[str, str]] = {
    # M1.2: the officer app's QR scan
    "BAD_QR": ("এটি এই সিস্টেমের কিউআর কোড নয়।", "This is not a QR code of this system."),
    "UNKNOWN_QR": ("এই কিউআর কোডটি পাওয়া যায়নি।", "This QR code was not found."),
    "REVOKED_QR": ("এই কিউআর কোডটি বাতিল করা হয়েছে।", "This QR code has been revoked."),
    "validation": ("প্রদত্ত তথ্য সঠিক নয়।", "The submitted data is invalid."),
    "not_authenticated": ("অনুগ্রহ করে লগইন করুন।", "Authentication is required."),
    "authentication_failed": ("লগইন তথ্য সঠিক নয়।", "Authentication failed."),
    "permission_denied": ("এই কাজের অনুমতি আপনার নেই।", "You do not have permission to do this."),
    "account_not_provisioned": (
        "আপনার অ্যাকাউন্টটি এই সিস্টেমে চালু করা হয়নি। প্রশাসকের সাথে যোগাযোগ করুন।",
        "Your account has not been set up in this system. Contact an administrator.",
    ),
    "account_disabled": (
        "আপনার অ্যাকাউন্টটি বন্ধ আছে। প্রশাসকের সাথে যোগাযোগ করুন।",
        "Your account is disabled. Contact an administrator.",
    ),
    "account_type_mismatch": (
        "এই অ্যাকাউন্ট দিয়ে এই পোর্টালে প্রবেশ করা যাবে না।",
        "This account cannot be used for this portal.",
    ),
    "WRONG_APP_ROLE": (
        "অ্যাপে ভুল ধরন বাছাই করা হয়েছে। নাগরিক বা কর্মকর্তা সঠিকভাবে বেছে আবার লগইন করুন।",
        "The wrong role was chosen in the app. Choose citizen or officer and sign in again.",
    ),
    "service_unavailable": (
        "সেবাটি সাময়িকভাবে পাওয়া যাচ্ছে না। কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        "The service is temporarily unavailable. Please try again shortly.",
    ),
    "not_found": ("অনুসন্ধানকৃত তথ্য পাওয়া যায়নি।", "The requested resource was not found."),
    "method_not_allowed": ("এই পদ্ধতি অনুমোদিত নয়।", "Method not allowed."),
    "throttled": (
        "অনেক বেশি অনুরোধ। কিছুক্ষণ পরে চেষ্টা করুন।",
        "Too many requests. Please try again later.",
    ),
    "RULE_NOT_CONFIGURED": (
        "এই নিয়মটি সিস্টেমে নির্ধারণ করা নেই।",
        "The rule {code} is not configured for {on}.",
    ),
    "RULE_UNKNOWN": (
        "এই কোডের কোনো নিয়ম সংজ্ঞায়িত নেই।",
        "There is no rule definition for the code {code}.",
    ),
    "RULE_INVALID": (
        "নিয়মের মান সঠিক নয়।",
        "The value is not valid for the rule {code}.",
    ),
    "RULE_PERIOD_OVERLAP": (
        "এই নিয়মের কার্যকর সময়কাল অন্য সংস্করণের সাথে মিলে যাচ্ছে।",
        "The effective period overlaps another version of the rule {code}.",
    ),
    "FILE_TYPE_NOT_ALLOWED": (
        "এই ধরনের ফাইল গ্রহণযোগ্য নয়।",
        "This file type is not allowed.",
    ),
    "FILE_TOO_LARGE": (
        "ফাইলটি অনেক বড়। সর্বোচ্চ {max_mb} এমবি।",
        "The file is too large. Maximum {max_mb} MB.",
    ),
    "FILE_EMPTY": ("ফাইলটি খালি।", "The file is empty."),
    "SEQUENCE_ERROR": (
        "নম্বর তৈরি করা যায়নি। আবার চেষ্টা করুন।",
        "Could not generate a number. Please try again.",
    ),
    "USER_EMAIL_EXISTS": (
        "এই ইমেইল ঠিকানায় ইতিমধ্যে একটি অ্যাকাউন্ট আছে।",
        "An account with this email address already exists.",
    ),
    "USER_NOT_STAFF": (
        "এই ব্যবহারকারী কর্মকর্তা অ্যাকাউন্ট নন।",
        "This user is not a staff account.",
    ),
    "SCOPE_INVALID": (
        "পরিসর সঠিক নয়: সব হলে কোনো আইডি দেওয়া যাবে না, অন্যথায় অন্তত একটি আইডি দিন।",
        "Invalid scope: give no ids for ALL, otherwise at least one id.",
    ),
    "SCOPE_CEILING": (
        "আপনার নিজের পরিসরের বাইরের অঞ্চল বা অফিস দেওয়া যাবে না।",
        "You cannot give zones or offices outside your own scope.",
    ),
    "SUPER_ADMIN_ACCOUNT": (
        "সুপার অ্যাডমিনের অ্যাকাউন্টে শুধু সুপার অ্যাডমিন পরিবর্তন করতে পারেন।",
        "Only a super administrator can change a super administrator's account.",
    ),
    "SETTING_UNKNOWN": ("এই সেটিং নেই।", "There is no such setting."),
    "SETTING_INVALID": (
        "সেটিংয়ের মান সঠিক নয় ({key})।",
        "The value of the setting {key} is not valid: expected {why}.",
    ),
    "HOMEPAGE_INVALID": (
        "হোমপেজের মান সঠিক নয় ({name}): {why}",
        "The homepage value {name} is not valid: {why}",
    ),
    "HOMEPAGE_SLUG_TAKEN": (
        "এই ঠিকানা ({slug}) অন্য পাতা ব্যবহার করছে।",
        "The address {slug} is already used by another page.",
    ),
    "HOMEPAGE_NOTHING_TO_PUBLISH": (
        "প্রকাশ করার মতো কোনো পরিবর্তন নেই।",
        "There are no changes to publish.",
    ),
    "HOMEPAGE_VERSION_UNKNOWN": (
        "সংস্করণ {version} পাওয়া যায়নি।",
        "Version {version} was not found.",
    ),
    "HOMEPAGE_MEDIA_INVALID": (
        "ফাইলটি নেওয়া যাবে না: {why}",
        "The file cannot be used: {why}",
    ),
    "HOMEPAGE_MEDIA_IN_USE": (
        "এই ছবি বা ফাইল এখনও ব্যবহার হচ্ছে, তাই সরানো যাবে না।",
        "This image or file is still in use, so it cannot be removed.",
    ),
    "HOMEPAGE_PREVIEW_EXPIRED": (
        "প্রিভিউ লিংকের মেয়াদ শেষ; আবার প্রিভিউ খুলুন।",
        "The preview link has expired; open the preview again.",
    ),
    "THEME_INVALID": (
        "চেহারার মান সঠিক নয় ({name}): {why} হতে হবে।",
        "The look setting {name} is not valid: expected {why}.",
    ),
    "THEME_CONTRAST": (
        "{count}টি রঙের জোড়ায় লেখা পড়া যায় না, তাই প্রকাশ করা যাবে না।",
        "{count} colour pair(s) are not readable enough, so this cannot be published.",
    ),
    "THEME_NO_DRAFT": (
        "প্রকাশ করার মতো কোনো খসড়া নেই; আগে খসড়া রাখুন।",
        "There is no draft to publish; save a draft first.",
    ),
    "THEME_VERSION_UNKNOWN": (
        "সংস্করণ {version} পাওয়া যায়নি।",
        "Version {version} was not found.",
    ),
    "UI_STYLE_DEFAULT_NOT_ENABLED": (
        "ডিফল্ট চেহারাটি চালু চেহারার তালিকায় থাকতে হবে।",
        "The default look must be one of the styles on offer.",
    ),
    "UI_STYLE_NOT_AVAILABLE": (
        "এই চেহারা এখন বেছে নেওয়া যাচ্ছে না।",
        "This look cannot be chosen at the moment.",
    ),
    "CITY_LOGO_INVALID": (
        "লোগো হিসেবে একটি ছবি (PNG, JPEG বা WebP, সর্বোচ্চ ২ এমবি) আপলোড করতে হবে।",
        "The logo must be an uploaded image (PNG, JPEG or WebP, at most 2 MB).",
    ),
    "SETTING_MANAGED": (
        "এই সেটিং নিজস্ব পাতা থেকে বদলাতে হয়।",
        "This setting is changed from its own page ({editor}).",
    ),
    "SETTING_DATE_INVALID": (
        "কার্যকরের তারিখ আজ বা তার পরের হতে হবে।",
        "The effective date must be today or later.",
    ),
    "VALIDITY_INVALID": (
        "মেয়াদের শেষ তারিখ শুরুর তারিখের আগে হতে পারে না।",
        "The end date cannot be before the start date.",
    ),
    "ROLE_NOT_FOUND": ("রোলটি পাওয়া যায়নি বা নিষ্ক্রিয়।", "The role was not found or is inactive."),
    "ROLE_CODE_INVALID": (
        "রোল কোডে শুধু ছোট ইংরেজি অক্ষর, সংখ্যা ও আন্ডারস্কোর থাকবে (৩ থেকে ৫০ অক্ষর)।",
        "The role code may only contain lowercase letters, digits and underscores "
        "(3 to 50 characters).",
    ),
    "ROLE_CODE_EXISTS": ("এই কোডের একটি রোল আছে।", "A role with this code already exists."),
    "ROLE_IN_USE": (
        "রোলটি কাউকে দেওয়া হয়েছে, তাই মোছা যাবে না।",
        "The role has been assigned to users and cannot be deleted.",
    ),
    "ROLE_HAS_WORK": (
        "একটি চালু অনুমোদন-ধাপ বা খোলা কাজ এই রোলের অপেক্ষায় আছে। আগে সেটি অন্য রোলকে দিন।",
        "An approval step in use or an open task waits for this role. Give it to another role "
        "first.",
    ),
    "ROLE_RETIRED": (
        "এই রোলটি অন্য রোলের সাথে একীভূত হয়েছে এবং আর চালু করা যায় না।",
        "This role was merged into another role and cannot be switched on again.",
    ),
    "SYSTEM_ROLE_LOCKED": (
        "সিস্টেম রোলের এই অংশ পরিবর্তন করা যায় না।",
        "This part of a system role cannot be changed.",
    ),
    "PERMISSION_UNKNOWN": (
        "অজানা বা নিষ্ক্রিয় অনুমতি কোড।",
        "Unknown or inactive permission code.",
    ),
    "ORG_FORBIDDEN": (
        "এই প্রতিষ্ঠানের ব্যবহারকারী বা রোল আপনি পরিচালনা করতে পারবেন না।",
        "You cannot manage the users or roles of another organisation.",
    ),
    "ROLE_KIND_MISMATCH": (
        "এই রোলটি এই প্রতিষ্ঠানের ব্যবহারকারীকে দেওয়া যায় না।",
        "This role cannot be granted to a user of this organisation.",
    ),
    "ORGANISATION_NOT_FOUND": (
        "প্রতিষ্ঠানটি পাওয়া যায়নি বা এতে ব্যবহারকারী যোগ করা যায় না।",
        "The organisation was not found or cannot have users.",
    ),
    "PERMISSION_CEILING": (
        "আপনার নিজের নেই এমন অনুমতি রোলে দেওয়া যাবে না।",
        "You cannot give a role permissions that you do not hold yourself.",
    ),
    "SUPER_ADMIN_ONLY": (
        "শুধু সুপার অ্যাডমিন সুপার অ্যাডমিন রোল দিতে পারেন।",
        "Only a super administrator can grant the super administrator role.",
    ),
    "SUPER_ADMIN_PROTECTED": (
        "এটি নির্ধারিত সুপার অ্যাডমিন অ্যাকাউন্ট; এটি বন্ধ বা সীমিত করা যাবে না।",
        "This is the designated super administrator account; it cannot be disabled or limited.",
    ),
    "ACT_AS_CITIZEN_UNAVAILABLE": (
        "যে নাগরিকের হয়ে কাজ করছেন তাঁর অ্যাকাউন্ট বন্ধ বা নেই। অন্য একজনকে বেছে নিন।",
        "The account of the citizen you are acting as is locked or no longer exists. "
        "Choose another citizen.",
    ),
    "ACT_AS_MANUFACTURER_REQUIRED": (
        "কোন প্রস্তুতকারক হিসেবে কাজ করবেন তা বেছে নিন।",
        "Choose the manufacturer you are acting as.",
    ),
    "LAST_ADMIN": (
        "এটি শেষ সক্রিয় অ্যাডমিন; এই পরিবর্তন করা যাবে না।",
        "This is the last active holder of an administrator role; the change is not allowed.",
    ),
    "SELF_DISABLE": (
        "নিজের অ্যাকাউন্ট বন্ধ করা যায় না।",
        "You cannot disable your own account.",
    ),
    "SELF_LOCKOUT": (
        "এই পরিবর্তনে আপনি নিজেই ব্যবহারকারী বা রোল ব্যবস্থাপনার অনুমতি হারাবেন।",
        "This change would remove your own user or role management permission.",
    ),
    "PASSWORD_POLICY": (
        "পাসওয়ার্ডে অন্তত ১২ অক্ষর, বড় হাতের ও ছোট হাতের অক্ষর এবং সংখ্যা থাকতে হবে "
        "এবং ইমেইলের নাম হওয়া চলবে না।",
        "The password needs at least 12 characters with upper-case, lower-case and a digit, "
        "and must not be the email name.",
    ),
    "COLOUR_INVALID": (
        "রঙের মান #RRGGBB আকারে দিন।",
        "Enter the colour as #RRGGBB.",
    ),
    "COLOUR_LOW_CONTRAST": (
        "এই রঙে সাদা লেখা স্পষ্ট পড়া যায় না (কনট্রাস্ট {ratio}:১; অন্তত {minimum}:১ প্রয়োজন)।",
        "White text on this colour is not legible "
        "(contrast {ratio}:1; at least {minimum}:1 needed).",
    ),
    "COLOUR_STATUS_CLASH": (
        "এই রঙটি একটি অবস্থা-রঙের (সবুজ/হলুদ/লাল) সাথে মিলে যায়; অন্য রং বাছাই করুন।",
        "This colour is a status colour (green, amber, red); choose another.",
    ),
    "QUOTA_INVALID": (
        "কোটা শূন্য বা তার বেশি পূর্ণসংখ্যা হতে হবে।",
        "The quota must be a whole number of 0 or more.",
    ),
    "ZONE_NUMBER_INVALID": (
        "অঞ্চল নম্বর ১ থেকে ৯৯ এর মধ্যে পূর্ণসংখ্যা হতে হবে।",
        "The zone number must be a whole number from 1 to 99.",
    ),
    "QUOTA_NEEDS_APPROVAL": (
        "কোটা বদলাতে সরকারি অনুমোদনের সূত্র দিতে হবে।",
        "Changing the quota needs the approval reference.",
    ),
    "AREA_CODE_INVALID": (
        "অঞ্চলের কোড একটি বাংলা অক্ষর হতে হবে এবং ইংরেজি রূপ দিতে হবে।",
        "The area code must be one Bangla letter with its English form.",
    ),
    "AREA_CODE_IN_USE": (
        "এই অঞ্চলের কোড নিবন্ধনে ব্যবহৃত হচ্ছে, তাই বদলানো যাবে না।",
        "The area code is used by registrations and cannot be changed.",
    ),
    "AREA_NOT_FOUND": ("এলাকাটি পাওয়া যায়নি।", "The area was not found."),
    "AREA_EXISTS": (
        "এই ওয়ার্ডে একই নামের এলাকা আছে।",
        "This ward already has an area with that name.",
    ),
    "AREA_NAME_REQUIRED": (
        "এলাকার ইংরেজি বা বাংলা নাম দিতে হবে।",
        "Give the area an English or a Bangla name.",
    ),
    "AREA_FILE_INVALID": (
        "ফাইলটি পড়া যায়নি; Excel (.xlsx) বা CSV ব্যবহার করুন।",
        "The file could not be read; use Excel (.xlsx) or CSV.",
    ),
    "AREA_IMPORT_ERRORS": (
        "ফাইলে ভুল আছে; ঠিক করে আবার চেষ্টা করুন।",
        "The file has errors; fix them and try again.",
    ),
    "AREA_BATCH_NOT_FOUND": ("ব্যাচটি পাওয়া যায়নি।", "The import batch was not found."),
    "AREA_BATCH_DONE": (
        "এই ব্যাচ আগেই ফেরত নেওয়া হয়েছে।",
        "This batch has already been rolled back.",
    ),
    "UNLISTED_NOT_FOUND": ("অনুরোধটি পাওয়া যায়নি।", "The unlisted-area request was not found."),
    "UNLISTED_RESOLVED": (
        "এই অনুরোধ আগেই নিষ্পত্তি হয়েছে।",
        "This request has already been handled.",
    ),
    "STAFF_FIELD_FORBIDDEN": (
        "এই তথ্য শুধু অ্যাডমিন বদলাতে পারেন।",
        "Only an administrator can change this.",
    ),
    "SIGNATURE_INVALID": (
        "স্বাক্ষরের ছবি PNG হতে হবে (সর্বোচ্চ ৫০০ KB, ২০০ থেকে ১৬০০ পিক্সেল চওড়া)।",
        "The signature must be a PNG image (at most 500 KB, 200 to 1600 pixels wide).",
    ),
    "PHOTO_INVALID": (
        "ছবি JPG বা PNG হতে হবে (সর্বোচ্চ ২ MB)।",
        "The photo must be a JPG or PNG image (at most 2 MB).",
    ),
    "SIGNATORY_NO_SIGNATURE": (
        "এই ব্যবহারকারীর কোনো স্বাক্ষর আপলোড করা নেই।",
        "This user has no signature uploaded.",
    ),
    "FILE_NOT_FOUND": ("ফাইলটি পাওয়া যায়নি।", "The file was not found."),
    "STAFF_NID_EXISTS": (
        "এই এনআইডি অন্য একজন কর্মকর্তার প্রোফাইলে আছে।",
        "This NID is on another staff profile.",
    ),
    "SIGNATORY_IN_USE": (
        "এই ব্যবহারকারী স্বাক্ষরকারী হিসেবে নির্ধারিত; আগে স্বাক্ষরকারী বদলান।",
        "This user is set as a signatory; change the signatory first.",
    ),
    "EMPLOYEE_ID_EXISTS": (
        "এই কর্মচারী আইডি আগেই ব্যবহৃত হয়েছে।",
        "This employee ID is already in use.",
    ),
    "POSTING_DATES_INVALID": (
        "পদায়নের শুরুর তারিখ শেষ তারিখের আগে হতে হবে।",
        "The posting must start before it ends.",
    ),
    "EMAIL_EXISTS": (
        "এই ইমেইল ঠিকানা অন্য একটি অ্যাকাউন্টে আছে।",
        "This email address belongs to another account.",
    ),
    "ADDRESS_AREA_UNKNOWN": (
        "বাছাই করা এলাকাটি পাওয়া যায়নি বা সক্রিয় নয়।",
        "The chosen area was not found or is not active.",
    ),
    "ADDRESS_WARD_REQUIRED": (
        "তালিকায় না থাকা এলাকার জন্য ওয়ার্ড বাছাই করুন।",
        "Choose the ward when the area is not in the list.",
    ),
    "ADDRESS_AREA_REQUIRED": (
        "এলাকা বাছাই করুন বা এলাকার নাম লিখুন।",
        "Choose an area or type the area name.",
    ),
    "ADDRESS_MUST_BE_INSIDE": (
        "মালিকের বর্তমান ঠিকানা {city_name_bn}-এর মধ্যে হতে হবে।",
        "The owner's present address must be inside {city_name_en}.",
    ),
    "ADDRESS_OUTSIDE_NOT_ALLOWED": (
        "শুধু স্থায়ী ঠিকানা সিটি করপোরেশনের বাইরে হতে পারে।",
        "Only the permanent address may be outside the city corporation.",
    ),
    "ADDRESS_OUTSIDE_TEXT_REQUIRED": (
        "সিটি করপোরেশনের বাইরের ঠিকানায় জেলা, উপজেলা ও গ্রাম লিখুন।",
        "For an address outside the city corporation, write the district, upazila and village.",
    ),
    "ADDRESS_WARD_UNKNOWN": ("ওয়ার্ডটি পাওয়া যায়নি।", "The ward was not found."),
    "ZONE_NOT_FOUND": ("অঞ্চলটি পাওয়া যায়নি।", "The operating zone was not found."),
    "WARD_UNKNOWN": ("এক বা একাধিক ওয়ার্ড পাওয়া যায়নি।", "One or more wards were not found."),
    "GEOMETRY_TYPE": (
        "জ্যামিতির ধরন সঠিক নয় বা তথ্য পড়া যায়নি।",
        "The geometry type is wrong or the data could not be read.",
    ),
    "GEOMETRY_INVALID": (
        "জ্যামিতিটি বৈধ নয় (যেমন নিজেকে কেটেছে)।",
        "The geometry is not valid (for example it crosses itself).",
    ),
    "GEOMETRY_OUTSIDE_BBOX": (
        "জ্যামিতিটি {city_short_bn} এলাকার বাইরে।",
        "The geometry lies outside the {city_short_en} area.",
    ),
    "CODE_EXISTS": ("এই কোডটি ইতিমধ্যে আছে।", "This code already exists."),
    "VERSION_NO_BASE": (
        "এই তারিখে কার্যকর কোনো সংস্করণ নেই, তাই এখান থেকে পরিবর্তন করা যায় না।",
        "No version is in effect on this date, so a change cannot start here.",
    ),
    "VERSION_START_EXISTS": (
        "এই তারিখে একটি সংস্করণ ইতিমধ্যে শুরু হয়েছে। পরের তারিখ বেছে নিন "
        "(আজ শুরু হওয়া সংস্করণ আজ বদলানো যায় না)।",
        "A version already starts on this date. Choose a later date (a version that started "
        "today cannot be replaced today).",
    ),
    "VERSION_IN_EFFECT": (
        "কার্যকর হয়ে যাওয়া সংস্করণ সরাসরি বদলানো বা মোছা যায় না; নতুন সংস্করণ যোগ করুন।",
        "A version that is already in effect cannot be edited or deleted; add a new version.",
    ),
    "VERSION_RANGE_INVALID": (
        "শুরুর তারিখ অবশ্যই ভবিষ্যতে এবং আগের ও পরের সংস্করণের মাঝখানে হতে হবে।",
        "The start date must be in the future and between the previous and the next version.",
    ),
    "VERSION_PAST_LOCKED": (
        "অতীত তারিখ থেকে পরিবর্তন শুধু সুপার অ্যাডমিন কারণসহ করতে পারেন।",
        "Changing from a past date is only for a super administrator, with a reason.",
    ),
    "REFERENCE_REQUIRED": (
        "গেজেট/অনুমোদনের সূত্র দিতে হবে।",
        "The Gazette or approval reference is required.",
    ),
    "APPLICATION_NOT_OPEN": (
        "আবেদনটি আর খোলা নেই, তাই এটি বদলানো যায় না।",
        "The application is no longer open, so this cannot be changed.",
    ),
    "REASON_REQUIRED": ("পরিবর্তনের কারণ লিখতে হবে।", "A reason is required."),
    "FEE_NOT_CONFIGURED": (
        "এই ফি নির্ধারণ করা নেই বা নিষ্ক্রিয় ({code})।",
        "The fee {code} is not configured or is inactive.",
    ),
    "FEE_RETIRED": (
        "{code} ফি বাতিল হয়ে গেছে: এটি আর চালু বা পরিবর্তন করা যায় না।",
        "The {code} fee is retired: it cannot be switched on or changed any more.",
    ),
    "FEE_CAPACITY_INVALID": (
        "যাত্রী ধারণক্ষমতা দুই বা চার হতে হবে।",
        "The passenger capacity must be 2 or 4.",
    ),
    "FEE_AMOUNT_INVALID": (
        "টাকার পরিমাণ শূন্য বা তার বেশি হতে হবে (সর্বোচ্চ দুই দশমিক স্থান)।",
        "The amount must be zero or more with at most two decimals.",
    ),
    "CALENDAR_PAST_LOCKED": (
        "অতীত তারিখ বদলানো যায় না (হিসাব করা সময়সীমা সরে যাবে)। শুধু সুপার অ্যাডমিন কারণসহ পারেন।",
        "Past dates cannot be changed (deadlines already computed would shift). Only a super "
        "administrator can, with a reason.",
    ),
    "CSV_INVALID": (
        "সিএসভি ফাইলটি সঠিক নয়; ভুলগুলো ঠিক করে আবার চেষ্টা করুন।",
        "The CSV file is not valid; fix the errors and try again.",
    ),
    "NID_INVALID_FORMAT": (
        "এনআইডি নম্বর ১০, ১৩ বা ১৭ অঙ্কের হতে হবে।",
        "The NID must have 10, 13 or 17 digits.",
    ),
    "PERSON_EXISTS": (
        "এই এনআইডি দিয়ে আগেই একজন ব্যক্তি নিবন্ধিত আছেন।",
        "A person with this NID is already registered.",
    ),
    "PERSON_NOT_FOUND": ("ব্যক্তি খুঁজে পাওয়া যায়নি।", "Person not found."),
    "NID_CHANGE_REASON_REQUIRED": (
        "এনআইডি বদলাতে কারণ লিখুন।",
        "A reason is required to change the NID.",
    ),
    "PERSON_TOO_YOUNG_OWNER": (
        "মালিকের বয়স কমপক্ষে {min_age} বছর হতে হবে।",
        "An owner must be at least {min_age} years old.",
    ),
    "PERSON_TOO_YOUNG_DRIVER": (
        "চালকের বয়স কমপক্ষে {min_age} বছর হতে হবে।",
        "A driver must be at least {min_age} years old.",
    ),
    "NID_VERIFY_DISABLED": (
        "এনআইডি যাচাই বন্ধ আছে।",
        "NID verification is switched off.",
    ),
    "NID_COPY_REQUIRED": (
        "ম্যানুয়াল যাচাইয়ের আগে এনআইডি কপি আপলোড ও যাচাই করুন।",
        "Upload and verify an NID copy before manual verification.",
    ),
    "DOCUMENT_NOT_FOUND": ("নথি খুঁজে পাওয়া যায়নি।", "Document not found."),
    "DRIVER_PROFILE_REQUIRED": (
        "এই ব্যক্তির চালক প্রোফাইল নেই।",
        "This person has no driver profile.",
    ),
    "VEHICLE_DUPLICATE": (
        "এই {field_bn} নম্বরে আগেই একটি যানবাহন নথিভুক্ত আছে।",
        "A vehicle with this {field_en} number is already recorded.",
    ),
    "MANUFACTURER_CODE_TAKEN": (
        "এই কোডে আরেকটি প্রস্তুতকারক আছে।",
        "Another manufacturer already uses this code.",
    ),
    "MANUFACTURER_ADMIN_EMAIL_REQUIRED": (
        "প্রথম প্রশাসক তৈরির জন্য কোম্পানির ই-মেইল ঠিকানা দিন।",
        "Enter the company e-mail address to create its first administrator.",
    ),
    "NID_SERVICE_UNAVAILABLE": (
        "এনআইডি সেবা এখন পাওয়া যাচ্ছে না; আবার চেষ্টা করুন।",
        "The NID service is not available right now. Try again.",
    ),
    "NID_CHECK_DISABLED": (
        "এনআইডি যাচাই বন্ধ আছে।",
        "The NID check is switched off.",
    ),
    "NID_CHECK_NEEDS_NID": (
        "যাচাইয়ের জন্য এনআইডি লিখুন।",
        "Enter the NID to check it.",
    ),
    "TAX_NOT_CONFIGURED": (
        "এই তারিখে ভ্যাট ও করের কোনো সেটিং চালু নেই।",
        "No VAT and tax setting is in effect on this date.",
    ),
    "BIN_INVALID": (
        "বিআইএন ৯ থেকে ১৩ অঙ্কের সংখ্যা হতে হবে।",
        "The BIN must be 9 to 13 digits.",
    ),
    "MUSHAK_ALREADY_CANCELLED": (
        "এই মূসক-৬.৩ আগেই বাতিল হয়েছে।",
        "This Mushak-6.3 is already cancelled.",
    ),
    "TAX_VERSION_NOT_FOUND": (
        "ভ্যাট ও করের এই সংস্করণ আর নেই।",
        "This VAT and tax version no longer exists.",
    ),
    "TAX_VALUE_INVALID": (
        "ভ্যাটের হার শূন্য থেকে একশোর মধ্যে এবং করের মান ঋণাত্মক নয় এমন হতে হবে।",
        "The VAT rate must be between 0 and 100 and the tax value not negative.",
    ),
    "REFUND_AMOUNT_INVALID": (
        "ফেরতের অঙ্ক চালানের মোটের বেশি বা ঋণাত্মক হতে পারে না।",
        "A refund cannot be negative or more than the invoice total.",
    ),
    "CHASSIS_NOT_APPROVED": (
        "এই চেসিস এখনও অনুমোদিত হয়নি, তাই আবেদনে নেওয়া যাবে না।",
        "This chassis has not been approved, so an application cannot use it.",
    ),
    "CHASSIS_LICENCE_INVALID": (
        "চেসিসটির প্রস্তুতকারকের লাইসেন্স বৈধ নয়, তাই আবেদনে নেওয়া যাবে না।",
        "The licence of this chassis's manufacturer is not valid, so an application cannot use it.",
    ),
    "CHASSIS_NOT_AVAILABLE": (
        "এই চেসিসটি এখন পাওয়া যাচ্ছে না; অন্য আবেদনে সংরক্ষিত, ব্যবহৃত বা ব্লক করা।",
        "This chassis is not available: it is reserved by another application, used or blocked.",
    ),
    "NUMBER_FORMAT_INVALID": (
        "নিবন্ধন নম্বরের ফরম্যাটের মান সঠিক নয়: {field}।",
        "The registration number format is not valid: {field}.",
    ),
    "PLATE_SETTING_INVALID": (
        "প্লেটের সেটিংয়ের মান সঠিক নয়: {field}।",
        "The plate setting is not valid: {field}.",
    ),
    "PLATE_NOT_ACTIVE": (
        "নিবন্ধন সক্রিয় নয়, তাই প্লেট ছাপা যাবে না।",
        "The registration is not active, so the plate cannot be printed.",
    ),
    "PLATE_UNPAID_INVOICES": (
        "চলতি বছরের বিল পরিশোধ করা হয়নি ({invoices}), তাই প্লেট ছাপা যাবে না।",
        "Invoices of the current cycle are unpaid ({invoices}); the plate cannot be printed yet.",
    ),
    "PLATE_UNPAID_FINE": (
        "যানবাহনটির ট্রাফিক জরিমানা অপরিশোধিত, তাই প্লেট ছাপা যাবে না।",
        "A traffic fine of the vehicle is unpaid, so the plate cannot be printed.",
    ),
    "PLATE_FEE_REQUIRED": (
        "প্লেট ছাপার ফি পরিশোধ করা হয়নি। ফির বিল তৈরি করে পরিশোধ করুন।",
        "The plate print fee is not paid. Create the print fee invoice and pay it.",
    ),
    "PLATE_FEE_INVOICE_OPEN": (
        "প্লেট ছাপার ফির একটি বিল ইতিমধ্যে অপরিশোধিত আছে ({invoice})।",
        "A plate print fee invoice is already waiting for payment ({invoice}).",
    ),
    "PLATE_NO_SIGNATORY": (
        "প্লেটের স্বাক্ষরকারী নির্ধারণ করা নেই। সেটিংসে স্বাক্ষরকারী ঠিক করুন।",
        "No plate signatory is set. Choose one in Settings.",
    ),
    "PLATE_NO_QR": (
        "এই নিবন্ধনের কোনো সক্রিয় কিউআর নেই। কিউআর পুনরায় ইস্যু করুন।",
        "This registration has no live QR code. Re-issue the QR first.",
    ),
    "CARD_NOT_ACTIVE": (
        "নিবন্ধন সক্রিয় নয়, তাই কার্ড ছাপা যাবে না।",
        "The registration is not active, so the card cannot be printed.",
    ),
    "CARD_UNPAID_INVOICES": (
        "চলতি বছরের বিল পরিশোধ করা হয়নি ({invoices}), তাই কার্ড ছাপা যাবে না।",
        "Invoices of the current cycle are unpaid ({invoices}); the card cannot be printed yet.",
    ),
    "CARD_UNPAID_FINE": (
        "যানবাহনটির ট্রাফিক জরিমানা অপরিশোধিত, তাই কার্ড ছাপা যাবে না।",
        "A traffic fine of the vehicle is unpaid, so the card cannot be printed.",
    ),
    "CARD_FEE_REQUIRED": (
        "কার্ড ছাপার ফি পরিশোধ করা হয়নি। ফির বিল তৈরি করে পরিশোধ করুন।",
        "The card print fee is not paid. Create the print fee invoice and pay it.",
    ),
    "CARD_FEE_INVOICE_OPEN": (
        "কার্ড ছাপার ফির একটি বিল ইতিমধ্যে অপরিশোধিত আছে ({invoice})।",
        "A card print fee invoice is already waiting for payment ({invoice}).",
    ),
    "CARD_NO_SIGNATORY": (
        "কার্ডের স্বাক্ষরকারী নির্ধারণ করা নেই। সেটিংসে স্বাক্ষরকারী ঠিক করুন।",
        "No card signatory is set. Choose one in Settings.",
    ),
    "CARD_SETTING_INVALID": (
        "কার্ডের সেটিংয়ের মান সঠিক নয়: {field}।",
        "The card setting is not valid: {field}.",
    ),
    "CARD_NO_PHOTO": (
        "আবেদনে মালিকের ছবি নেই, তাই কার্ড ছাপা যাবে না। আগে ছবি যুক্ত করুন।",
        "The application has no owner photo, so the card cannot be printed. Add the photo first.",
    ),
    "CARD_PHOTO_UNREADABLE": (
        "মালিকের ছবি পড়া যাচ্ছে না — নতুন ছবি আপলোড করুন।",
        "The owner's photo cannot be read. Upload a new photo.",
    ),
    "PHOTO_STORE_UNAVAILABLE": (
        "ফাইল ভান্ডার এখন সাড়া দিচ্ছে না। ছবিতে কোনো সমস্যা নেই; কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        "The file store is not answering. Nothing is wrong with the photo: try again shortly.",
    ),
    "SIGNATURE_UNREADABLE": (
        "স্বাক্ষরকারীর স্বাক্ষরের ছবি পড়া যাচ্ছে না; স্টাফ প্রোফাইলে নতুন ছবি আপলোড করুন।",
        "The signatory's signature picture cannot be read. Upload a new one in the staff profile.",
    ),
    "MOTOR_EXISTS_IN_MASTER": (
        "এই মোটর নম্বরটি তালিকার অন্য একটি চেসিসের। দুটি নম্বরই মিলিয়ে দেখুন, "
        "অথবা তালিকা থেকে সেই চেসিসটি বেছে নিন।",
        "This motor number belongs to another chassis in the master. Check both numbers, or pick "
        "that chassis from the master.",
    ),
    "CARD_REPRINT_NOTHING": (
        "এই বছরের জন্য কোনো কার্ড ছাপা হয়নি, তাই ত্রুটিপূর্ণ কার্ডের পুনর্মুদ্রণ চলবে না।",
        "No card was printed in the current cycle, so there is no defective card to re-print.",
    ),
    "CARD_REPRINT_REASON": (
        "ত্রুটিপূর্ণ কার্ড পুনর্মুদ্রণের কারণ লিখুন।",
        "Write the reason for re-printing the defective card.",
    ),
    "CARD_NO_OWNER": (
        "এই যানের বর্তমান মালিক পাওয়া যায়নি, তাই কার্ড ছাপা যাবে না।",
        "The vehicle has no current owner, so the card cannot be printed.",
    ),
    "REG_SERIAL_EXHAUSTED": (
        "নিবন্ধনের ক্রমিক নম্বর সীমায় পৌঁছেছে ({limit})। সেটিংসে ক্রমিকের অঙ্ক বাড়ান।",
        "The registration serial reached its limit ({limit}). Widen the serial digits in Settings.",
    ),
    "CHASSIS_SEATS_UNSUPPORTED": (
        "এই চেসিসের আসন সংখ্যা থেকে দুই বা চার জন যাত্রীর ক্ষমতা পাওয়া যায় না।",
        "This chassis's seats do not give a capacity of 2 or 4 passengers.",
    ),
    "CHASSIS_MASTER_REQUIRED": (
        "চেসিস লিখে দেওয়া যায় না; অনুমোদিত চেসিস তালিকা থেকে বেছে নিন।",
        "A chassis cannot be typed in; pick it from the approved chassis list.",
    ),
    "CHASSIS_FIELDS_LOCKED": (
        "তালিকা থেকে নেওয়া তথ্য এখন বদলানো যায় না।",
        "Details taken from the chassis master cannot be changed now.",
    ),
    "CHASSIS_EXISTS_PICK": (
        "এই চেসিস নম্বরটি তালিকায় আছে; তালিকা থেকে বেছে নিন, নিজে লিখবেন না।",
        "This chassis number is in the master: pick it from there instead of typing it.",
    ),
    "CHASSIS_DECISION_REQUIRED": (
        "এই চেসিসটি তালিকায় নেই; তালিকায় যোগ করবেন কিনা জানান।",
        "This chassis is not in the master: say whether to add it.",
    ),
    "CHASSIS_DECISION_REASON_REQUIRED": (
        "তালিকায় যোগ না করলে কারণ লিখুন।",
        "Give a reason when it is not added to the master.",
    ),
    "CHASSIS_NOT_RESERVED": (
        "এই আবেদনের জন্য চেসিসটি সংরক্ষিত নেই।",
        "The chassis is not reserved for this application.",
    ),
    "WARN_CHASSIS_NOT_IN_MASTER": (
        "চেসিসটি {city_short_bn}-এর চেসিস তালিকায় নেই; অনুমোদনকারী সিদ্ধান্ত নেবেন।",
        "The chassis is not in the {city_short_en} chassis master; the approver will decide.",
    ),
    "WARN_CHASSIS_UNAVAILABLE": (
        "আপিলের পর চেসিসটি আর খালি নেই।",
        "After the appeal the chassis is no longer available.",
    ),
    "CHASSIS_NOT_FOUND": ("চেসিস রেকর্ড খুঁজে পাওয়া যায়নি।", "Chassis record not found."),
    "CHASSIS_DUPLICATE": (
        "এই {field_bn} নম্বরটি চেসিস তালিকায় আগেই আছে।",
        "This {field_en} number is already in the chassis master.",
    ),
    "CHASSIS_VEHICLE_EXISTS": (
        "এই {field_bn} নম্বরে আগেই একটি যানবাহন নথিভুক্ত আছে; নম্বর পুনরায় ব্যবহার করা যায় না।",
        "A vehicle with this {field_en} number is already recorded; a number is never reused.",
    ),
    "CHASSIS_LOCKED": (
        "সংরক্ষিত বা ব্যবহৃত চেসিসে শুধু মন্তব্য বদলানো যায়।",
        "A reserved or used chassis can only have its remarks changed.",
    ),
    "SALE_CODE_INVALID": (
        "বিক্রয় কোডে কমপক্ষে {min}টি অক্ষর বা অঙ্ক লাগবে।",
        "The sale code needs at least {min} letters or digits.",
    ),
    "CHASSIS_COMPONENTS_REQUIRED": (
        "এগুলো দিতে হবে: {missing_bn}।",
        "These are required: {missing_en}.",
    ),
    "CHASSIS_QUOTA_MODEL_FIXED": (
        "কোটা থেকে নেওয়া চেসিসের মডেল বা প্রস্তুতকারক বদলানো যায় না।",
        "The model or maker of a chassis taken from a quota cannot be changed.",
    ),
    "CHASSIS_MODEL_REQUIRED": (
        "মডেল বাছাই করুন; কোটা মডেল লাইসেন্স থেকে কাটা হয়।",
        "Choose the model; the quota comes from its model licence.",
    ),
    "CHASSIS_NO_MODEL_LICENCE": (
        "{model} মডেলের কোনো বৈধ মডেল লাইসেন্স নেই; চেসিস যোগ করা যায় না।",
        "The model {model} has no valid model licence; chassis cannot be added.",
    ),
    "CHASSIS_QUOTA_FULL": (
        "{model} মডেলের কোটায় আর {left}টি জায়গা আছে, চাওয়া হয়েছে {wanted}টি।",
        "The model {model} has {left} places of its quota left; {wanted} were asked for.",
    ),
    "CHASSIS_FROZEN": (
        "চেসিসটি স্থগিত আছে; কর্মকর্তা স্থগিতাদেশ না তোলা পর্যন্ত কিছু করা যাবে না।",
        "The chassis is frozen until an officer unfreezes it.",
    ),
    "CHASSIS_NOT_FROZEN": ("চেসিসটি স্থগিত নেই।", "The chassis is not frozen."),
    "CHASSIS_UNFREEZE_REASON_REQUIRED": (
        "স্থগিতাদেশ তোলার কারণ লিখুন।",
        "Write why the chassis is being unfrozen.",
    ),
    "CHASSIS_SALE_NOT_ALLOWED": (
        "শুধু অনুমোদিত ও খালি চেসিসের বিক্রয় লেখা যায়।",
        "A sale can only be recorded for an approved chassis that is not yet taken.",
    ),
    "CHASSIS_SALE_FIELDS": (
        "ডিলারের নাম, চালান নম্বর ও আজ বা আগের বিক্রয়ের তারিখ দিন।",
        "Give the dealer's name, the invoice number and a sale date that is not in the future.",
    ),
    "CHASSIS_NO_SALE": ("এই চেসিসের কোনো বিক্রয় লেখা নেই।", "No sale is recorded for this chassis."),
    "CHASSIS_SALE_NO_CODE": (
        "এই বিক্রয় ক্রেতার এনআইডিতে; কোনো বিক্রয় কোড নেই।",
        "This sale is by the buyer's NID; it has no sale code.",
    ),
    "INSPECTION_SERIALS_REQUIRED": (
        "প্রতিটি যন্ত্রাংশের নম্বর মিলেছে কিনা জানান: {missing_bn}।",
        "Answer whether each serial matches: {missing_en}.",
    ),
    "CHASSIS_BLOCK_REASON_REQUIRED": (
        "ব্লক করার কারণ লিখুন।",
        "Give a reason for blocking.",
    ),
    "CHASSIS_BAD_TRANSITION": (
        "এই অবস্থা থেকে এই পরিবর্তন করা যায় না।",
        "That change is not allowed from the current status.",
    ),
    "CHASSIS_SEATS_INVALID": (
        "আসন সংখ্যা দুই বা চার হতে হবে।",
        "Seat capacity must be 2 or 4.",
    ),
    "CHASSIS_FILE_INVALID": (
        "ফাইলটি পড়া যায়নি; Excel (.xlsx) বা CSV ব্যবহার করুন।",
        "The file could not be read; use Excel (.xlsx) or CSV.",
    ),
    "CHASSIS_IMPORT_ERRORS": (
        "ফাইলে ভুল আছে; ঠিক করে আবার চেষ্টা করুন।",
        "The file has errors; fix them and try again.",
    ),
    "CHASSIS_BATCH_NOT_FOUND": ("ব্যাচটি খুঁজে পাওয়া যায়নি।", "Import batch not found."),
    "CHASSIS_ROLLBACK_BLOCKED": (
        "এই ব্যাচের কিছু চেসিস আর খালি নেই; ফেরত নেওয়া যাবে না।",
        "Some chassis of this batch are no longer available, so it cannot be rolled back.",
    ),
    "CHASSIS_BATCH_DONE": (
        "ব্যাচটি আগেই ফেরত নেওয়া হয়েছে।",
        "This batch was already rolled back.",
    ),
    "CHASSIS_DELETE_BLOCKED": (
        "শুধু খালি চেসিস মুছে ফেলা যায়; অন্যটি ব্লক করুন।",
        "Only an available chassis can be deleted; block any other.",
    ),
    "BATTERY_REASON_REQUIRED": (
        "ব্যাটারি বদলের কারণ লিখুন।",
        "Give the reason for the battery replacement.",
    ),
    "BATTERY_DATE_INVALID": (
        "বদলের তারিখ আগের ব্যাটারি বসানোর তারিখের আগে বা ভবিষ্যতে হতে পারে না।",
        "The replacement date cannot be before the current battery was fitted, or in the future.",
    ),
    "VEHICLE_NOT_FOUND": ("যানবাহন খুঁজে পাওয়া যায়নি।", "Vehicle not found."),
    "VEHICLE_EDIT_LOCKED": (
        "খসড়া অবস্থার পরে চেসিস ও মোটর নম্বর বদলানো যায় না।",
        "Chassis and motor numbers can only be changed while the vehicle is a draft.",
    ),
    "VEHICLE_CLOSED": (
        "বাতিল বা মেয়াদোত্তীর্ণ যানবাহনে এটি করা যায় না।",
        "This cannot be done for a cancelled or end-of-life vehicle.",
    ),
    "SERIAL_REQUIRED": ("{field_bn} নম্বর লিখুন।", "Enter the {field_en} number."),
    "CAPACITY_INVALID": (
        "যাত্রী ধারণক্ষমতা সঠিক নয় (যানের জন্য অন্তত এক; অনুমোদিত মডেলের জন্য দুই বা চার)।",
        "Passenger capacity is not valid (a vehicle needs at least one; a model two or four).",
    ),
    # ---------------------------------------------------------------- Enforcement (W10.1)
    "PERMISSION_REQUIRED": ("অনুমতি নেই।", "Permission required."),
    "OFFENCE_NOT_FOUND": ("অপরাধটি খুঁজে পাওয়া যায়নি।", "Offence not found."),
    "DRIVER_NOT_FOUND": ("চালক খুঁজে পাওয়া যায়নি।", "Driver not found."),
    "OWNER_NOT_FOUND": ("মালিক খুঁজে পাওয়া যায়নি।", "Owner not found."),
    "SUBJECT_TYPE_INVALID": ("বিষয়ের ধরণ সঠিক নয়।", "Subject type is not valid."),
    # ---------------------------------------------------------------- Cases and fines (X4.1)
    "DRIVING_LICENCE_NOT_FOUND": (
        "ড্রাইভিং লাইসেন্সটি পাওয়া যায়নি।",
        "The driving licence was not found.",
    ),
    "IDENTIFIED_DRIVER_VEHICLE_ONLY": (
        "চালক শনাক্তকরণ কেবল যানবাহনের মামলায় প্রযোজ্য।",
        "A driver can be identified only in a vehicle case.",
    ),
    "CASE_OFFENCE_REQUIRED": ("অন্তত একটি অপরাধ বেছে নিন।", "Choose at least one offence."),
    "CASE_POSSIBLE_DUPLICATE": (
        "একই অপরাধে প্রায় একই সময়ে মামলা আগেই দেওয়া হয়েছে: {cases}। এটি আলাদা ঘটনা হলে নিশ্চিত করুন।",
        "The same offence at about the same time already has a case: {cases}. "
        "Confirm if this is a separate incident.",
    ),
    "CASE_TIME_IN_FUTURE": (
        "অপরাধের সময় ভবিষ্যতের হতে পারে না।",
        "The time of the offence cannot be in the future.",
    ),
    # ---------------------------------------------------------------- Accidents (X4.2)
    "ACCIDENT_VEHICLE_TWICE": (
        "একই যানবাহন দুবার যোগ করা হয়েছে।",
        "The same vehicle was added twice.",
    ),
    "ACCIDENT_PERSON_NAME_REQUIRED": (
        "জড়িত ব্যক্তির নাম লিখুন।",
        "Enter the name of the person involved.",
    ),
    "ACCIDENT_PERSON_INVALID": (
        "জড়িত ব্যক্তির ভূমিকা বা আঘাতের ধরন সঠিক নয়।",
        "The role or the injury of the person involved is not valid.",
    ),
    "ACCIDENT_MOVE_NOT_ALLOWED": (
        "দুর্ঘটনার বর্তমান অবস্থা থেকে এই পরিবর্তন করা যায় না।",
        "The accident cannot move to that status from its current one.",
    ),
    "ACCIDENT_CLOSED": (
        "দুর্ঘটনার নথিটি বন্ধ হয়ে গেছে।",
        "The accident record is closed.",
    ),
    "FINE_UNPAID_BLOCKS": (
        "অপরিশোধিত জরিমানা আছে (মামলা: {cases})। জরিমানা পরিশোধ না হওয়া পর্যন্ত এই সেবা দেওয়া যাবে না।",
        "There is an unpaid fine (case: {cases}). This service cannot be given until it is paid.",
    ),
    "POLICE_DIVISION_UNKNOWN": ("পুলিশ বিভাগটি পাওয়া যায়নি।", "Police division not found."),
    "OUTSIDE_YOUR_AREA": (
        "এটি আপনার দায়িত্বের এলাকার বাইরে।",
        "This is outside your area of responsibility.",
    ),
    "EVIDENCE_ALREADY_ATTACHED": (
        "এই ফাইলটি মামলায় আগেই যুক্ত করা হয়েছে।",
        "This file is already attached to the case.",
    ),
    "IDEMPOTENCY_CONFLICT": (
        "এই অনুরোধ-চাবিটি অন্য একটি অনুরোধে ব্যবহার হয়েছে বা সেটি এখনও চলছে।",
        "This idempotency key was used for a different request, or that request is still running.",
    ),
    "EVIDENCE_FILE_NOT_FOUND": ("প্রমাণের ফাইল খুঁজে পাওয়া যায়নি।", "Evidence file not found."),
    "INVALID_COLUMN": (
        "এই ডেটাসেটে এমন কলাম নেই।",
        "This dataset has no such column.",
    ),
    "EMPTY_EXPORT": (
        "রপ্তানি করার মতো কোনো সারি নেই। ফিল্টার বা সময়কাল বদলান।",
        "There are no rows to export. Change the filters or the period.",
    ),
    "UNKNOWN_EXPORT_FORMAT": ("এই ফাইলের ধরন নেই।", "There is no such file format."),
    "REPORT_DEFINITION_NOT_FOUND": (
        "সংরক্ষিত প্রতিবেদনটি পাওয়া যায়নি।",
        "The saved report was not found.",
    ),
    "REPORT_FILTER_UNSUPPORTED": (
        "এই ডেটাসেটে এই ফিল্টার চলে না ({filters})।",
        "This dataset cannot be filtered by: {filters}.",
    ),
    "REPORT_FILTER_INVALID": (
        "প্রতিবেদনের ফিল্টার বা সময়কাল সঠিক নয়।",
        "A filter or the period of the report is not valid.",
    ),
    "REPORT_TOO_LARGE": (
        "প্রতিবেদনটি অনেক বড় (সর্বোচ্চ {max_rows} সারি)। সময়কাল বা ফিল্টার সীমিত করুন।",
        "The report is too large (at most {max_rows} rows). Narrow the period or the filters.",
    ),
    "REPORT_EXPORT_FAILED": (
        "রপ্তানি তৈরি করা যায়নি। আবার চেষ্টা করুন।",
        "The export could not be made. Try again.",
    ),
    "REPORT_EXPORT_EXPIRED": (
        "রপ্তানির মেয়াদ শেষ। আবার তৈরি করুন।",
        "The export has expired. Make it again.",
    ),
    "REGISTRATION_NOT_SUSPENDED": (
        "শুধু স্থগিত নিবন্ধন পুনরায় সচল করা যায়।",
        "Only a suspended registration can be reinstated.",
    ),
    "REGISTRATION_LIFE_ENDED": (
        "যানবাহনের অর্থনৈতিক আয়ু শেষ হয়েছে।",
        "The vehicle is past its economic life.",
    ),
    "REGISTRATION_NOT_ACTIVE": (
        "শুধু সচল নিবন্ধন স্থগিত করা যায়।",
        "Only an active registration can be suspended.",
    ),
    "ACCIDENT_SUBJECT_REQUIRED": (
        "অন্তত একটি যানবাহন বা জড়িত ব্যক্তি দিন।",
        "Name at least a vehicle or a person involved.",
    ),
    "ACCIDENT_DATE_IN_FUTURE": (
        "দুর্ঘটনার তারিখ ভবিষ্যতের হতে পারে না।",
        "The accident date cannot be in the future.",
    ),
    "CASE_ALREADY_CLOSED": ("মামলাটি ইতিমধ্যে বন্ধ করা হয়েছে।", "Case already closed."),
    "FINE_FEE_NOT_CONFIGURED": ("জরিমানার ফি সেট করা হয়নি।", "Fine fee is not configured."),
    # ---------------------------------------------------------------- Enforcement money (X1.3)
    "OFFENCE_FINE_NOT_SET": (
        "{code} অপরাধের জন্য আজ কোনো জরিমানা নির্ধারিত নেই। পুলিশ সেটিংসে জরিমানা দিন।",
        "No fine is in effect today for offence {code}. Set one in Police settings.",
    ),
    "OFFENCE_CODE_INVALID": (
        "অপরাধের কোড সঠিক নয় (সর্বোচ্চ ২০টি অক্ষর, সংখ্যা, - বা _)।",
        "The offence code is not valid (up to 20 letters, digits, - or _).",
    ),
    "OFFENCE_CODE_TAKEN": ("{code} কোডের অপরাধ আগেই আছে।", "Offence {code} already exists."),
    "TITLE_REQUIRED": ("বাংলা ও ইংরেজি নাম লিখুন।", "Enter the Bangla and English names."),
    "VERSION_LAST": (
        "একমাত্র সংস্করণটি মুছে ফেলা যায় না।",
        "The only version cannot be deleted.",
    ),
    "CASE_PART_PAID": (
        "জরিমানার কিছু অংশ পরিশোধিত হয়েছে: মামলাটি প্রত্যাহার বা নিষ্পত্তি করা যায় না। পুরো টাকা নিন বা আদালতে পাঠান।",
        "Part of the fine has been paid: the case cannot be withdrawn or settled. Take the rest or forward it to court.",  # noqa: E501
    ),
    "CASE_FINE_PAID": (
        "জরিমানা পরিশোধিত: মামলাটি প্রত্যাহার করা যায় না।",
        "The fine has been paid: the case cannot be withdrawn.",
    ),
    "CASE_PAYMENT_PENDING": (
        "জরিমানার একটি পেমেন্ট প্রক্রিয়াধীন: তা শেষ হওয়া পর্যন্ত অপেক্ষা করুন।",
        "A payment of the fine is still being processed: wait until it is settled.",
    ),
    "INVOICE_OF_CASE": (
        "এটি একটি মামলার জরিমানা: মামলা থেকেই প্রত্যাহার বা নিষ্পত্তি করুন।",
        "This is the fine of a case: withdraw or settle it from the case.",
    ),
    "CASE_NOT_FOR_REGISTRATION": (
        "মামলাটি এই নিবন্ধনের যানবাহনের নয়।",
        "The case is not about the vehicle of this registration.",
    ),
    "MODEL_NOT_FOUND": ("মডেল খুঁজে পাওয়া যায়নি।", "Model not found."),
    "VEHICLE_NOT_OWNERS": (
        "এই যানবাহনটি আবেদনকারী মালিকের নামে নেই। নতুন যানবাহন হিসেবে লিখুন।",
        "This vehicle is not held by the applicant owner. Enter it as a new vehicle.",
    ),
    # X5.3: applications from the manufacturer portal
    "MFR_COMPANY_LICENCE_INVALID": (
        "প্রতিষ্ঠানের প্রস্তুতকারক লাইসেন্স বৈধ নয়; আগে লাইসেন্স নবায়ন করুন।",
        "The company's manufacturer licence is not valid; renew it first.",
    ),
    "MFR_NO_COMPANY_LICENCE": (
        "আপনার প্রতিষ্ঠানের কোনো প্রস্তুতকারক লাইসেন্স নেই।",
        "Your company has no manufacturer licence.",
    ),
    "MFR_MODEL_NAME_TAKEN": (
        "এই নামে একটি অনুমোদিত মডেল বা চলমান আবেদন আগেই আছে।",
        "A model or an open application with this name already exists.",
    ),
    "MFR_MODEL_LICENCE_INVALID": (
        "এই মডেল লাইসেন্সের সংখ্যা বাড়ানোর আবেদন করা যাবে না।",
        "No larger quota can be asked for on this model licence.",
    ),
    "MFR_APPLICATION_IN_PORTAL": (
        "এই আবেদনটি প্রস্তুতকারক পোর্টাল থেকে পরিচালনা করা হয়।",
        "This application is managed in the manufacturer portal.",
    ),
    "MFR_APPLICATION_OPEN": (
        "এই মডেলের জন্য একটি আবেদন আগেই চলছে।",
        "An application for this model is already open.",
    ),
    "CITIZEN_NEUTRAL_REFUSAL": (
        "এই তথ্য দিয়ে আবেদন এগোনো যাচ্ছে না। সাহায্যের জন্য {city_short_bn} অফিসে যোগাযোগ করুন।",
        "The application cannot go ahead with this information. Please contact the {city_short_en} office.",  # noqa: E501
    ),
    "MODEL_WITHDRAWN": (
        "এই মডেলের অনুমোদন প্রত্যাহার করা হয়েছে।",
        "The approval of this model has been withdrawn.",
    ),
    # X5.1: the speedometer master and the manufacturer application form
    "SPEEDOMETER_DATES_INVALID": (
        "মেয়াদের শেষ তারিখ অনুমোদনের তারিখের আগে হতে পারে না।",
        "The last valid day cannot be before the approval date.",
    ),
    "SPEEDOMETER_APPROVAL_TAKEN": (
        "এই বুয়েট অনুমোদন নম্বর ইতিমধ্যে তালিকায় আছে।",
        "This BUET approval number is already on the list.",
    ),
    "SPEEDOMETER_NOT_LISTED": (
        "বুয়েট অনুমোদিত চালু তালিকা থেকে একটি স্পিডোমিটার বেছে নিন।",
        "Pick a speedometer from the BUET-approved list.",
    ),
    "MFR_FORM_INVALID": (
        "ফরমের কিছু তথ্য সঠিক নয়।",
        "Some details in the form are not valid.",
    ),
    "MFR_FORM_INCOMPLETE": (
        "জমা দেওয়ার আগে প্রতিষ্ঠান, মালিক/পরিচালক ও মডেলের তথ্য সংরক্ষণ করুন।",
        "Save the company, the owners or directors and the model before you submit.",
    ),
    "MFR_SPEED_LIMITER_HIGH": (
        "গতি সীমাবদ্ধক {limit} কিমি/ঘণ্টার বেশি হতে পারবে না।",
        "The speed limiter cannot be rated above {limit} km/h.",
    ),
    "MFR_ISSUE_NOT_WAITING": (
        "এই আবেদন এখন লাইসেন্স ইস্যুর অপেক্ষায় নেই।",
        "This application is not waiting for its licence.",
    ),
    "MFR_QUOTA_REQUIRED": (
        "অনুমোদিত যানবাহনের সংখ্যা (কোটা) দিন।",
        "Give the number of vehicles allowed (the quota).",
    ),
    "MFR_QUOTA_FIXED": (
        "কমিটি কোটা {quota} নির্ধারণ করেছে; ইস্যুর সময় বদলানো যাবে না।",
        "The committee set the quota to {quota}; it cannot be changed at issue.",
    ),
    "MFR_LOGIN_EMAIL_TAKEN": (
        "প্রতিষ্ঠানের লগইনের ইমেইলটি আগে থেকেই কোনো অ্যাকাউন্টে আছে। অন্য ইমেইল দিন।",
        "The company login email already belongs to an account. Give another one.",
    ),
    "MFR_HORN_HIGH": (
        "হর্ন {limit} ডেসিবেলের বেশি হতে পারবে না।",
        "The horn cannot be rated above {limit} dB.",
    ),
    "MANUFACTURER_LICENCE_REQUIRED": (
        "প্রস্তুতকারকের লাইসেন্স নম্বর ও মেয়াদ দিতে হবে।",
        "The manufacturer's licence number and expiry date are required.",
    ),
    "MANUFACTURER_LICENCE_INVALID": (
        "প্রস্তুতকারকের লাইসেন্সের মেয়াদ শেষ বা স্থগিত; চেসিস যোগ বা জমা দেওয়া যাবে না।",
        "The manufacturer's licence has expired or is suspended; "
        "chassis cannot be added or submitted.",
    ),
    "CAPACITY_IN_USE": (
        "{seats} আসনের মডেল বা চেসিস আছে, তাই এটি বাদ দেওয়া যাবে না।",
        "There are models or chassis with {seats} seats, so this capacity cannot be removed.",
    ),
    "SEATS_NOT_ALLOWED": (
        "এই প্রস্তুতকারকের জন্য {seats} আসনের অনুমতি নেই।",
        "This manufacturer is not allowed to build {seats}-seat vehicles.",
    ),
    "CHASSIS_MODEL_UNKNOWN": (
        "মডেলটি আপনার প্রতিষ্ঠানের অনুমোদিত মডেল তালিকায় নেই; আগে মডেল অনুমোদনের আবেদন করুন।",
        "This model is not among your approved models; apply for the model first.",
    ),
    "CHASSIS_SEATS_MISMATCH": (
        "চেসিসের আসন সংখ্যা মডেলের আসন সংখ্যার সমান হতে হবে।",
        "The chassis seats must equal the seats of its model.",
    ),
    "CHASSIS_RATING_TOO_HIGH": (
        "{what_bn} সীমা {limit} ছাড়িয়ে গেছে।",
        "The {what_en} is above the limit of {limit}.",
    ),
    "CHASSIS_NOT_EDITABLE": (
        "জমা দেওয়া বা অনুমোদিত চেসিস বদলানো যায় না।",
        "A submitted or approved chassis cannot be changed.",
    ),
    "REVIEW_NOTHING": (
        "এই ধাপে যাচাই বা অনুমোদনের জন্য কোনো চেসিস নেই।",
        "There is no chassis waiting at this step.",
    ),
    "REVIEW_WRONG_STATE": (
        "চেসিস {chassis_no} এই ধাপের জন্য প্রস্তুত নয়।",
        "Chassis {chassis_no} is not waiting at this step.",
    ),
    "REVIEW_NOTE_REQUIRED": (
        "ফেরত, প্রত্যাখ্যান বা অননুমোদনের কারণ লিখতে হবে।",
        "Write the reason for returning, rejecting or disapproving.",
    ),
    "CHASSIS_INCOMPLETE": (
        "জমার আগে সব তথ্য দিতে হবে: {missing}",
        "Complete everything before submitting: {missing}",
    ),
    "CHASSIS_PHOTOS_REQUIRED": (
        "পাঁচটি ছবি লাগবে (সামনে, পেছনে, বাঁ, ডান, চেসিস প্লেট): {missing}",
        "Five photos are needed (front, back, left, right, chassis plate): {missing}",
    ),
    "SUBMIT_NOTHING": (
        "জমা দেওয়ার মতো খসড়া চেসিস নেই।",
        "There is no draft chassis to submit.",
    ),
    "IMPORT_ZIP_INVALID": (
        "ছবির ZIP ফাইলটি পড়া যায়নি বা সীমা ছাড়িয়েছে।",
        "The images ZIP could not be read or is over the limit.",
    ),
    "MANUFACTURER_NOT_FOUND": ("প্রস্তুতকারক খুঁজে পাওয়া যায়নি।", "Manufacturer not found."),
    "PHOTO_FILE_INVALID": (
        "ছবির ফাইলটি সঠিক নয়। যানবাহনের ছবি হিসেবে আপলোড করুন।",
        "The photo file is not valid. Upload it as a vehicle photo.",
    ),
    "ASSIGNMENT_VEHICLE_SHIFT_TAKEN": (
        "এই যানবাহনে {shift} শিফটে আগেই একজন চালক আছেন।",
        "This vehicle already has a driver for the {shift} shift.",
    ),
    "ASSIGNMENT_DRIVER_SHIFT_TAKEN": (
        "এই চালক {shift} শিফটে অন্য যানবাহনে নিযুক্ত আছেন।",
        "This driver is already assigned to another vehicle for the {shift} shift.",
    ),
    "ASSIGNMENT_FULL_CONFLICT_VEHICLE": (
        "পূর্ণ দিনের নিয়োগ এই যানবাহনের দিন বা রাতের নিয়োগের সঙ্গে মেলে না।",
        "A full-day assignment conflicts with a day or night assignment on this vehicle.",
    ),
    "ASSIGNMENT_FULL_CONFLICT_DRIVER": (
        "এই চালকের অন্য যানবাহনে নিয়োগের সঙ্গে এই শিফট মেলে না।",
        "This shift conflicts with the driver's assignment on another vehicle.",
    ),
    "ASSIGNMENT_NOT_FOUND": ("নিয়োগ খুঁজে পাওয়া যায়নি।", "Assignment not found."),
    "ASSIGNMENT_NOT_ACTIVE": (
        "এই নিয়োগ ইতিমধ্যে শেষ হয়েছে।",
        "This assignment has already ended.",
    ),
    "OWNERSHIP_TRANSFER_NOT_AVAILABLE": (
        "মালিকানা হস্তান্তর পরবর্তী ধাপে আসছে।",
        "Ownership transfer arrives in a later step.",
    ),
    "GATE_GARAGE_APPROVED": (
        "যানবাহনের গ্যারেজটি অনুমোদিত নয়। আগে গ্যারেজ অনুমোদন করুন অথবা অনুমোদিত গ্যারেজ নির্ধারণ করুন।",
        "The vehicle's garage is not approved. Approve it first, or assign an approved one.",
    ),
    "ISSUANCE_GARAGE_NOT_APPROVED": (
        "যানবাহনের গ্যারেজটি অনুমোদিত নয় বলে নিবন্ধন ইস্যু করা যায়নি।",
        "The registration cannot be issued: the vehicle's garage is not approved.",
    ),
    "GARAGE_PHOTO_INVALID": (
        "গ্যারেজের ছবিটি গ্রহণ করা যায়নি। একটি ছবি গ্যারেজের ছবি হিসেবে আপলোড করুন।",
        "This garage photo cannot be used. Upload a picture as a garage photo.",
    ),
    "GARAGE_NOT_FOUND": ("গ্যারেজ খুঁজে পাওয়া যায়নি।", "Garage not found."),
    "GARAGE_NOT_USABLE": (
        "বন্ধ বা স্থগিত গ্যারেজে যানবাহন নিযুক্ত করা যায় না।",
        "A vehicle cannot be assigned to a closed or suspended garage.",
    ),
    "GARAGE_AT_CAPACITY": (
        "গ্যারেজ পূর্ণ হলে নতুন যানবাহন সংযুক্ত করা যায় না।",
        "A garage at capacity cannot be assigned a new vehicle.",
    ),
    "GARAGE_LICENCE_INACTIVE": (
        "লাইসেন্সবিহীন বা স্থগিত গ্যারেজ বেছে নেওয়া যায় না।",
        "A garage without a live licence cannot be chosen.",
    ),
    "GARAGE_CREATION_RETIRED": (
        "গ্যারেজ হাতে তৈরি করা যায় না; এটি লাইসেন্সের মাধ্যমে তৈরি হয়।",
        "A garage cannot be created by hand; it is created through a licence.",
    ),
    "PLACE_NOT_FOUND": ("স্থানটি খুঁজে পাওয়া যায়নি।", "Place not found."),
    "LOCATION_INVALID": (
        "অবস্থান (অক্ষাংশ ও দ্রাঘিমাংশ) সঠিক নয়।",
        "The location (latitude and longitude) is not valid.",
    ),
    "WARD_NOT_FOUND": (
        "এই অবস্থানের ওয়ার্ড পাওয়া যায়নি; ওয়ার্ড বেছে নিন।",
        "No ward was found for this location; choose a ward.",
    ),
    "WARD_OVERRIDE_REASON_REQUIRED": (
        "মানচিত্রে শনাক্ত ওয়ার্ডের বদলে অন্য ওয়ার্ড বাছলে কারণ লিখুন।",
        "Give a reason to choose a ward other than the one detected on the map.",
    ),
    "STEP_INVALID": (
        "আবেদনের কিছু ধাপে ভুল বা অসম্পূর্ণ তথ্য আছে।",
        "Some steps of the application have errors or missing information.",
    ),
    "APPLICATION_NOT_FOUND": ("আবেদন খুঁজে পাওয়া যায়নি।", "Application not found."),
    "APPLICATION_NOT_DRAFT": (
        "শুধু খসড়া আবেদন বদলানো যায়।",
        "Only a draft application can be changed.",
    ),
    "APPLICATION_TYPE_INVALID": (
        "কাউন্টারে শুধু নতুন নিবন্ধন বা বিদ্যমান যানবাহন নিয়মিতকরণের আবেদন নেওয়া যায়।",
        "The counter accepts only new registrations and regularisations.",
    ),
    "STEP_UNKNOWN": ("অজানা ধাপ।", "Unknown step."),
    "FIELD_REQUIRED": ("এই তথ্যটি দিতে হবে।", "This field is required."),
    "FIELD_INVALID": ("এই তথ্যটি সঠিক নয়।", "This value is not valid."),
    "BANGLA_ONLY": (
        "এই ঘরটি বাংলায় লিখুন; ইংরেজি অক্ষর গ্রহণ করা হয় না।",
        "Write this in Bangla; Latin letters are not accepted.",
    ),
    "OWNER_REQUIRED": (
        "মালিক বেছে নিন বা নতুন মালিকের তথ্য দিন।",
        "Choose the owner or enter a new owner.",
    ),
    "VEHICLE_REQUIRED": (
        "যানবাহন বেছে নিন বা নতুন যানবাহনের তথ্য দিন।",
        "Choose a vehicle or enter a new one.",
    ),
    "MODEL_REQUIRED": (
        "নতুন নিবন্ধনে অনুমোদিত মডেল বেছে নিতে হবে।",
        "A new registration needs an approved model.",
    ),
    "ZONE_REQUIRED": ("পরিচালনা অঞ্চল বেছে নিন।", "Choose the operating zone."),
    "GARAGE_REQUIRED": (
        "তালিকা থেকে একটি অনুমোদিত গ্যারেজ বেছে নিন।",
        "Choose an approved garage from the list.",
    ),
    "DRIVER_SHIFTS_INVALID": (
        "সর্বোচ্চ দুটি শিফট: একটি দিন ও একটি রাত, অথবা একটি পূর্ণ দিন।",
        "At most two shifts: one day and one night, or one full-day shift.",
    ),
    "DRIVER_DUPLICATE": (
        "একই ব্যক্তিকে দুইবার চালক দেওয়া যায় না।",
        "The same person cannot be added as a driver twice.",
    ),
    "DOCUMENT_MISSING": ("প্রয়োজনীয় নথি নেই: {doc}।", "A required document is missing: {doc}."),
    "DOCUMENT_FILE_INVALID": (
        "নথির ফাইলটি সঠিক নয়। আবেদনের নথি হিসেবে আপলোড করুন।",
        "The document file is not valid. Upload it as an application document.",
    ),
    "RECEIPT_REQUIRED": ("কাউন্টারের রসিদ নম্বর লিখুন।", "Enter the counter receipt number."),
    "DECLARATION_REQUIRED": (
        "আবেদনকারী ঘোষণাপত্রে স্বাক্ষর করেছেন তা নিশ্চিত করুন।",
        "Confirm that the applicant signed the declaration.",
    ),
    "WARN_OVER_NID_LIMIT": (
        "এই এনআইডিতে {count}টি নিবন্ধন/আবেদন আছে; সীমা {limit}টি।",
        "This NID already has {count} registrations or open applications; the limit is {limit}.",
    ),
    # X2.6: a citizen never sees counts or other cities, only that an officer will check
    "WARN_ONLINE_NEEDS_REVIEW": (
        "এই আবেদনটি একজন কর্মকর্তা বাড়তি যাচাই করবেন।",
        "An officer will check this application more closely.",
    ),
    "WARN_HUB_UNAVAILABLE": (
        "জাতীয় এনআইডি হাবে যোগাযোগ করা যায়নি; অন্য সিটি কর্পোরেশনের সংখ্যা জানা নেই। পরে আবার দেখুন।",
        "The national NID hub could not be reached; other city corporations' counts are unknown. "
        "Check again later.",
    ),
    "WARN_CITIZEN_LINK_UNVERIFIED": (
        "আবেদনকারীর অ্যাকাউন্ট ও এনআইডির সংযোগ এখনও যাচাই হয়নি।",
        "The applicant's account link to the NID has not been verified yet.",
    ),
    "PROFILE_LINK_FAILED": (
        "যাচাই করা যায়নি — নিকটস্থ আঞ্চলিক কার্যালয়ে যোগাযোগ করুন।",
        "Could not verify — please contact your zonal office.",
    ),
    "PROFILE_ALREADY_LINKED": (
        "আপনার প্রোফাইল আগেই সম্পূর্ণ করা হয়েছে।",
        "Your profile has already been set up.",
    ),
    "PROFILE_IDENTITY_LOCKED": (
        "আবেদন জমা দেওয়ার পর পরিচয়ের তথ্য শুধু কার্যালয় বদলাতে পারে।",
        "After an application is submitted only the office can change identity details.",
    ),
    "INVOICE_EMPTY": ("চালানে অন্তত একটি ফি থাকতে হবে।", "An invoice needs at least one fee line."),
    "PAYMENT_CHANNEL_UNAVAILABLE": (
        "এই পরিশোধ মাধ্যম এখন চালু নেই ({channel})।",
        "This payment channel is not available now ({channel}).",
    ),
    "PAYMENT_GATEWAY_ERROR": (
        "পরিশোধ মাধ্যমের সাথে যোগাযোগ করা যায়নি। একটু পরে আবার চেষ্টা করুন।",
        "The payment provider could not be reached. Please try again shortly.",
    ),
    "PAYMENT_NOT_FOUND": ("পরিশোধ পাওয়া যায়নি।", "Payment not found."),
    "PAYMENT_REFERENCE_MISMATCH": (
        "পরিশোধের রেফারেন্স মিলছে না।",
        "The payment reference does not match.",
    ),
    "PAYMENT_CALLBACK_INVALID": (
        "কলব্যাক সঠিক নয়।",
        "The callback is not valid.",
    ),
    "IDEMPOTENCY_KEY_REUSED": (
        "এই আইডেমপোটেন্সি কী অন্য চালানে ব্যবহৃত হয়েছে।",
        "This idempotency key was used for another invoice.",
    ),
    "PAYMENT_AMOUNT_MISMATCH": (
        "পরিমাণ চালানের বকেয়ার সমান হতে হবে ({expected})।",
        "The amount must equal the invoice balance ({expected}).",
    ),
    "BANK_SLIP_INCOMPLETE": (
        "ব্যাংকের নাম ও স্লিপ নম্বর দিন।",
        "Enter the bank name and the slip number.",
    ),
    "BANK_DEPOSIT_PENDING": (
        "এই চালানে একটি ব্যাংক জমা যাচাইয়ের অপেক্ষায় আছে।",
        "A bank deposit for this invoice is already waiting for verification.",
    ),
    "BANK_SLIP_DUPLICATE": (
        "এই ব্যাংকের এই স্লিপ নম্বর আগেই জমা দেওয়া হয়েছে।",
        "This slip number of this bank was already submitted.",
    ),
    "BANK_DEPOSIT_NOT_PENDING": (
        "এটি যাচাইয়ের অপেক্ষায় থাকা ব্যাংক জমা নয়।",
        "This is not a bank deposit waiting for verification.",
    ),
    "PAYMENT_IN_PROGRESS": (
        "এই চালানের একটি পরিশোধ চলছে। একটু পরে আবার চেষ্টা করুন।",
        "A payment for this invoice is already in progress. Try again shortly.",
    ),
    "BANK_SAME_PERSON": (
        "যে স্লিপ লিখেছেন তা নিজে যাচাই করা যাবে না; অন্য একজনকে যাচাই করতে বলুন।",
        "You cannot verify a slip you recorded yourself; ask another person to verify it.",
    ),
    "PAYMENT_NOT_REVERSIBLE": (
        "শুধু সফল পরিশোধ বাতিল করা যায়।",
        "Only a successful payment can be reversed.",
    ),
    "INVOICE_NOT_PAYABLE": (
        "এই চালান এখন পরিশোধযোগ্য নয়।",
        "This invoice cannot be paid now.",
    ),
    "INVOICE_ALREADY_PAID": ("চালানটি আগেই পরিশোধ হয়েছে।", "This invoice is already paid."),
    "INVOICE_PAYMENT_PENDING": (
        "এই চালানের একটি পরিশোধ প্রক্রিয়াধীন; আগে সেটি নিষ্পত্তি করুন।",
        "A payment on this invoice is still being processed; settle it first.",
    ),
    "INVOICE_OF_RENEWAL_YEAR": (
        "এটি নবায়ন বছরের চালান; বাতিল না করে কারণসহ ঐ বছর মওকুফ করুন।",
        "This is the invoice of a renewal year; waive the year with a reason instead.",
    ),
    "REGISTRATION_QR_NOT_LIVE": (
        "বাতিল বা মেয়াদোত্তীর্ণ নিবন্ধনের নতুন কিউআর দেওয়া যায় না।",
        "No new QR code can be issued for a registration that is not live.",
    ),
    "INVOICE_CANCEL_NOT_ALLOWED": (
        "পরিশোধিত বা বাতিল চালান বাতিল করা যায় না।",
        "A paid or cancelled invoice cannot be cancelled.",
    ),
    "FITNESS_FEE_UNPAID": (
        "ফিটনেস পরিদর্শন ফি পরিশোধের আগে পরিদর্শন সম্পন্ন করা যাবে না।",
        "The fitness inspection fee must be paid before the inspection can be completed.",
    ),
    "MOCK_PAY_OFF": (
        "পরীক্ষামূলক পরিশোধ এই পরিবেশে বন্ধ।",
        "Test payment is switched off in this environment.",
    ),
    "CYCLE_NOT_WAIVABLE": (
        "এই বছরের ফি মওকুফ করা যায় না।",
        "This renewal cycle cannot be waived.",
    ),
    "FORM_FEE_NOT_DUE": (
        "এই আবেদনের জন্য ফরম ফি এখন প্রযোজ্য নয়।",
        "The form fee is not due for this application.",
    ),
    "FORM_FEE_NOT_PAID": (
        "ফরম ফি এখনো পরিশোধ হয়নি।",
        "The form fee has not been paid yet.",
    ),
    "FORM_ALREADY_BOUGHT": (
        "এই ফরমের ফি আগেই পরিশোধ হয়েছে।",
        "The fee of this form has already been paid.",
    ),
    "BOOKING_NOT_OPEN": (
        "এখন এই আবেদনের জন্য পরিদর্শনের সময় নেওয়া যায় না। আগে ফিটনেস ফি পরিশোধ করুন।",
        "An inspection time cannot be booked for this application now. Pay the fitness fee first.",
    ),
    "BOOKING_EXISTS": (
        "এই আবেদনের জন্য আগেই একটি বুকিং আছে। সেটি বদলাতে বা বাতিল করতে হবে।",
        "This application already has a booking. Change or cancel it first.",
    ),
    "BOOKING_MODE_OFF": (
        "বর্তমান পদ্ধতিতে এভাবে সময় নেওয়া যায় না।",
        "This way of booking is not allowed by the current booking mode.",
    ),
    "BOOKING_DATES_INVALID": (
        "এক থেকে তিনটি ভিন্ন ভবিষ্যৎ তারিখ দিন।",
        "Give one to three different dates in the future.",
    ),
    "BOOKING_STATE": (
        "বুকিংটি এখন এই অবস্থায় নেই।",
        "The booking is not in a state that allows this.",
    ),
    "DIVISION_UNROUTED": (
        "গ্যারেজের ওয়ার্ড কোনো পুলিশ বিভাগের সাথে যুক্ত নয়। পুলিশ অ্যাডমিনের সাথে যোগাযোগ করুন।",
        "The garage's ward is not mapped to a police division. Contact the police administrator.",
    ),
    "SLOT_FULL": ("এই সময়ের সব আসন ভরে গেছে।", "This slot is full."),
    "SLOT_CLOSED": ("এই সময়টি আর খোলা নেই।", "This slot is no longer open."),
    "SLOT_PAST": ("অতীতের সময় নেওয়া যায় না।", "A time in the past cannot be booked."),
    "SLOT_OTHER_DIVISION": (
        "এই সময়টি অন্য পুলিশ বিভাগের।",
        "This slot belongs to another police division.",
    ),
    "SLOT_HAS_BOOKINGS": (
        "এই সময়ে বুকিং আছে। আগে সেগুলো সরান বা বাতিল করুন।",
        "This slot has bookings. Move or cancel them first.",
    ),
    "BOOKING_PLACE_REQUIRED": (
        "নিশ্চিত করতে একটি সময় বা (স্থান, তারিখ ও সময়) দিন।",
        "To confirm, give a slot or a place with a date and time.",
    ),
    "BOOKING_DATE_NOT_PROPOSED": (
        "নাগরিকের প্রস্তাবিত তারিখগুলোর একটি বেছে নিন।",
        "Choose one of the dates the citizen proposed.",
    ),
    "RECEIPT_NO_USED": (
        "এই কাগজের রসিদ নম্বরে আগেই একটি টাকা নেওয়া হয়েছে।",
        "A payment was already recorded with this paper receipt number.",
    ),
    "RECEIPT_DUPLICATE": (
        "এই কাগজের রসিদ নম্বরে আগেই একটি ফরমের ফি নেওয়া হয়েছে।",
        "A form fee was already taken with this paper receipt number.",
    ),
    "FORM_METHOD_INVALID": (
        "পরিশোধের মাধ্যম হবে কাউন্টার নগদ বা পে অর্ডার।",
        "The payment method must be counter cash or a pay order.",
    ),
    "FORM_BASIC_NAME_REQUIRED": (
        "আবেদনকারীর নাম (বাংলা বা ইংরেজি) লিখুন।",
        "Enter the applicant's name (Bangla or English).",
    ),
    "FORM_BASIC_MOBILE_INVALID": (
        "মোবাইল নম্বর সঠিক নয়।",
        "The mobile number is not valid.",
    ),
    "FORM_BASIC_EMAIL_INVALID": (
        "ইমেইল ঠিকানা সঠিক নয়।",
        "The email address is not valid.",
    ),
    "LEGACY_REMARK_REQUIRED": (
        "কাগজের ফরমের মন্তব্য লিখুন (কমপক্ষে ৫ অক্ষর)।",
        "Write a remark for the paper form (at least 5 characters).",
    ),
    "FORM_NOT_BOUGHT": (
        "আগে ফরম কিনুন; ফরম-১ ফরম কেনার পর পূরণ করা যায়।",
        "Buy the form first; Form-1 can be filled in after the form is bought.",
    ),
    "WITHDRAW_NOT_ALLOWED": (
        "পর্যালোচনা শুরু হওয়ার পর আবেদন প্রত্যাহার করা যায় না।",
        "An application cannot be withdrawn once review has started.",
    ),
    "PROFILE_INCOMPLETE": (
        "আবেদনের আগে আপনার প্রোফাইল সম্পূর্ণ করুন।",
        "Complete your profile before applying.",
    ),
    "NID_NOT_SET": (
        "এই ব্যক্তির এনআইডি নথিভুক্ত নেই।",
        "This person has no NID on record.",
    ),
    "WARN_NID_MISSING": (
        "এনআইডি ছাড়া নথিভুক্ত: এনআইডি-ভিত্তিক সীমা যাচাই করা যাচ্ছে না, পরে এনআইডি যোগ করুন।",
        "Registered without a NID: the per-NID limit cannot be checked; add the NID later.",
    ),
    "GATE_NID_PRESENT": (
        "আবেদনকারীর এনআইডি নথিভুক্ত করা হয়নি।",
        "The applicant's NID has not been recorded.",
    ),
    "GATE_INSPECTION_PASSED": (
        "কোনো উত্তীর্ণ ফিটনেস পরিদর্শন নথিভুক্ত হয়নি।",
        "No passed fitness inspection has been recorded.",
    ),
    "GATE_FITNESS_COUNTERSIGNED": (
        "ট্রাফিক বিভাগ এখনও ফিটনেস সনদ প্রতিস্বাক্ষর করেনি।",
        "The Traffic Division has not countersigned the fitness certificate yet.",
    ),
    "FITNESS_NOT_PENDING": (
        "এই আবেদনের জন্য প্রতিস্বাক্ষরের অপেক্ষায় কোনো ফিটনেস সনদ নেই।",
        "No fitness certificate is waiting for countersignature for this application.",
    ),
    "WARN_DOCUMENT_BLURRY": (
        "একটি নথির ছবি ঝাপসা হতে পারে; পরিষ্কার ছবি দিলে দ্রুত যাচাই হবে।",
        "A document photo may be blurred; a clearer photo is verified faster.",
    ),
    "DOCUMENT_TOO_SMALL": (
        "ছবিটি খুব ছোট ({width} x {height}); কমপক্ষে {min_width} x {min_height} পিক্সেল দিন।",
        "The image is too small ({width} x {height}); "
        "give at least {min_width} x {min_height} pixels.",
    ),
    "DOCUMENT_NOT_IMAGE": (
        "এই নথিটি ছবি (JPEG, PNG বা WebP) হতে হবে।",
        "This document must be an image (JPEG, PNG or WebP).",
    ),
    "WARN_NID_UNVERIFIED": ("এনআইডি এখনও যাচাই হয়নি।", "The NID has not been verified yet."),
    "WARN_DUPLICATE_CHASSIS": (
        "এই চেসিস নম্বরে আগেই একটি যানবাহন আছে।",
        "A vehicle with this chassis number already exists.",
    ),
    "WARN_DUPLICATE_MOTOR": (
        "এই মোটর নম্বরে আগেই একটি যানবাহন আছে।",
        "A vehicle with this motor number already exists.",
    ),
    "WARN_QUOTA_FULL": (
        "এই অঞ্চলের কোটা পূর্ণ হয়েছে ({used}/{quota})।",
        "The quota of this zone is full ({used}/{quota}).",
    ),
    "WARN_MISSING_FITNESS": (
        "ফিটনেস সনদ এখনও নেই (পরিদর্শন পরবর্তী ধাপে)।",
        "No fitness certificate yet (inspection comes later).",
    ),
    "CARD_NOT_FOUND": ("পরিচয়পত্র খুঁজে পাওয়া যায়নি।", "Driver card not found."),
    "CARD_STATUS_INVALID": (
        "পুরোনো কার্ড হারানো বা বাতিল হিসেবে চিহ্নিত করতে হবে।",
        "The old card must be marked as lost or revoked.",
    ),
    "SEARCH_TOO_SHORT": (
        "খুঁজতে কমপক্ষে {min}টি অক্ষর লিখুন।",
        "Type at least {min} characters to search.",
    ),
    "SEARCH_NID_USE_POST": (
        "এনআইডি দিয়ে খোঁজার অনুরোধ ঠিকানায় নয়, বার্তার অংশে পাঠাতে হবে।",
        "A national ID search must be sent in the request body, not in the address.",
    ),
    "TIMELINE_CURSOR_INVALID": (
        "সময়রেখার কার্সর সঠিক নয়।",
        "The timeline cursor is not a valid time.",
    ),
    "TASK_NOT_OPEN": (
        "এই কাজটি আর খোলা নেই।",
        "This task is no longer open.",
    ),
    "TASK_NOT_ELIGIBLE": (
        "এই কাজে সিদ্ধান্ত দেওয়ার অধিকার আপনার নেই।",
        "You are not eligible to act on this task.",
    ),
    "TASK_CLAIMED_BY_OTHER": (
        "কাজটি অন্য একজন দাবি করেছেন।",
        "Another officer has claimed this task.",
    ),
    "STEP_ALREADY_APPROVED_BY_YOU": (
        "এই ধাপে আপনি আগেই অনুমোদন দিয়েছেন; অন্য একজনের অনুমোদন দরকার।",
        "You have already approved this step; someone else must approve as well.",
    ),
    "GATE_FAILED": (
        "অনুমোদনের আগে শর্ত পূরণ করতে হবে: {gate}।",
        "A condition must be met before approving: {gate}.",
    ),
    "GATE_DOCS_VERIFIED": (
        "সব প্রয়োজনীয় নথি যাচাই করা হয়নি।",
        "Not every required document has been verified.",
    ),
    "GATE_FEE_PAID": (
        "ফরম ফি পরিশোধ করা হয়নি।",
        "The form fee has not been paid.",
    ),
    "REJECT_NOT_ALLOWED": (
        "এই ধাপে আবেদন প্রত্যাখ্যান করা যায় না; শুধু শেষ ধাপে করা যায়।",
        "An application can only be rejected at the final step, or where the step allows it.",
    ),
    "REJECT_REASON_REQUIRED": (
        "প্রত্যাখ্যানের কারণ বাংলা ও ইংরেজি উভয় ভাষায় লিখুন (কমপক্ষে {min} অক্ষর)।",
        "Give the reason for rejection in both Bangla and English (at least {min} characters).",
    ),
    "RETURN_REASON_REQUIRED": (
        "ফেরত পাঠানোর কারণ লিখুন।",
        "Give the reason for returning the application.",
    ),
    "CLARIFY_QUESTION_REQUIRED": (
        "আবেদনকারীকে কী জানতে চান তা লিখুন।",
        "Write what you need to ask the applicant.",
    ),
    "CLARIFY_NOT_FOR_LICENCE": (
        "লাইসেন্সের আবেদনে প্রশ্ন করা যায় না। কী ঠিক করতে হবে লিখে সংশোধনের জন্য ফেরত দিন।",
        "A licence application takes no questions. Return it and say what to correct.",
    ),
    "CLARIFICATION_OPEN": (
        "এই কাজে একটি প্রশ্নের উত্তর এখনও বাকি।",
        "A question on this task is still waiting for an answer.",
    ),
    "CLARIFICATION_NOT_FOUND": (
        "প্রশ্নটি খুঁজে পাওয়া যায়নি বা আগেই উত্তর দেওয়া হয়েছে।",
        "The question was not found or has already been answered.",
    ),
    "CLARIFICATION_ANSWER_REQUIRED": (
        "উত্তর লিখুন।",
        "Write an answer.",
    ),
    "ESCALATE_TARGET_INVALID": (
        "যাঁকে পাঠাতে চান তাঁর পদমর্যাদা আপনার চেয়ে উপরে এবং এই অঞ্চলে কর্মরত হতে হবে।",
        "The person must hold a higher-ranked role and cover this zone.",
    ),
    "REASSIGN_TARGET_INVALID": (
        "যাঁকে দিতে চান তিনি এই ধাপের ভূমিকায় এই অঞ্চলে কর্মরত নন।",
        "The person does not hold this step's role in this zone.",
    ),
    "APPLICATION_NOT_RETURNED": (
        "আবেদনটি সংশোধনের জন্য ফেরত নয়।",
        "The application has not been returned for correction.",
    ),
    "NO_APPROVAL_POLICY": (
        "এই ধরনের আবেদনের জন্য কোনো অনুমোদন নীতি চালু নেই।",
        "There is no active approval policy for this type of application.",
    ),
    "POLICY_INVALID": (
        "অনুমোদন নীতিতে ত্রুটি আছে।",
        "The approval policy has problems.",
    ),
    "POLICY_NOT_FOUND": (
        "অনুমোদন নীতি খুঁজে পাওয়া যায়নি।",
        "Approval policy not found.",
    ),
    "POLICY_STEPS_EMPTY": (
        "নীতিতে কমপক্ষে একটি ধাপ থাকতে হবে।",
        "A policy needs at least one step.",
    ),
    "POLICY_NO_DECISION": (
        "ধাপের শৃঙ্খলে একটি চূড়ান্ত সিদ্ধান্তের ধাপ (নিবন্ধিত) থাকতে হবে।",
        "A chain with payment, booking or system stages needs a deciding step that ends in "
        "Registered.",
    ),
    "POLICY_ROLE_UNKNOWN": (
        "ধাপের ভূমিকাটি পাওয়া যায়নি বা বন্ধ।",
        "The step's role does not exist or is inactive.",
    ),
    "POLICY_STEP_NO_INVALID": (
        "ধাপ নম্বর ১ বা তার বেশি পূর্ণসংখ্যা হতে হবে।",
        "The step number must be a whole number from 1.",
    ),
    "POLICY_MODE_INVALID": (
        "ধাপের পদ্ধতি সঠিক নয়।",
        "The step mode is not valid.",
    ),
    "POLICY_SLA_INVALID": (
        "সময়সীমা কমপক্ষে ১ কার্যদিবস হতে হবে।",
        "The time limit must be at least 1 working day.",
    ),
    "POLICY_GATE_UNKNOWN": (
        "অজানা শর্ত: {gate}।",
        "Unknown gate: {gate}.",
    ),
    "POLICY_MIN_N_INVALID": (
        "সর্বনিম্ন অনুমোদনকারীর সংখ্যা ১ থেকে ভূমিকাধারীর সংখ্যা ({holders}) এর মধ্যে হতে হবে।",
        "The minimum number of approvers must be from 1 to the number of role holders ({holders}).",
    ),
    "NID_LIMIT_EXCEEDED": (
        "এই এনআইডিতে সর্বোচ্চ সংখ্যক ({limit}) নিবন্ধন আছে ({count}/{limit}); আর নতুন নিবন্ধন করা যাবে না।",
        "This NID already holds the maximum number of registrations ({count}/{limit}); "
        "no further registration is allowed.",
    ),
    "QUOTA_FULL": (
        "এই অঞ্চলের কোটা পূর্ণ ({used}/{quota})।",
        "The zone quota is full ({used}/{quota}).",
    ),
    # X2.6: the other licence kinds and the national hub
    "NID_KIND_LIMIT_EXCEEDED": (
        "এই এনআইডিতে সর্বোচ্চ সংখ্যক {kind_bn} আছে ({count}/{limit}); নতুন আবেদন নেওয়া যাবে না।",
        "This NID already holds the most {kind_en} allowed ({count}/{limit}); "
        "no further application is allowed.",
    ),
    "NID_HUB_UNAVAILABLE": (
        "জাতীয় এনআইডি হাবে এখন যোগাযোগ করা যাচ্ছে না, তাই এনআইডি-প্রতি সীমা যাচাই করা যায়নি। পরে আবার চেষ্টা করুন।",
        "The national NID hub cannot be reached now, so the per-NID limit could not be checked. "
        "Try again later.",
    ),
    "NID_LIMIT_ACK_REQUIRED": (
        "এনআইডি সীমা সতর্কতা পর্যালোচনার নিশ্চয়তা ও মন্তব্য দিন।",
        "Confirm that you reviewed the NID limit warning and add a comment.",
    ),
    "GATE_NID_LIMIT_OK": (
        "এনআইডি-প্রতি নিবন্ধনের সীমা পূর্ণ।",
        "The per-NID registration limit is reached.",
    ),
    "GATE_QUOTA_AVAILABLE": (
        "অঞ্চলের কোটা পূর্ণ।",
        "The zone quota is full.",
    ),
    "GATE_VISIT_DONE": (
        "একটি পরিদর্শন সম্পন্ন হিসেবে লেখা থাকতে হবে এবং কোনো পরিদর্শন বাকি থাকা চলবে না।",
        "A visit must be recorded as done, with none still booked.",
    ),
    "GATE_CHECKLISTS_PASSED": (
        "পরিদর্শন সম্পন্ন হওয়ার পর সব চেকলিস্ট স্বাক্ষরিত ও উত্তীর্ণ থাকতে হবে "
        "(কমিটির আবেদনে কমিটির সদস্যের স্বাক্ষর)।",
        "With the visit done, every checklist must be signed and passed "
        "(by a committee member where a committee decides).",
    ),
    "GATE_EXAM_SETTLED": (
        "পরীক্ষা শেষ হতে হবে: উত্তীর্ণ হতে হবে অথবা সব সুযোগ শেষ হতে হবে।",
        "The exam must be settled: passed, or every attempt used up.",
    ),
    "MFR_LOGIN_EMAIL_FIXED": (
        "প্রতিষ্ঠানের যোগাযোগের ইমেইলটি ব্যবহারযোগ্য; অন্য ইমেইল দেওয়া যাবে না।",
        "The company contact email can be used, so no other address can be given.",
    ),
    "MFR_FEE_NOT_PAID": (
        "লাইসেন্স ফি পরিশোধিত অবস্থায় নেই (ফেরত বা বাতিল হয়েছে)। ফি পরিশোধের পর ইস্যু করুন।",
        "The licence fee is no longer paid (reversed or refunded). Issue after it is paid.",
    ),
    "COMMITTEE_QUOTA_REQUIRED": (
        "অনুমোদনের সাথে অনুমোদিত যানবাহনের সংখ্যা (কোটা) দিন।",
        "Give the number of vehicles allowed (the quota) with the approval.",
    ),
    "APPEAL_GROUNDS_REQUIRED": ("আপিলের কারণ লিখুন।", "State the grounds of the appeal."),
    "APPEAL_EXISTS": (
        "এই আবেদনের বিরুদ্ধে আপিল আগেই করা হয়েছে; আর আপিল করা যাবে না।",
        "An appeal has already been filed for this application; there is no second appeal.",
    ),
    "APPEAL_NOT_REJECTED": (
        "শুধু প্রত্যাখ্যাত আবেদনের বিরুদ্ধে আপিল করা যায়।",
        "Only a rejected application can be appealed.",
    ),
    "APPEAL_WINDOW_CLOSED": (
        "আপিলের সময় শেষ হয়েছে ({deadline})।",
        "The appeal window closed on {deadline}.",
    ),
    "APPEAL_FILE_INVALID": (
        "সংযুক্ত ফাইল পাওয়া যায়নি বা আপনার নয়।",
        "An attached file was not found or is not yours.",
    ),
    "APPEAL_DECISION_INVALID": (
        "সিদ্ধান্ত UPHELD বা OVERTURNED হতে হবে।",
        "The decision must be UPHELD or OVERTURNED.",
    ),
    "APPEAL_NOTE_REQUIRED": ("সিদ্ধান্তের কারণ লিখুন।", "Give the reason for the decision."),
    "APPEAL_DECIDED": (
        "এই আপিলের সিদ্ধান্ত আগেই হয়েছে।",
        "This appeal has already been decided.",
    ),
    "APPEAL_NOT_OPEN": (
        "এই আপিল এখন নিষ্পত্তির জন্য খোলা নেই।",
        "This appeal is not open for a decision.",
    ),
    "APPEAL_NOT_ALLOWED": (
        "আপিল নিষ্পত্তির অনুমতি আপনার নেই।",
        "You may not decide appeals.",
    ),
    "APPEAL_RANK_TOO_LOW": (
        "আপনার পদমর্যাদা প্রত্যাখ্যানকারীর চেয়ে উচ্চতর নয়; আপিল নিষ্পত্তি করা যাবে না।",
        "Your role is not senior to the person who rejected; you cannot decide this appeal.",
    ),
    "LETTER_NOT_REJECTED": (
        "শুধু প্রত্যাখ্যাত আবেদনের নোটিশ তৈরি করা যায়।",
        "A rejection letter exists only for a rejected application.",
    ),
    "OWNERSHIP_NOT_FOUND": (
        "যানবাহনের বর্তমান মালিক পাওয়া যায়নি।",
        "The vehicle has no current owner.",
    ),
    "OWNERSHIP_SAME_OWNER": (
        "নতুন মালিক ও বর্তমান মালিক একই ব্যক্তি।",
        "The new owner is the current owner.",
    ),
    "REGISTRATION_NOT_LIVE": (
        "নিবন্ধনটি সক্রিয় বা স্থগিত নয়।",
        "The registration is not active or suspended.",
    ),
    "REQUEST_TYPE_INVALID": (
        "এই ধরনের অনুরোধ নিবন্ধন থেকে করা যায় না।",
        "This request type cannot be made from a registration.",
    ),
    "OWNER_CHANGE_NOTHING_TO_CHANGE": (
        "নিবন্ধন বা মালিকের কোনো তথ্য পরিবর্তন করতে হবে।",
        "Nothing to change for the owner data change.",
    ),
    "VEHICLE_CHANGE_NOTHING_TO_CHANGE": (
        "যানবাহনের কোনো তথ্য পরিবর্তন করতে হবে।",
        "Nothing to change for the vehicle data change.",
    ),
    "VEHICLE_CHANGE_INVALID_BATTERY": (
        "ব্যাটারির বিবরণ সঠিক নয়।",
        "The battery details are not valid.",
    ),
    "DRIVER_CHANGE_DRIVER_NOT_FOUND": (
        "এই এনআইডিতে কোনো ব্যক্তি পাওয়া যায়নি। অফিসে চালককে নিবন্ধন করান।",
        "No person was found for this NID. Register the driver at the office first.",
    ),
    "DRIVER_CHANGE_NOT_ASSIGNED": (
        "এই চালক এই যানবাহনে নিযুক্ত নন।",
        "This driver is not assigned to this vehicle.",
    ),
    "OWNER_CHANGE_INVALID_VALUE": (
        "এই ঘরের তথ্য সঠিক নয় ({field})।",
        "The value of this field is not valid ({field}).",
    ),
    "OWNER_CHANGE_BANGLA_ONLY": (
        "এই ঘরটি বাংলায় লিখুন ({field})।",
        "Write this field in Bangla ({field}).",
    ),
    "REQUEST_DOCUMENT_UNKNOWN": (
        "এই অনুরোধে এই কাগজটি লাগে না ({key})।",
        "This request does not take this document ({key}).",
    ),
    "DRIVER_CHANGE_ACTION_REQUIRED": (
        "অ্যাকশন ADD বা REMOVE হতে হবে।",
        "The driver change action must be ADD or REMOVE.",
    ),
    "DRIVER_CHANGE_DRIVER_AND_SHIFT_REQUIRED": (
        "চালক এবং শিফট উভয়ই দরকার।",
        "Both the driver and the shift are required.",
    ),
    "DRIVER_CHANGE_DRIVER_REQUIRED": (
        "চালকের আইডি দরকার।",
        "The driver id is required.",
    ),
    "DRIVER_CHANGE_INVALID_SHIFT": (
        "শিফট সঠিক নয়।",
        "The shift is not valid.",
    ),
    "APPLICATION_NOT_APPROVED": (
        "অনুরোধটি অনুমোদিত হয়নি।",
        "The application is not approved.",
    ),
    "ACTIVE_LICENCE_EXISTS": (
        "এই চালকের ওপর থেকে একটি সক্রিয় লাইসেন্স ইতিমধ্যে আছে।",
        "An active licence already exists for this driver.",
    ),
    "DRIVER_PROFILE_NOT_FOUND": (
        "চালক প্রোফাইল পাওয়া যায়নি।",
        "Driver profile not found.",
    ),
    "LICENCE_NOT_FOUND": (
        "সক্রিয় লাইসেন্স পাওয়া যায়নি।",
        "No active licence found.",
    ),
    "REQUEST_REASON_REQUIRED": ("কারণ লিখুন।", "A reason is required."),
    "REQUEST_REASON_INVALID": (
        "কারণ হারানো (LOST) বা ক্ষতিগ্রস্ত (DAMAGED) হতে হবে।",
        "The reason must be LOST or DAMAGED.",
    ),
    "REQUIRED_ITEM_MISSING": (
        "অবশ্যক নথি অনুপস্থিত: {item}",
        "Required item missing: {item}",
    ),
    "FITNESS_RENEWAL_TOO_EARLY": (
        "ফিটনেস নবায়ন এখনও শুরু করা যায় না। {opens_on} তারিখ থেকে শুরু করা যাবে।",
        "The fitness renewal cannot be started yet. It opens on {opens_on}.",
    ),
    "TRANSFER_NEW_OWNER_REFUSED": (
        "এই তথ্যে অনলাইনে হস্তান্তর করা যাচ্ছে না। কাউন্টারে যোগাযোগ করুন।",
        "The transfer cannot be started online with these details. Please visit the counter.",
    ),
    "FORM1_NOT_FOR_THIS_REQUEST": (
        "এই ধরনের অনুরোধের কোনো ফরম-১ নেই।",
        "This kind of request has no Form-1.",
    ),
    "GATE_REGISTRATION_LIVE": (
        "নিবন্ধনটি আর সক্রিয় নয়; অনুরোধটি প্রত্যাখ্যান করুন।",
        "The registration is no longer active; reject the request.",
    ),
    "GATE_REQUEST_OWNER_UNCHANGED": (
        "অনুরোধের পর মালিকানা বদলেছে; অনুরোধটি প্রত্যাখ্যান করুন।",
        "The owner has changed since this request was made; reject the request.",
    ),
    "GATE_TRANSFER_ALLOWED": (
        "এখন নতুন মালিকের নামে হস্তান্তর করা যায় না (একই ব্যক্তি, অথবা এনআইডি সীমা পূর্ণ)।",
        "The transfer to the new owner cannot be made now (same person, or the NID limit is full).",
    ),
    "GATE_NAME_PROOF_VERIFIED": (
        "নাম পরিবর্তনের প্রমাণপত্র সংযুক্ত করে যাচাইকৃত চিহ্নিত করতে হবে।",
        "The document proving the new name must be attached and marked verified.",
    ),
    "REQUEST_OWNER_CHANGED": (
        "অনুরোধের পর মালিকানা বদলেছে; অনুরোধটি প্রত্যাখ্যান করুন।",
        "The owner has changed since this request was made; reject the request.",
    ),
    "OWNER_CHANGE_NAME_PROOF_REQUIRED": (
        "নাম পরিবর্তনের জন্য প্রমাণপত্র সংযুক্ত করুন।",
        "Attach a document proving the new name.",
    ),
    "GATE_HANDED_OVER": (
        "নথি এখনও হস্তান্তর হয়নি। মালিকের কোড দিয়ে হস্তান্তর সম্পন্ন করুন।",
        "The documents have not been handed over yet. Finish the handover with the owner's code.",
    ),
    "HANDOVER_NOT_READY": (
        "এই নিবন্ধনের নথি এখন হস্তান্তরের জন্য প্রস্তুত নয়।",
        "The documents of this registration are not ready to be handed over.",
    ),
    "HANDOVER_DONE": (
        "এই নিবন্ধনের নথি আগেই হস্তান্তর হয়েছে।",
        "The documents of this registration were already handed over.",
    ),
    "HANDOVER_STARTED": (
        "হস্তান্তর শুরু হয়েছে। কোড যাচাই করুন, নতুন কোড পাঠান বা বাতিল করুন।",
        "A handover is already open. Verify the code, send a new one or cancel it.",
    ),
    "HANDOVER_NO_CONTACT": (
        "মালিকের এই মাধ্যমে কোনো যোগাযোগের তথ্য নেই। অন্য মাধ্যম বেছে নিন।",
        "The owner has no contact recorded for this channel. Choose the other one.",
    ),
    "HANDOVER_LOCKED": (
        "ভুল কোড অনেকবার দেওয়া হয়েছে, তাই এই হস্তান্তর বন্ধ হয়েছে। নতুন হস্তান্তর শুরু করুন।",
        "Too many wrong codes: this handover is closed. Start a new one.",
    ),
    "HANDOVER_NOT_OPEN": (
        "এই হস্তান্তর আর চালু নেই।",
        "This handover is no longer open.",
    ),
    "HANDOVER_ITEMS_INVALID": (
        "কমপক্ষে একটি নথি বা অন্য বস্তু বেছে নিন; ছাপা না হওয়া নথি বাছা যাবে না।",
        "Choose at least one item or write another one; a document that is not printed yet "
        "cannot be chosen.",
    ),
    "CITIZEN_DOWNLOAD_OFF": (
        "এই নথি {city_short_bn} ডেস্ক থেকে সংগ্রহ করতে হবে; অনলাইনে ডাউনলোড করা যায় না।",
        "This document is collected at the {city_short_en} desk; it cannot be downloaded online.",
    ),
    "REFUND_APPEAL_OPEN": (
        "আপিলের সময় শেষ না হওয়া পর্যন্ত বা আপিল নিষ্পত্তি না হওয়া পর্যন্ত এই টাকা ফেরত দেওয়া যাবে না।",
        "This fee cannot be given back while the applicant can still appeal or an appeal "
        "is waiting.",
    ),
    "REG_FEE_CAPACITY_UNKNOWN": (
        "গাড়ির আসন সংখ্যা জানা নেই, তাই নিবন্ধন ফি নির্ধারণ করা যায় না। আবেদনের গাড়ির তথ্য ঠিক করুন।",
        "The number of seats is not known, so the registration fee cannot be chosen. "
        "Correct the vehicle details of the application.",
    ),
    "GARAGE_CHANGE_STATE": (
        "এই অবস্থায় গ্যারেজ বদলানো যায় না। আবেদন {city_short_bn} যাচাই বা চূড়ান্ত অনুমোদনের অপেক্ষায় থাকতে হবে।",
        "The garage cannot be changed in this status. The application must be under {city_short_en} "  # noqa: E501
        "verification or awaiting final approval.",
    ),
    "GARAGE_CHANGE_SAME": (
        "এটিই আবেদনের বর্তমান গ্যারেজ।",
        "This is already the garage of the application.",
    ),
    "REINSPECTION_BOOKING_REQUIRED": (
        "ব্যর্থ পরিদর্শনের পর আবেদনকারীকে আবার সময় বুক করতে হবে এবং পুলিশকে তা নিশ্চিত করতে হবে।",
        "After a failed inspection the applicant must book a new time and the police must "
        "confirm it.",
    ),
    "FITNESS_RENEWAL_NO_POLICY": (
        "ফিটনেস নবায়নের কোনো সক্রিয় প্রক্রিয়া নেই। প্রশাসককে জানান।",
        "No fitness-renewal process is active. Tell the administrator.",
    ),
    "REQUEST_OPEN_EXISTS": (
        "এই নিবন্ধনের জন্য একই ধরনের একটি আবেদন চলমান।",
        "An application of this type is already open for this registration.",
    ),
    "TRANSFER_NEW_OWNER_REQUIRED": (
        "নতুন মালিক নির্বাচন করুন।",
        "Choose the new owner.",
    ),
    "TRANSFER_NEW_OWNER_NOT_FOUND": (
        "নতুন মালিক {city_short_bn}-এ নিবন্ধিত নন; কাউন্টারে তাকে আগে নিবন্ধন করুন।",
        "The new owner is not registered with {city_short_en}; register them at the counter first.",
    ),
    "TRANSFER_CONSENT_REQUIRED": (
        "বর্তমান মালিকের স্বাক্ষরিত সম্মতিপত্র সংযুক্ত করুন।",
        "Attach the current owner's signed consent.",
    ),
    "WARN_FEE_PENDING_DSCC": (
        "এই আবেদনের ফি এখনও {city_short_bn} নির্ধারণ করেনি; ফি পরে নেওয়া হবে।",
        "{city_short_en} has not decided the fee for this application yet; it will be billed later.",  # noqa: E501
    ),
    "NOTIFY_EVENT_UNKNOWN": ("অজানা ইভেন্ট।", "Unknown event."),
    "NOTIFY_AUDIENCE_UNKNOWN": ("অজানা প্রাপক।", "Unknown recipient."),
    "NOTIFY_DEV_ONLY": (
        "এই পাতা শুধু পরীক্ষামূলক এসএমএস ব্যবস্থায় পাওয়া যায়।",
        "This page exists only while the mock SMS provider is used.",
    ),
    "NOTIFY_NOT_RESENDABLE": (
        "অ্যাপের ভেতরের বিজ্ঞপ্তি আবার পাঠানো যায় না।",
        "In-app notifications cannot be resent.",
    ),
    "ISSUANCE_NO_ZONE": (
        "আবেদন বা যানবাহনের কোনো অপারেটিং অঞ্চল নেই।",
        "The application and the vehicle have no operating zone.",
    ),
    "ISSUANCE_NOT_APPROVED": (
        "শুধু অনুমোদিত আবেদনের নিবন্ধন ইস্যু করা যায়।",
        "Only an approved application can be issued a registration.",
    ),
    "ISSUANCE_ALREADY_REGISTERED": (
        "এই যানবাহনের একটি সক্রিয় নিবন্ধন আগেই আছে।",
        "This vehicle already has a live registration.",
    ),
    "ISSUANCE_NO_OWNER": (
        "যানবাহনের বর্তমান মালিক পাওয়া যায়নি।",
        "The vehicle has no current owner.",
    ),
    "ISSUANCE_NO_BLUE_BOOK": (
        "ব্লু-বুকের রেকর্ড নেই।",
        "The registration has no Blue Book record.",
    ),
    "COUNTERSIGN_NOT_ALLOWED": (
        "প্রতিস্বাক্ষর বা বাতিলের অনুমতি আপনার নেই।",
        "You may not countersign, refuse or revoke fitness certificates.",
    ),
    "INSPECTION_ALREADY_OPEN": (
        "এই যানবাহনের একটি পরিদর্শন ইতিমধ্যে চলমান।",
        "An inspection of this vehicle is already open.",
    ),
    "APPLICATION_NOT_FAILED": (
        "এই আবেদনের ফিটনেস ব্যর্থ অবস্থায় নেই।",
        "This application is not in the failed-fitness state.",
    ),
    "REINSPECTION_NOT_ALLOWED": (
        "ব্যর্থ হওয়ার পর পুনঃপরিদর্শন এখন অনুমোদিত নয় (পুলিশ সেটিংস)।",
        "A re-inspection after a failure is not allowed (Police settings).",
    ),
    "REINSPECTION_LIMIT": (
        "পুনঃপরিদর্শনের সর্বোচ্চ সংখ্যা ({max}) শেষ হয়েছে।",
        "The maximum number of re-inspections ({max}) has been used.",
    ),
    "COUNTERSIGN_SAME_OFFICER": (
        "যে কর্মকর্তা পরিদর্শন করেছেন তিনি প্রতিস্বাক্ষর করতে পারবেন না।",
        "The officer who inspected may not countersign.",
    ),
    "COUNTERSIGN_OTHER_DIVISION": (
        "এই পরিদর্শন অন্য পুলিশ বিভাগের; আপনি প্রতিস্বাক্ষর করতে পারবেন না।",
        "This inspection belongs to another police division; you may not countersign it.",
    ),
    "INSPECTION_VERIFICATION_REQUIRED": (
        "পাস করানোর আগে নথি, এনআইডি ও চেসিস মিলানোর তিনটি টিক দিন।",
        "Tick documents, NID and chassis match before passing the inspection.",
    ),
    "INSPECTION_NOT_OPEN": (
        "এই পরিদর্শন আর খোলা নেই।",
        "This inspection is no longer open.",
    ),
    "INSPECTION_INCOMPLETE": (
        "সব আইটেমের ফলাফল লিখুন: {items}।",
        "Record a result for every item: {items}.",
    ),
    "INSPECTION_VALUE_REQUIRED": (
        "পরিমাপকৃত মান লিখুন ({item})।",
        "Enter the measured value ({item}).",
    ),
    "INSPECTION_ITEM_UNKNOWN": (
        "এই চেকলিস্টে এমন কোনো আইটেম নেই।",
        "This checklist has no such item.",
    ),
    "INSPECTION_NO_CHECKLIST": (
        "আজকের জন্য কার্যকর কোনো চেকলিস্ট নেই।",
        "No checklist is in effect today.",
    ),
    "INSPECTION_NO_CENTRE": (
        "কোনো সক্রিয় পরিদর্শন কেন্দ্র নেই।",
        "There is no active inspection centre.",
    ),
    "REINSPECTION_NOT_NEEDED": (
        "পুনঃপরিদর্শনের আগে একটি ব্যর্থ পরিদর্শন বা প্রত্যাখ্যাত সনদ থাকতে হবে।",
        "A re-inspection needs an earlier failed inspection or a refused certificate.",
    ),
    "CERT_NOT_PENDING": (
        "সনদটি প্রতিস্বাক্ষরের অপেক্ষায় নেই।",
        "The certificate is not waiting for countersignature.",
    ),
    "CERT_NOT_REVOCABLE": (
        "এই সনদ বাতিল করা যায় না।",
        "This certificate cannot be revoked.",
    ),
    "CERT_REASON_REQUIRED": (
        "কারণ লিখুন।",
        "Give a reason.",
    ),
    "CHECKLIST_VERSION_EXISTS": (
        "এই সংস্করণের চেকলিস্ট আগেই আছে।",
        "A checklist with this version already exists.",
    ),
    "CHECKLIST_FORM4_ITEMS": (
        "চেকলিস্টে চতুর্থ তফসিলের পাঁচটি আইটেম থাকতে হবে: {codes}।",
        "The checklist must keep the five Schedule IV items: {codes}.",
    ),
    "CHECKLIST_DUPLICATE_CODE": (
        "চেকলিস্টে একই কোড দুইবার আছে: {code}।",
        "The same item code appears twice in the checklist: {code}.",
    ),
    "CHECKLIST_LIMIT_RULE_UNKNOWN": (
        "সীমার নিয়ম '{rule}' চেনা যায়নি।",
        "The limit rule '{rule}' is not known.",
    ),
    "CHECKLIST_DATE_ORDER": (
        "নতুন সংস্করণ চালু হওয়ার তারিখ বর্তমান সংস্করণের তারিখের পরে হতে হবে।",
        "The new version must start after the version now in force.",
    ),
    "INSPECTION_APPLICATION_MISMATCH": (
        "এই আবেদন এই যানের নয়।",
        "This application does not belong to this vehicle.",
    ),
    "CHECKLIST_ITEMS_INVALID": (
        "চেকলিস্টে কমপক্ষে একটি আইটেম এবং প্রতিটির নাম থাকতে হবে।",
        "A checklist needs at least one item, each with names.",
    ),
    "server_error": ("সার্ভারে একটি ত্রুটি ঘটেছে।", "An unexpected server error occurred."),
    # ---- W2.1 citizen accounts
    "CONTACT_INVALID": (
        "মোবাইল নম্বর (01XXXXXXXXX) বা ইমেইল ঠিকানা সঠিক নয়।",
        "Enter a valid mobile number (01XXXXXXXXX) or email address.",
    ),
    "EMAIL_DISPOSABLE": (
        "এই ইমেইল ঠিকানাটি গ্রহণযোগ্য নয়। স্থায়ী ইমেইল বা মোবাইল নম্বর ব্যবহার করুন।",
        "This email address is not accepted. Use a permanent email or a mobile number.",
    ),
    "OTP_INVALID": (
        "কোডটি সঠিক নয়, মেয়াদ শেষ হয়েছে বা ব্যবহার করা হয়েছে। নতুন কোড নিন।",
        "The code is wrong, expired or already used. Request a new code.",
    ),
    "OTP_TOO_SOON": (
        "নতুন কোডের জন্য {seconds} সেকেন্ড অপেক্ষা করুন।",
        "Wait {seconds} seconds before requesting a new code.",
    ),
    "OTP_RATE_LIMIT": (
        "এক ঘণ্টায় অনেক বেশি কোড চাওয়া হয়েছে। পরে আবার চেষ্টা করুন।",
        "Too many codes were requested in the last hour. Try again later.",
    ),
    "OTP_SMS_OFF": (
        "এখন এসএমএসে কোড পাঠানো বন্ধ আছে। ইমেইল দিয়ে চেষ্টা করুন।",
        "Codes by text message are switched off at the moment. Use an e-mail address.",
    ),
    "ACCOUNT_EXISTS": (
        "এই তথ্যে আগেই অ্যাকাউন্ট আছে। লগইন করুন অথবা পাসওয়ার্ড ভুলে গেলে রিসেট করুন।",
        "An account already exists for this contact. Sign in, or reset the password.",
    ),
    "CONTACT_ALREADY_SET": (
        "আপনার অ্যাকাউন্টে এই ধরনের যোগাযোগের তথ্য আগেই আছে।",
        "Your account already has this kind of contact.",
    ),
    "SET_PASSWORD_LINK_INVALID": (
        "লিংকটির মেয়াদ শেষ হয়েছে বা আগেই ব্যবহার করা হয়েছে। কাউন্টারে নতুন লিংক চান।",
        "This link has expired or was already used. Ask the counter for a new one.",
    ),
    "RELINK_REASON_REQUIRED": (
        "পুনঃসংযোগের কারণ লিখুন।",
        "Give a reason for relinking the account.",
    ),
    "RELINK_TARGET_TAKEN": (
        "এই ব্যক্তি আগেই অন্য অ্যাকাউন্টের সাথে যুক্ত।",
        "This person is already linked to another account.",
    ),
    # ---- W3.1 payees and channels
    "PAYEE_NOT_FOUND": ("প্রাপক (পেয়ি) পাওয়া যায়নি।", "The payee was not found."),
    "INVOICE_MIXED_PAYEES": (
        "এক চালানে দুই প্রাপকের ফি রাখা যায় না।",
        "Fees of two different payees cannot be on one invoice.",
    ),
    "PAYEE_OPERATOR_REQUIRED": (
        "এই চালানের টাকা শুধু প্রাপকের নিজস্ব অপারেটর নথিভুক্ত করতে পারেন।",
        "Only an operator of the payee can record a payment for this invoice.",
    ),
    "PAY_ORDER_INCOMPLETE": (
        "পে অর্ডারের নম্বর, ব্যাংক, শাখা ও তারিখ দিন।",
        "Give the pay order number, bank, branch and date.",
    ),
    "PAY_ORDER_DATE_INVALID": (
        "পে অর্ডারের তারিখ আজকের পরের হতে পারে না।",
        "The pay order date cannot be in the future.",
    ),
    "PAY_ORDER_DUPLICATE": (
        "এই পে অর্ডার আগেই নথিভুক্ত করা হয়েছে।",
        "This pay order has already been recorded.",
    ),
    "CHANNEL_UNKNOWN": ("অজানা পেমেন্ট মাধ্যম।", "Unknown payment channel."),
    # ---- W3.2 refunds, reconciliation, counter day
    "REFUND_NOT_ALLOWED": (
        "এই পরিশোধের ফেরত চাওয়া যায় না।",
        "A refund cannot be asked for this payment.",
    ),
    "REFUND_DISABLED_TREASURY": (
        "সরকারি কোষাগারের ফি ফেরত এখন বন্ধ আছে।",
        "Refunds of the Government treasury's fees are switched off.",
    ),
    "REFUND_NOT_PENDING": (
        "এই ফেরতের অনুরোধের সিদ্ধান্ত আগেই হয়ে গেছে।",
        "This refund request has already been decided.",
    ),
    "REFUND_NOT_APPROVED": (
        "ফেরত অনুমোদিত না হলে টাকা ফেরত নথিভুক্ত করা যায় না।",
        "A refund can be paid out only after it is approved.",
    ),
    "REFUND_SAME_PERSON": (
        "যিনি অনুরোধ করেছেন বা সিদ্ধান্ত দিয়েছেন তিনি এই ধাপটি করতে পারবেন না।",
        "The person who asked for or decided a refund cannot do this step.",
    ),
    "REFUND_METHOD_REQUIRED": (
        "ফেরতের পদ্ধতি ও রেফারেন্স দিন।",
        "Give the payout method and its reference.",
    ),
    "STATEMENT_INVALID": (
        "স্টেটমেন্ট ফাইলটি পড়া যায়নি। কলামগুলো txn_id, amount, date, reference হতে হবে।",
        "The statement could not be read. It needs the columns txn_id, amount, date, reference.",
    ),
    "RECON_LINE_RESOLVED": (
        "এই লাইনটি আগেই নিষ্পত্তি হয়েছে।",
        "This line is already resolved.",
    ),
    "RECON_LINK_INVALID": (
        "এই লাইনের সাথে ওই পরিশোধ মেলানো যাবে না।",
        "That payment cannot be linked to this line.",
    ),
    "RECON_ALREADY_IMPORTED": (
        "এই বিবরণী এই চ্যানেলের জন্য আগেই আমদানি করা হয়েছে।",
        "This statement has already been imported for this channel.",
    ),
    "COUNTER_DAY_CLOSED": (
        "আপনার আজকের কাউন্টার হিসাব বন্ধ হয়ে গেছে। আর নগদ নেওয়া যাবে না।",
        "Your counter day is closed. No more cash can be taken today.",
    ),
    "COUNTER_DAY_NOTE_REQUIRED": (
        "গণনা করা নগদ হিসাবের সাথে না মিললে কারণ লিখুন।",
        "Give a note when the counted cash differs from the system.",
    ),
    "COUNTER_DAY_NOT_CLOSED": (
        "যাচাইয়ের আগে দিনটি বন্ধ করতে হবে।",
        "The day must be closed before it can be verified.",
    ),
    "COUNTER_DAY_SAME_PERSON": (
        "নিজের কাউন্টার দিন নিজে যাচাই করা যায় না।",
        "You cannot verify your own counter day.",
    ),
    # X3.1: the shared licence record
    "NUMBER_PATTERN_INVALID": (
        "নম্বরের বিন্যাস সঠিক নয়। বড় হাতের অক্ষর, অঙ্ক, - ও / এবং {{CITY}}, {{YYYY}}, একটি "
        "{{SEQ:n}} (n = ৩ থেকে ৯) ব্যবহার করুন।",
        "The number pattern is not valid. Use capital letters, digits, - and /, and the tokens "
        "{{CITY}}, {{YYYY}} and exactly one {{SEQ:n}} (n from 3 to 9).",
    ),
    "LICENCE_VALIDITY_INVALID": (
        "লাইসেন্সের মেয়াদ সঠিকভাবে নির্ধারিত নেই (যেমন 12M বা 90D)।",
        "The licence validity setting is not valid (for example 12M or 90D).",
    ),
    "LICENCE_REASON_REQUIRED": ("কারণ লিখুন।", "Give a reason."),
    "LICENCE_STATUS_INVALID": (
        "লাইসেন্সটির বর্তমান অবস্থায় এই কাজ করা যায় না।",
        "This cannot be done to the licence in its current state.",
    ),
    "LICENCE_NOT_VALID": (
        "লাইসেন্সটি বৈধ নয় (মেয়াদ শেষ, স্থগিত, বাতিল বা বন্ধ)।",
        "The licence is not valid (expired, suspended, cancelled or closed).",
    ),
    "LICENCE_QUOTA_FULL": (
        "এই মডেলের অনুমোদিত সংখ্যা পূর্ণ হয়ে গেছে।",
        "The approved number for this model has been used up.",
    ),
    "LICENCE_KIND_INVALID": (
        "এই ধরনের লাইসেন্সে এটি প্রযোজ্য নয়।",
        "This does not apply to this kind of licence.",
    ),
    "LICENCE_HOLDER_REQUIRED": (
        "লাইসেন্সধারী ব্যক্তি বা প্রতিষ্ঠান দিতে হবে।",
        "The licence holder (person or organisation) is required.",
    ),
    # X3.2: licence applications
    "LICENCE_RENEWAL_INVALID": (
        "এই লাইসেন্সের নবায়নের আবেদন করা যাচ্ছে না।",
        "A renewal cannot be started for this licence.",
    ),
    "LICENCE_TYPE_NOT_OPEN": (
        "এই ধরনের আবেদন এখনো অনলাইনে নেওয়া হচ্ছে না।",
        "Applications of this kind are not taken online yet.",
    ),
    "LICENCE_FORM_CLOSED": (
        "ফরমটি এখন খোলা নেই: আগে আবেদন ফি পরিশোধ করুন, অথবা আবেদনটি জমা হয়ে গেছে।",
        "The form is not open: pay the application fee first, or the application was submitted.",
    ),
    "DOCUMENT_KEY_INVALID": (
        "এই আবেদনে এই ধরনের নথি নেওয়া হয় না।",
        "This kind of document is not taken for this application.",
    ),
    "DOCUMENTS_MISSING": (
        "প্রয়োজনীয় নথি যুক্ত করা হয়নি: {keys}",
        "Required documents are missing: {keys}",
    ),
    # X3.3: appointments
    "APPOINTMENT_PURPOSE_INVALID": (
        "এই আবেদনে এই ধরনের অ্যাপয়েন্টমেন্ট হয় না।",
        "This kind of appointment does not apply to this application.",
    ),
    "APPOINTMENT_APPLICATION_NOT_OPEN": (
        "আবেদনটি এখন পর্যালোচনায় নেই।",
        "The application is not under review.",
    ),
    "APPOINTMENT_EXISTS": (
        "এই উদ্দেশ্যে একটি অ্যাপয়েন্টমেন্ট আগেই নির্ধারিত আছে।",
        "An appointment for this purpose is already scheduled.",
    ),
    "APPOINTMENT_NOT_OPEN": (
        "অ্যাপয়েন্টমেন্টটি আর নির্ধারিত অবস্থায় নেই।",
        "The appointment is no longer scheduled.",
    ),
    "APPOINTMENT_SLOT_REQUIRED": (
        "পরীক্ষার জন্য প্রকাশিত সময়সূচি থেকে একটি সময় বেছে নিন।",
        "Pick a published time slot for an exam.",
    ),
    "APPOINTMENT_TIME_REQUIRED": (
        "একটি সময়সূচি অথবা একটি তারিখ দিন, দুটোই নয়।",
        "Give either a time slot or a date, not both.",
    ),
    "APPOINTMENT_DATE_INVALID": (
        "আজ বা ভবিষ্যতের তারিখ দিন; শেষ সময় শুরুর পরে হতে হবে।",
        "Give today or a later date; the end time must be after the start.",
    ),
    "APPOINTMENT_TOO_EARLY": (
        "নির্ধারিত দিনের আগে সম্পন্ন বা অনুপস্থিত চিহ্নিত করা যায় না।",
        "It cannot be marked done or missed before its day.",
    ),
    "APPOINTMENT_OFFICER_INVALID": (
        "নির্বাচিত কর্মকর্তাকে অ্যাপয়েন্টমেন্টে দেওয়া যায় না।",
        "That officer cannot be assigned to an appointment.",
    ),
    "SLOT_OTHER_PURPOSE": (
        "এই স্থানটি এই উদ্দেশ্যে ব্যবহার হয় না।",
        "This place is not used for this purpose.",
    ),
    "SLOT_RANGE_INVALID": (
        "তারিখের পরিসর, বার, সময় ও আসন ঠিকভাবে দিন (একবারে অনধিক {max}টি সময়)।",
        "Give a valid date range, weekdays, times and capacity (at most {max} slots at once).",
    ),
    "PLACE_INVALID": (
        "স্থানের নাম ও অন্তত একটি উদ্দেশ্য দিন।",
        "Give the place's names and at least one purpose.",
    ),
    # X3.3: scored checklists
    "CHECKLIST_KIND_INVALID": (
        "এই আবেদনে এই চেকলিস্ট প্রযোজ্য নয়।",
        "This checklist does not apply to this application.",
    ),
    "CHECKLIST_NO_TEMPLATE": (
        "এই চেকলিস্টের কোনো চালু নমুনা নেই।",
        "There is no current template for this checklist.",
    ),
    "CHECKLIST_TEMPLATE_INVALID": (
        "চেকলিস্টের নমুনা সঠিক নয়। বিস্তারিত (ইংরেজিতে): {why}",
        "The checklist template is not valid: {why}",
    ),
    "CHECKLIST_NOT_SIGNED": (
        "স্বাক্ষর না করা চেকলিস্টের পিডিএফ হয় না।",
        "An unsigned checklist has no PDF.",
    ),
    "CHECKLIST_SIGNED": (
        "স্বাক্ষরিত চেকলিস্ট বদলানো যায় না।",
        "A signed checklist cannot be changed.",
    ),
    "CHECKLIST_TEMPLATE_BUSY": (
        "একই সময়ে আরেকজন এই নমুনা প্রকাশ করেছেন। আবার চেষ্টা করুন।",
        "Someone else published this template at the same moment. Try again.",
    ),
    "CHECKLIST_DRAFT_EXISTS": (
        "এই চেকলিস্টের একটি খসড়া আগেই আছে।",
        "A draft of this checklist already exists.",
    ),
    "CHECKLIST_INCOMPLETE": (
        "বাধ্যতামূলক বিষয় বা ছবি বাকি আছে: {items_bn}",
        "Mandatory answers or photos are missing: {items_en}",
    ),
    "CHECKLIST_ITEM_UNKNOWN": (
        "এই চেকলিস্টে এমন কোনো বিষয় নেই।",
        "The checklist has no such item.",
    ),
    "CHECKLIST_VALUE_INVALID": (
        "মানটি সঠিক নয়: {item_bn}",
        "The value is not valid: {item_en}",
    ),
    "CHECKLIST_PHOTO_INVALID": (
        "ছবিটি গ্রহণযোগ্য নয়। নিজের আপলোড করা ছবি দিন।",
        "The picture cannot be used. Attach a picture you uploaded.",
    ),
    "LICENCE_ALREADY_HELD": (
        "এর জন্য একটি চালু লাইসেন্স ইতিমধ্যে আছে।",
        "A live licence for this already exists.",
    ),
    # X3.4: licence committees
    "POLICY_LICENCE_SUBMIT": (
        "লাইসেন্সের ধাপক্রম আবেদনকারীর জমা দেওয়ার ধাপ (SUBMIT) দিয়ে শুরু হবে।",
        "A licence chain starts with the applicant's SUBMIT stage.",
    ),
    "POLICY_LICENCE_ISSUE": (
        "লাইসেন্সের ধাপক্রম একটিমাত্র ইস্যু ধাপে (ISSUE_LICENCE) শেষ হবে, তার আগের ধাপ ইস্যুর অপেক্ষায় রাখবে।",
        "A licence chain ends with one ISSUE_LICENCE stage, after a stage that leaves it "
        "awaiting issue.",
    ),
    "POLICY_LICENCE_FEE": (
        "সিদ্ধান্তের পরে লাইসেন্স ফি {fee}-এর পরিশোধ ধাপ থাকতে হবে।",
        "A payment stage for the licence fee {fee} must follow the decision.",
    ),
    "POLICY_LICENCE_STATE": (
        "লাইসেন্সের ধাপে শুধু লাইসেন্স আবেদনের অবস্থা দেওয়া যায়।",
        "A licence stage takes only the statuses of a licence application.",
    ),
    "POLICY_COMMITTEE_STEP": (
        "কমিটির ধাপে কোনো রোল থাকে না এবং কোড হবে COMMITTEE_DOCUMENTS, COMMITTEE_POST_VISIT বা "
        "COMMITTEE_MODEL।",
        "A committee step has no role and its code is COMMITTEE_DOCUMENTS, COMMITTEE_POST_VISIT "
        "or COMMITTEE_MODEL.",
    ),
    "POLICY_MODEL_COMMITTEE": (
        "মডেল অনুমোদনের চেইনে একটি কমিটির ধাপ থাকতে হবে (কোটা সভাপতি নির্ধারণ করেন)।",
        "A model approval chain needs a committee step (the chair sets the quota).",
    ),
    "POLICY_COMMITTEE_TYPE": (
        "কমিটির ধাপ শুধু প্রস্তুতকারক লাইসেন্স ও মডেল অনুমোদনে থাকে।",
        "Committee steps belong only to manufacturer licences and model approvals.",
    ),
    "COMMITTEE_INVALID": (
        "কমিটির বাংলা ও ইংরেজি নাম এবং উদ্দেশ্য দিন।",
        "Give the committee a Bangla and an English name and a purpose.",
    ),
    "COMMITTEE_PURPOSE_TAKEN": (
        "এই উদ্দেশ্যে আরেকটি চালু কমিটি আছে।",
        "Another committee for this purpose is active.",
    ),
    "COMMITTEE_PURPOSE_FIXED": (
        "পর্যায় থাকা কমিটির উদ্দেশ্য বদলানো যায় না।",
        "The purpose of a committee with rounds cannot change.",
    ),
    "COMMITTEE_HAS_OPEN_ROUNDS": (
        "কমিটির খোলা পর্যায় আছে। আগে সেগুলোর সিদ্ধান্ত দিন।",
        "The committee has open rounds. They must be decided first.",
    ),
    "COMMITTEE_INACTIVE": ("কমিটিটি চালু নয়।", "The committee is not active."),
    "COMMITTEE_USER_INVALID": (
        "ব্যবহারকারীটি এই আসনে বসতে পারেন না (কমিটি, সিটি কর্পোরেশন বা পুলিশের কর্মী এবং কমিটির রোল লাগবে)।",
        "This user cannot take the seat: a Committee, City Corporation or Police user "
        "with a committee role is needed.",
    ),
    "COMMITTEE_SEAT_TAKEN": (
        "ব্যবহারকারী বা পদটি ইতিমধ্যে এই কমিটিতে আছে।",
        "The user, or that office, is already filled in this committee.",
    ),
    "COMMITTEE_SEAT_ENDED": ("আসনটি আগেই শেষ হয়েছে।", "The seat has ended already."),
    "ROUND_NOT_OPEN": ("পর্যায়টি আর খোলা নেই।", "The round is no longer open."),
    "VISIT_BEFORE_DOCUMENTS": (
        "কমিটি নথি অনুমোদন করার পর কারখানা পরিদর্শন সম্পন্ন ও চেকলিস্ট পূরণ করা যায়।",
        "The factory visit and its checklists wait until the committee approves the documents.",
    ),
    "REQUEST_GD_REQUIRED": (
        "হারিয়ে গেলে থানার জিডি নম্বর দিতে হবে।",
        "Give the police GD number for a lost plate or Blue Book.",
    ),
    "ROUND_NOT_CURRENT": (
        "পরিদর্শন শুধু আবেদনের সর্বশেষ পর্যায় থেকে (চালু কমিটির) নির্ধারণ করা যায়।",
        "The visit is set only from the application's latest round, of an active committee.",
    ),
    "ROUND_NO_COMMITTEE": (
        "এই পর্যায়ের জন্য কোনো কমিটি এখনো নেই।",
        "No committee has taken this round yet.",
    ),
    "ROUND_NOT_MEMBER": (
        "এই কমিটিতে আপনার সেই দায়িত্ব নেই।",
        "You do not hold that seat in this committee.",
    ),
    "COMMITTEE_REJECT_REASON": (
        "প্রত্যাখ্যানের সিদ্ধান্তে কমপক্ষে {min} অক্ষরের কারণ লিখুন।",
        "Give a reason of at least {min} characters for a rejection.",
    ),
    "VOTE_REMARKS_REQUIRED": (
        "প্রত্যাখ্যান বা ফেরতের ভোটে মন্তব্য দিতে হবে।",
        "A vote to reject or return needs remarks.",
    ),
    "QUORUM_NOT_MET": (
        "কোরাম পূরণ হয়নি: {total} জনের মধ্যে অন্তত {needed} জনের ভোট লাগবে, পড়েছে {voted}।",
        "The quorum is not met: {needed} of {total} members must vote; {voted} have.",
    ),
    "DECISION_REMARKS_REQUIRED": (
        "প্রত্যাখ্যান, ফেরত বা সংখ্যাগরিষ্ঠের বিপরীত সিদ্ধান্তে মন্তব্য দিতে হবে।",
        "A rejection, a return or a decision against the majority needs remarks.",
    ),
    "ROUND_NOT_DECIDED": (
        "সিদ্ধান্ত হওয়ার পরেই এটি করা যায়।",
        "This is possible only after the decision.",
    ),
    "ROUND_CLOSED": ("পর্যায়টি বন্ধ হয়ে গেছে।", "The round is closed."),
    "COMMITTEE_FILE_INVALID": (
        "নথিটি গ্রহণযোগ্য নয়। নিজের আপলোড করা নথি দিন।",
        "The file cannot be used. Attach a file you uploaded.",
    ),
    # ---- X6.1: the driving licence (the learner permit)
    "DL_FORM_INVALID": (
        "ফরমের কিছু তথ্য সঠিক নয়।",
        "Some details in the form are not valid.",
    ),
    "DL_FORM_INCOMPLETE": (
        "জমা দেওয়ার আগে ব্যক্তির ও ঠিকানার তথ্য সংরক্ষণ করুন।",
        "Save the personal and the address details before you submit.",
    ),
    "DL_TOO_YOUNG": (
        "ড্রাইভিং লাইসেন্সের আবেদনের জন্য বয়স কমপক্ষে {min_age} বছর হতে হবে।",
        "An applicant for the driving licence must be at least {min_age} years old.",
    ),
    "DL_FEE_NOT_PAID": (
        "ফি পরিশোধিত হওয়ার আগে লাইসেন্স ইস্যু করা যাবে না।",
        "The licence cannot be issued before the fee is paid.",
    ),
    # ---- X6.2: the driving exam
    "DL_EXAM_NOT_ELIGIBLE": (
        "এই আবেদনের জন্য পরীক্ষা দেওয়ার সুযোগ এখনো হয়নি।",
        "This application cannot yet sit the exam.",
    ),
    "DL_EXAM_ATTEMPTS_EXHAUSTED": (
        "সর্বোচ্চ {max_attempts} বার সুযোগের পর আর পরীক্ষা দেওয়া যাবে না।",
        "The exam cannot be sat again: the maximum of {max_attempts} attempts has been reached.",
    ),
    "DL_EXAM_WAIT_NOT_OVER": (
        "পরবর্তী পরীক্ষার সুযোগের জন্য আরও {wait_days} দিন অপেক্ষা করতে হবে।",
        "The next attempt may be made in {wait_days} days.",
    ),
    "DL_EXAM_PERMIT_EXPIRED": (
        "শিক্ষানবিশ অনুমতিপত্রের মেয়াদ শেষ, তাই পরীক্ষা দেওয়া যাবে না।",
        "The learner permit has expired, so the exam cannot be sat.",
    ),
    "DL_EXAM_PERMIT_ENDS_BEFORE": (
        "শিক্ষানবিশ অনুমতিপত্রটি ওই দিনে বৈধ নয়। মেয়াদের মধ্যে একটি সময় বেছে নিন।",
        "The learner permit is not valid on that day. Choose a slot within its validity.",
    ),
    "DL_EXAM_DATE_INVALID": (
        "পরীক্ষার তারিখ ভবিষ্যতের বা শিক্ষানবিশ অনুমতিপত্রের আগের হতে পারে না।",
        "The exam date cannot be in the future or before the learner permit began.",
    ),
    "DL_EXAM_NOT_BOOKED": (
        "পরীক্ষার সময় নির্ধারিত না হওয়ায় পরীক্ষা দেওয়া যাবে না।",
        "The exam cannot be taken because no time has been set.",
    ),
    "DL_EXAM_ALREADY_RECORDED": (
        "এই পরীক্ষার ফলাফল ইতিমধ্যেই সংরক্ষণ করা হয়েছে।",
        "The result of this exam has already been recorded.",
    ),
    "DL_EXAM_SHEET_WAITS": (
        "স্বাক্ষরিত একটি স্কোরশিটের ফলাফল এখনো লেখা হয়নি। আগে সেই চেষ্টাটি লিখে রাখুন।",
        "A signed score sheet has no recorded result yet. Record that attempt first.",
    ),
    "DL_EXAM_ALREADY_PASSED": (
        "পরীক্ষায় উত্তীর্ণ হওয়ার পর আর পরীক্ষা দেওয়া যাবে না।",
        "The exam cannot be sat again: it has already been passed.",
    ),
    "DL_EXAM_NO_ATTEMPT": (
        "কোনো পরীক্ষার সুযোগ এখনো নেওয়া হয়নি।",
        "No exam attempt has been made yet.",
    ),
    # ---- X6.3: the driving licence (the issue after the exam) and the retirement of the card
    "DRIVER_CARD_RETIRED": (
        "চালক কার্ড আবেদন বন্ধ হয়ে গেছে; এখন থেকে ড্রাইভিং লাইসেন্সের আবেদন করতে হবে।",
        "The driver card application is closed; apply for the driving licence instead.",
    ),
    "APPLICATION_TYPE_RETIRED": (
        "এই ধরনের আবেদন আর নেওয়া হয় না।",
        "Applications of this type are no longer accepted.",
    ),
    "DRIVER_LICENCE_REQUIRED": (
        "গাড়ির সাথে চালক নিয়োগ করতে হলে ওই চালকের বৈধ ড্রাইভিং লাইসেন্স থাকতে হবে।",
        "A driver may be assigned to a vehicle only with a valid driving licence.",
    ),
    # ---- X7.1: the garage and charging point licence (the application and its verification)
    "GAR_FORM_INVALID": (
        "ফরমের কিছু তথ্য সঠিক নয়।",
        "Some details in the form are not valid.",
    ),
    "GAR_FORM_INCOMPLETE": (
        "জমা দেওয়ার আগে ফরমের সব তথ্য সংরক্ষণ করুন।",
        "Save all the sections of the form before you submit.",
    ),
    "GAR_NO_LICENCE_KIND_REQUESTED": (
        "গ্যারেজ না চার্জিং পয়েন্ট — অন্তত একটি আবেদন করতে হবে।",
        "Apply for a garage, a charging point, or both: at least one is needed.",
    ),
    "GAR_WARD_OVERRIDE_REASON_REQUIRED": (
        "ওয়ার্ড বদলানোর কারণ লিখতে হবে।",
        "A reason must be given for changing the ward.",
    ),
    # ---- X7.2: the licence fee and the licences themselves
    "GAR_FEE_NOT_PAID": (
        "ফি পরিশোধিত হওয়ার আগে লাইসেন্স ইস্যু করা যাবে না।",
        "The licence cannot be issued before the fee is paid.",
    ),
    # ---- X10.3 audit (X3.2): every fee of a licence application stands before the issue
    "LICENCE_FEE_NOT_PAID": (
        "আবেদন, নবায়ন বা লাইসেন্স ফি পরিশোধিত না থাকায় লাইসেন্স ইস্যু বা নবায়ন করা যাবে না।",
        "The licence cannot be issued or renewed while an application, renewal or licence fee is "
        "not paid.",
    ),
    # ---- X9.3: citizen account management (officer side)
    "CITIZEN_ACCOUNT_REASON_REQUIRED": (
        "কারণ লিখতে হবে।",
        "A reason must be given.",
    ),
    "CITIZEN_ACCOUNT_RATE_LIMIT": (
        "এক ঘণ্টায় নাগরিক অ্যাকাউন্টে পরিবর্তনের সীমা ({limit}) পূর্ণ হয়েছে। পরে আবার চেষ্টা করুন।",
        "The limit of {limit} citizen-account changes an hour is reached. Try again later.",
    ),
    "CITIZEN_ACCOUNT_NO_CHANGE": (
        "কোনো পরিবর্তন দেওয়া হয়নি।",
        "Nothing was changed.",
    ),
    "CITIZEN_ACCOUNT_CONTACT_TAKEN": (
        "এই মোবাইল বা ইমেইল অন্য অ্যাকাউন্টে আছে।",
        "This mobile or e-mail belongs to another account.",
    ),
    "CITIZEN_ACCOUNT_USERNAME_TAKEN": (
        "এই ইউজারনেম অন্য অ্যাকাউন্টে আছে।",
        "This username belongs to another account.",
    ),
    "CITIZEN_ACCOUNT_USERNAME_INVALID": (
        "ইউজারনেমে ৩ থেকে ৬৪টি ইংরেজি অক্ষর, সংখ্যা, ড্যাশ বা আন্ডারস্কোর থাকবে "
        "এবং এটি মোবাইল বা ইমেইলের মতো হবে না।",
        "A username has 3 to 64 letters, digits, dashes or underscores "
        "and must not look like a mobile number or an e-mail.",
    ),
    "CITIZEN_ACCOUNT_NO_CHANNEL": (
        "এই মাধ্যমে পাঠানোর মতো ঠিকানা অ্যাকাউন্টে নেই।",
        "The account has no address for this channel.",
    ),
    "CITIZEN_ACCOUNT_NO_LOGIN": (
        "অ্যাকাউন্টটি লগইন ব্যবস্থার সাথে যুক্ত নয়।",
        "The account is not linked to the sign-in service.",
    ),
    "CITIZEN_ACCOUNT_DOB_FROM_NID": (
        "জন্ম তারিখ এনআইডি যাচাই থেকে এসেছে; এখান থেকে বদলানো যাবে না।",
        "The date of birth comes from the NID check and cannot be changed here.",
    ),
    "NID_IN_QUERY": (
        "এনআইডি ঠিকানায় (URL) দেওয়া যাবে না; খোঁজার ফরমে লিখুন।",
        "A NID must not be sent in the address; use the search form.",
    ),
    # X13.1: the tag registry. Staff only: a citizen never reads these (a check that fails answers
    # a citizen neutrally, X13 §0.4).
    "TAG_KEYS_NOT_CONFIGURED": (
        "ট্যাগের মাস্টার কী সার্ভারে সেট করা নেই। প্রশাসকের সাথে যোগাযোগ করুন।",
        "The tag master keys are not set up on the server. Contact an administrator.",
    ),
    "TAG_KEY_UNKNOWN": (
        "এই কী আইডি সার্ভারের কী ফাইলে নেই।",
        "This key id is not in the server's key file.",
    ),
    "TAG_SUPPLIER_UNKNOWN": (
        "এই সরবরাহকারীর গোপন কী সার্ভারে নেই।",
        "The server has no secret for this supplier.",
    ),
    "TAG_KEY_FILE_INVALID": (
        "ট্যাগের কী ফাইলটি পড়া যায়নি।",
        "The tag key file could not be read.",
    ),
    "TAG_BATCH_STATE": (
        "ব্যাচের বর্তমান অবস্থায় এই কাজ করা যায় না।",
        "That cannot be done in the batch's current state.",
    ),
    "TAG_BATCH_INVALID": (
        "ব্যাচের তথ্য সঠিক নয়: ধরন, সংখ্যা বা ইউআইডি তালিকা দেখুন।",
        "The batch is not valid: check the kind, the quantity and the UID list.",
    ),
    "TAG_UID_INVALID": (
        "ট্যাগের ইউআইডি সঠিক নয়।",
        "The tag UID is not valid.",
    ),
    "TAG_UID_TAKEN": (
        "এই ইউআইডি আগে থেকেই আছে।",
        "This UID is already registered.",
    ),
    "TAG_MANIFEST_INVALID": (
        "ম্যানিফেস্ট ফাইলটি সঠিক নয় বা স্বাক্ষর মেলেনি।",
        "The manifest is not valid or its signature does not match.",
    ),
    "TAG_MANIFEST_MISMATCH": (
        "ম্যানিফেস্ট এই ব্যাচের সাথে মেলে না (ব্যাচ নম্বর, ধরন, সরবরাহকারী বা সংখ্যা)।",
        "The manifest does not match this batch (number, kind, supplier or count).",
    ),
    "TAG_MANIFEST_DUPLICATE": (
        "ম্যানিফেস্টে একই ইউআইডি একাধিকবার আছে।",
        "The manifest lists the same UID more than once.",
    ),
    "TAG_ENCODING_FILE_INVALID": (
        "এনকোডিং ফাইলটি খোলা যায়নি।",
        "The encoding file could not be opened.",
    ),
    "TAG_REASON_REQUIRED": (
        "কারণ লিখুন।",
        "Give a reason.",
    ),
    "TAG_STATE": (
        "ট্যাগের বর্তমান অবস্থায় এই কাজ করা যায় না।",
        "That cannot be done to a tag in its current state.",
    ),
    "TAG_ALREADY_BOUND": (
        "এই ট্যাগ আগেই অন্য কিছুর সাথে যুক্ত করা হয়েছে।",
        "This tag is already bound to something.",
    ),
    "TAG_SIMULATOR_OFF": (
        "ট্যাগ সিমুলেটর এই সার্ভারে বন্ধ।",
        "The tag simulator is off on this server.",
    ),
    "TAG_URL_INVALID": (
        "এটি এই সিস্টেমের ট্যাগের ঠিকানা নয়।",
        "This is not a tag address of this system.",
    ),
    # ---- X13.3: smart plates
    "PLATE_NO_STOCK": (
        "ভান্ডারে যথেষ্ট প্রস্তুত প্লেট ট্যাগ নেই ({kind})।",
        "There are not enough personalised plate tags in stock ({kind}).",
    ),
    "PLATE_ORDER_EXISTS": (
        "এই নিবন্ধনের প্লেটের ট্যাগ আগেই বরাদ্দ হয়েছে।",
        "This registration's plate tags have already been drawn.",
    ),
    "PLATE_ORDER_STATE": (
        "প্লেট অর্ডারের বর্তমান অবস্থায় এই কাজ করা যায় না।",
        "That cannot be done to this plate order in its current state.",
    ),
    "PLATE_REGISTRATION_NOT_LIVE": (
        "নিবন্ধনটি সচল নয়; প্লেটের ট্যাগ বরাদ্দ করা যায় না।",
        "The registration is not live; plate tags cannot be drawn.",
    ),
    "PLATE_NOT_SMART": (
        "এই প্লেটে এনএফসি ট্যাগ নেই।",
        "This plate has no NFC tag.",
    ),
    "PLATE_QR_INVALID": (
        "কিউআর কোডটি এই প্লেটের নয় বা চেনা যায়নি।",
        "The QR code is not this plate's or was not recognised.",
    ),
    "PLATE_TAG_MISMATCH": (
        "এই ট্যাগ এই প্লেটের জন্য বরাদ্দ করা ট্যাগ নয়: {what}।",
        "This is not the tag drawn for this plate: {what}.",
    ),
    "PLATE_CHECK_FAILED": (
        "ট্যাগ যাচাই ব্যর্থ ({what}): {reason}।",
        "The tag check failed ({what}): {reason}.",
    ),
    "PLATE_PHOTO_REQUIRED": (
        "প্লেট লাগানোর ছবি দিন।",
        "Attach a photo of the fitted plate.",
    ),
    "PLATE_CHIP_TAP_REQUIRED": (
        "এই যানের চেসিসে চিপ আছে; চেসিস চিপও ট্যাপ করুন।",
        "This vehicle's chassis has a chip: tap the chassis chip too.",
    ),
    "PLATE_THREE_WAY_REQUIRED": (
        "স্মার্ট প্লেটের তিন-ধাপ যাচাই (কিউআর, প্লেট এনএফসি, চেসিস চিপ) পাস না হলে হস্তান্তর করা যায় না।",
        "The smart plate's three-way check (QR, plate NFC, chassis chip) must pass first.",
    ),
    # ---- X13.2: chassis chips
    "CHIP_ALLOCATION_NO_STOCK": (
        "ভান্ডারে যথেষ্ট প্রস্তুত চেসিস চিপ নেই: আছে {have}টি, দরকার {wanted}টি।",
        "There are not enough personalised chassis chips in stock: {have} left, {wanted} needed.",
    ),
    "CHIP_ALLOCATION_OVER_QUOTA": (
        "এই মডেলের কোটায় আর {left}টি চিপ দেওয়া যায়; {wanted}টি চাওয়া হয়েছে।",
        "Only {left} more chips can be issued within this model's quota; {wanted} were asked for.",
    ),
    "CHIP_ALLOCATION_NO_LICENCE": (
        "এই প্রস্তুতকারকের এই মডেলের কোনো বৈধ মডেল লাইসেন্স নেই।",
        "This manufacturer has no valid model licence for this model.",
    ),
    "CHIP_ALLOCATION_STATE": (
        "বরাদ্দের বর্তমান অবস্থায় এই কাজ করা যায় না।",
        "That cannot be done to a chip allocation in its current state.",
    ),
    "CHIP_NOT_FOUND": (
        "এই চিপ আপনার প্রতিষ্ঠানের বরাদ্দে পাওয়া যায়নি।",
        "This chip was not found in your organisation's allocation.",
    ),
    "CHIP_ALREADY_INSTALLED": (
        "এই চিপ আগেই লাগানো হয়েছে।",
        "This chip is already installed.",
    ),
    "CHIP_NOT_RECEIVED": (
        "বরাদ্দ বুঝে নেওয়ার আগে চিপ লাগানো যায় না।",
        "Chips cannot be installed before the allocation is received.",
    ),
    "CHIP_CHASSIS_NO_REQUIRED": (
        "চিপ লাগানোর সময় চেসিস নম্বর দিন।",
        "Give the chassis number when installing the chip.",
    ),
    "CHIP_CHASSIS_NO_MISMATCH": (
        "এই চিপ অন্য চেসিস নম্বরের জন্য দেওয়া হয়েছে।",
        "This chip was issued for another chassis number.",
    ),
    "CHIP_MODEL_MISMATCH": (
        "এই চিপ অন্য মডেলের কোটায় দেওয়া হয়েছে; এই চেসিসের মডেল ভিন্ন।",
        "This chip was issued against another model's quota; this chassis is of a different model.",
    ),
    "CHIP_CHASSIS_NO_TAKEN": (
        "এই চেসিস নম্বরে আগেই একটি চিপ আছে বা নম্বরটি ব্যবহৃত।",
        "This chassis number already has a chip or is in use.",
    ),
    "CHIP_PHOTO_REQUIRED": (
        "চিপসহ চেসিস প্লেটের ছবি দিন।",
        "Attach a photo of the chassis plate with the chip.",
    ),
    "CHIP_INSTALL_CHECK_FAILED": (
        "চিপটির প্রথম যাচাই সফল হয়নি; এটি লাগানো গেল না।",
        "The chip's first check did not pass, so it was not installed.",
    ),
    "CHIP_TAP_USED": (
        "এই ট্যাপ আগেই ব্যবহার হয়েছে। চিপটি আবার ট্যাপ করে নতুন ঠিকানা দিন।",
        "This tap was already used. Tap the chip again and give the new address.",
    ),
    "CHASSIS_CHIP_REQUIRED": (
        "এই মডেলের চেসিসের জন্য আগে চিপ লাগিয়ে যাচাই করতে হবে (চেসিস নম্বর {chassis_no})।",
        "This model's chassis needs an installed chip first (chassis number {chassis_no}).",
    ),
    "CHIP_CHECK_UNREADABLE": (
        "ঠিকানাটি পড়া গেল না। চিপ আবার ট্যাপ করে নতুন ঠিকানা দিন।",
        "The address could not be read. Tap the chip again and give the new address.",
    ),
    "CHIP_REPLACEMENT_STATE": (
        "এই প্রতিস্থাপনের অনুরোধ আর খোলা নেই।",
        "This replacement request is no longer open.",
    ),
    "CHIP_REPLACEMENT_OPEN": (
        "এই চিপের জন্য প্রতিস্থাপনের অনুরোধ আগেই খোলা আছে।",
        "A replacement request is already open for this chip.",
    ),
    "CHIP_REASON_REQUIRED": (
        "কারণ লিখুন।",
        "Give a reason.",
    ),
    "INSPECTION_CHIP_REQUIRED": (
        "এই চেসিসে চিপ আছে: পরিদর্শন শেষ করার আগে চেসিস চিপ যাচাই করুন।",
        "This chassis has a chip: check the chassis chip before completing the inspection.",
    ),
    "CHIP_ALREADY_CHECKED": (
        "এই পরিদর্শনে চিপের ফলাফল আগেই নথিভুক্ত হয়েছে।",
        "The chip result of this inspection is already recorded.",
    ),
    "CHIP_NONE_ON_CHASSIS": (
        "এই চেসিসে কোনো চিপ নিবন্ধিত নেই।",
        "No chip is registered for this chassis.",
    ),
    # ---- X13.4: UHF readers and the watch list
    "READER_CODE_INVALID": (
        "রিডারের কোড অন্তত তিন ও সর্বোচ্চ চল্লিশ অক্ষরের হতে হবে (অক্ষর, সংখ্যা, - ও _)।",
        "A reader code is 3 to 40 characters: letters, digits, hyphen and underscore.",
    ),
    "READER_CODE_TAKEN": (
        "এই কোডের রিডার আগেই আছে।",
        "A reader with this code already exists.",
    ),
    "READER_ORG_OTHER": (
        "আপনি শুধু নিজের প্রতিষ্ঠানের রিডার নিবন্ধন করতে পারবেন।",
        "You can register readers of your own organisation only.",
    ),
    "READER_ORG_INVALID": (
        "রিডারের মালিক প্রতিষ্ঠান সিটি কর্পোরেশন বা পুলিশ হতে হবে।",
        "A reader belongs to the city corporation or the police.",
    ),
    "READER_PIN_REQUIRED": (
        "স্থায়ী রিডারের অবস্থান (অক্ষাংশ ও দ্রাঘিমাংশ) দিতে হবে।",
        "A fixed reader needs its position (latitude and longitude).",
    ),
    "READER_PIN_INVALID": (
        "অবস্থান বৈধ নয়: অক্ষাংশ ও দ্রাঘিমাংশ একসঙ্গে ও সীমার মধ্যে দিতে হবে।",
        "The position is not valid: give both latitude and longitude, within range.",
    ),
    "READER_NOT_FOUND": (
        "রিডার পাওয়া যায়নি।",
        "Reader not found.",
    ),
    "READER_AUTH_FAILED": (
        "রিডারকে চেনা যায়নি।",
        "The reader could not be identified.",
    ),
    "READER_TIMESTAMP_OLD": (
        "অনুরোধের সময় গ্রহণযোগ্য সীমার বাইরে। রিডারের ঘড়ি ঠিক করুন।",
        "The request time is outside the accepted age. Check the reader's clock.",
    ),
    "READER_RATE_LIMITED": (
        "রিডার খুব দ্রুত অনুরোধ পাঠাচ্ছে। একটু পরে আবার পাঠান।",
        "The reader is sending too fast. Send again in a moment.",
    ),
    "READER_REPLAYED": (
        "এই অনুরোধ আগেই গৃহীত হয়েছে।",
        "This request was already accepted.",
    ),
    "READER_PAYLOAD_BAD": (
        "অনুরোধের বিষয়বস্তু বোঝা যায়নি।",
        "The request body is not a list of reads.",
    ),
    "READER_BATCH_TOO_BIG": (
        "এক অনুরোধে অনুমোদিত সংখ্যার বেশি রিড।",
        "The request holds more reads than allowed.",
    ),
    "WATCH_NOT_OPEN": (
        "এই ঘটনা আর খোলা নেই।",
        "This watch event is already closed.",
    ),
    "WATCH_NOTE_REQUIRED": (
        "বাদ দেওয়ার কারণ লিখুন।",
        "Give a reason for dismissing it.",
    ),
    "WATCH_NO_VEHICLE": (
        "এই ঘটনার সঙ্গে কোনো গাড়ি যুক্ত নেই, তাই মামলা খোলা যায় না।",
        "This event names no vehicle, so no case can be opened from it.",
    ),
    # ---- RD1.3: trips
    "RIDE_TRIP_STATE": (
        "যাত্রার বর্তমান অবস্থায় এটি করা যায় না। পাতাটি আবার দেখুন।",
        "This cannot be done at this stage of the trip. Please look again.",
    ),
    "RIDE_TRIP_UNKNOWN": (
        "যাত্রাটি পাওয়া যায়নি।",
        "The trip was not found.",
    ),
    "RIDE_TRIP_OPEN": (
        "একটি যাত্রা চলছে। আগে সেটি শেষ করুন।",
        "A trip is under way. Please finish it first.",
    ),
    "RIDE_QUOTE_UNKNOWN": (
        "ভাড়ার হিসাবটি পাওয়া যায়নি। আবার ভাড়া দেখুন।",
        "The fare was not found. Please check the fare again.",
    ),
    "RIDE_QUOTE_OVER": (
        "ভাড়ার হিসাবের সময় শেষ। আবার ভাড়া দেখুন।",
        "The fare is no longer valid. Please check it again.",
    ),
    "RIDE_RIDER_BUSY": (
        "আপনার একটি যাত্রা চলছে।",
        "You already have a trip under way.",
    ),
    "RIDE_OFFER_GONE": (
        "অনুরোধটি পাওয়া যায়নি।",
        "The request was not found.",
    ),
    "RIDE_OFFER_TAKEN": (
        "অন্য একজন চালক আগে নিয়েছেন।",
        "Another driver was first.",
    ),
    "RIDE_OFFER_OVER": (
        "সময় শেষ হয়ে গেছে।",
        "The time to answer is over.",
    ),
    "RIDE_DRIVER_NOT_READY": (
        "আপনি এখন এই যাত্রা নিতে পারবেন না। চালকের পাতায় কারণ দেখুন।",
        "You cannot take this trip now. See the reason on your driver page.",
    ),
    "RIDE_DRIVER_BUSY": (
        "আপনার বা এই ই-রিকশার একটি যাত্রা চলছে।",
        "You or this e-rickshaw already have a trip.",
    ),
    "RIDE_VEHICLE_BUSY": (
        "অন্য একজন চালক এখন এই ই-রিকশায় যাত্রায় আছেন।",
        "Another driver is on a trip with this e-rickshaw now.",
    ),
    "RIDE_CLAIM_OFF": (
        "আগাম বুকিং এখন চালকেরা নিতে পারেন না।",
        "Drivers cannot take bookings beforehand at the moment.",
    ),
    "RIDE_CLAIM_OVERLAP": (
        "এক ঘণ্টার মধ্যে আপনার আরেকটি বুকিং আছে।",
        "You have another booking within an hour of this one.",
    ),
    "RIDE_LOCATION_NEEDED": (
        "আপনার অবস্থান পাওয়া যাচ্ছে না। লোকেশন চালু করুন।",
        "Your position is not known. Please switch on location.",
    ),
    "RIDE_LOCATION_ROUGH": (
        "অবস্থান যথেষ্ট নির্ভুল নয়।",
        "The position is not exact enough.",
    ),
    "RIDE_LOCATION_JUMP": (
        "অবস্থানটি বিশ্বাসযোগ্য নয়।",
        "The position is not believable.",
    ),
    "RIDE_LOCATION_OUTSIDE": (
        "আপনি সেবা এলাকার বাইরে।",
        "You are outside the service area.",
    ),
    "RIDE_OFFLINE": (
        "আপনি অফলাইনে আছেন।",
        "You are offline.",
    ),
    "RIDE_NOT_AT_PICKUP": (
        "আপনি এখনও ওঠার জায়গা থেকে {metres} মিটারের বেশি দূরে।",
        "You are still more than {metres} metres from the pickup.",
    ),
    "RIDE_PIN_WRONG": (
        "পিন মেলেনি। আর {left} বার চেষ্টা করতে পারবেন।",
        "The PIN is wrong. {left} tries left.",
    ),
    "RIDE_PIN_LOCKED": (
        "পিন পাঁচবার ভুল হয়েছে। যাত্রা বাতিল করুন বা অফিসে জানান।",
        "The PIN was wrong five times. Cancel the trip or call the office.",
    ),
    # ---- RD1.1: DSCC Ride
    "RIDE_OFF": (
        "ই-রিকশা যাত্রা এখন চালু নেই।",
        "E-rickshaw rides are not open at the moment.",
    ),
    "RIDE_NO_TARIFF": (
        "এই সময়ের জন্য ভাড়ার কোনো তালিকা নেই।",
        "There is no fare table for this time.",
    ),
    "RIDE_SAME_PLACE": (
        "শুরু আর গন্তব্য একই জায়গা। গন্তব্য বদলান।",
        "The start and the destination are the same place. Change the destination.",
    ),
    "RIDE_TOO_NEAR": (
        "গন্তব্য খুব কাছে ({metres} মিটারের কম)।",
        "The destination is very near (less than {metres} metres).",
    ),
    "RIDE_TOO_FAR": (
        "গন্তব্য খুব দূরে। সর্বোচ্চ {km} কিলোমিটার যাওয়া যায়।",
        "The destination is too far. A trip can be {km} km at most.",
    ),
    "RIDE_PICKUP_OUTSIDE": (
        "শুরুর জায়গাটি সেবা এলাকার বাইরে।",
        "The starting point is outside the service area.",
    ),
    "RIDE_DROP_OUTSIDE": (
        "গন্তব্যটি সেবা এলাকার বাইরে।",
        "The destination is outside the service area.",
    ),
    "RIDE_PARTY_TOO_BIG": (
        "এক যাত্রায় সর্বোচ্চ {people} জন যেতে পারেন।",
        "At most {people} people can go in one trip.",
    ),
    "RIDE_PREBOOK_TIME": (
        "আগাম বুকিং করা যায় অন্তত {minutes} মিনিট পরের এবং সর্বোচ্চ {days} দিন পরের জন্য।",
        "A booking must be at least {minutes} minutes and at most {days} days ahead.",
    ),
    "RIDE_TARIFF_NOT_DRAFT": (
        "শুধু খসড়া বদলানো বা অনুমোদন করা যায়। নতুন সংস্করণ তৈরি করুন।",
        "Only a draft can be changed or approved. Make a new version.",
    ),
    "RIDE_TARIFF_SECOND_PERSON": (
        "যিনি খসড়া লিখেছেন বা শেষে বদলেছেন তিনি অনুমোদন করতে পারেন না; অন্য কেউ করবেন।",
        "Whoever wrote or last changed the draft cannot approve it; somebody else must.",
    ),
    "RIDE_TARIFF_CHANGED": (
        "আপনি দেখার পর খসড়াটি বদলানো হয়েছে। নতুন সংখ্যাগুলো দেখে আবার অনুমোদন করুন।",
        "The draft was changed after you opened it. Read the new numbers and approve again.",
    ),
    "RIDE_TARIFF_SAME_START": (
        "একই সময়ে শুরু হওয়া আরেকটি অনুমোদিত তালিকা আছে। শুরুর সময় বদলান।",
        "Another approved version starts at the same time. Change the start.",
    ),
    "RIDE_TARIFF_CANNOT_RETIRE": (
        "কার্যকর তালিকা সরানো যায় না; নতুন সংস্করণ দিয়ে বদলান।",
        "A version in force cannot be put aside; replace it with a new one.",
    ),
    "RIDE_ZONE_MULTIPLIER_INVALID": (
        "জোনের গুণক ঠিক নেই: জোনের কোড এবং ০.৫ থেকে ৫-এর মধ্যে সংখ্যা দিন।",  # noqa: RUF001
        "A zone multiplier is not right: give a zone code and a number from 0.5 to 5.",
    ),
    "RIDE_PLACE_NAME_TAKEN": (
        "এই নামে একটি স্থান আছে।",
        "There is already a place with this name.",
    ),
    "RIDE_AREA_CODE_TAKEN": (
        "এই কোডে একটি সেবা এলাকা আছে।",
        "There is already a service area with this code.",
    ),
    "RIDE_MOBILE_INVALID": (
        "মোবাইল নম্বরটি ঠিক নেই। ০১ দিয়ে শুরু ১১ সংখ্যার নম্বর দিন।",
        "The mobile number is not right. Give 11 digits that begin with 01.",
    ),
    "RIDE_STEP_LOCKED": (
        "অনেকবার চেষ্টা হয়েছে। এক ঘণ্টা পরে আবার চেষ্টা করুন।",
        "Too many tries. Try again in an hour.",
    ),
    "RIDE_ACCOUNT_BLOCKED": (
        "আপনার অ্যাকাউন্ট বন্ধ আছে। হেল্পলাইনে যোগাযোগ করুন।",
        "Your account is blocked. Please call the helpline.",
    ),
    "RIDE_ACCOUNT_STATE": (
        "অ্যাকাউন্টটি এখন এই অবস্থায় নেই। পাতাটি আবার খুলুন।",
        "The account is no longer in that state. Open the page again.",
    ),
    "RIDE_CONTACT_OWN": (
        "নিজের নম্বর জরুরি যোগাযোগে দেওয়া যায় না।",
        "Your own number cannot be an emergency contact.",
    ),
    "RIDE_CONTACT_LIMIT": (
        "সর্বোচ্চ {most} জন জরুরি যোগাযোগ রাখা যায়।",
        "You can keep {most} emergency contacts at most.",
    ),
    "RIDE_CONTACT_TAKEN": (
        "এই নম্বরটি আগে থেকেই আছে।",
        "This number is already in your list.",
    ),
    "RIDE_LICENCE_NO_MATCH": (
        "লাইসেন্স নম্বর ও জন্মতারিখ মিলছে না। দুটিই আবার দেখে লিখুন।",
        "The licence number and the date of birth do not match. Check both and try again.",
    ),
    "RIDE_LICENCE_SUSPENDED": (
        "আপনার ড্রাইভিং লাইসেন্স স্থগিত আছে।",
        "Your driving licence is suspended.",
    ),
    "RIDE_LICENCE_EXPIRED": (
        "আপনার ড্রাইভিং লাইসেন্সের মেয়াদ শেষ। আগে নবায়ন করুন।",
        "Your driving licence has expired. Renew it first.",
    ),
    "RIDE_LICENCE_NOT_VALID": (
        "আপনার ড্রাইভিং লাইসেন্স এখন কার্যকর নয়।",
        "Your driving licence is not in force.",
    ),
    "RIDE_LICENCE_NO_MOBILE": (
        "লাইসেন্সে কোনো মোবাইল নম্বর নেই। {city_short_bn} অফিসে গিয়ে নম্বর যোগ করুন।",
        "There is no mobile number on the licence. Add one at a {city_short_en} office.",
    ),
    "RIDE_LICENCE_IN_USE": (
        "এই লাইসেন্স দিয়ে অন্য একটি অ্যাকাউন্টে চালক যুক্ত আছেন।",
        "Another account already uses this licence.",
    ),
    "RIDE_LICENCE_FIRST": (
        "আগে আপনার ড্রাইভিং লাইসেন্স যাচাই করুন।",
        "Verify your driving licence first.",
    ),
    "RIDE_DRIVER_OTHER_PERSON": (
        "এই অ্যাকাউন্টে অন্য একজনের লাইসেন্স যুক্ত আছে।",
        "This account already belongs to the holder of another licence.",
    ),
    "RIDE_DRIVER_SUSPENDED": (
        "চালক হিসেবে আপনি এখন স্থগিত।",
        "You are suspended as a driver.",
    ),
    "RIDE_DRIVER_WAITING": (
        "{city_short_bn}-র অনুমোদনের অপেক্ষায় আছেন।",
        "You are waiting for the approval of {city_short_en}.",
    ),
    "RIDE_DRIVER_REFUSED": (
        "চালক হওয়ার অনুরোধ মঞ্জুর হয়নি।",
        "Your request to be a driver was refused.",
    ),
    "RIDE_DRIVER_STATE": (
        "চালকের বর্তমান অবস্থায় এটি করা যায় না। পাতাটি আবার খুলুন।",
        "This cannot be done in the driver's present state. Open the page again.",
    ),
    "RIDE_VEHICLE_UNKNOWN": (
        "এই নম্বরে কোনো ই-রিকশা পাওয়া যায়নি। নম্বরটি আবার দেখে লিখুন।",
        "No e-rickshaw was found with this number. Check it and try again.",
    ),
    "RIDE_VEHICLE_NOT_ACTIVE": (
        "ই-রিকশাটির নিবন্ধন এখন কার্যকর নয়।",
        "The registration of this e-rickshaw is not active.",
    ),
    "RIDE_VEHICLE_HELD": (
        "ই-রিকশাটি আটক রাখা আছে। {city_short_bn} অফিসে যোগাযোগ করুন।",
        "This e-rickshaw is on hold. Ask at a {city_short_en} office.",
    ),
    "RIDE_VEHICLE_NOT_FIT": (
        "ই-রিকশাটির ফিটনেস সনদ কার্যকর নয়।",
        "This e-rickshaw has no valid fitness certificate.",
    ),
    "RIDE_VEHICLE_FINES": (
        "ই-রিকশাটির জরিমানা বাকি আছে।",
        "This e-rickshaw has unpaid fines.",
    ),
    "RIDE_VEHICLE_AREA": (
        "ই-রিকশাটির জোন সেবা এলাকার বাইরে।",
        "The zone of this e-rickshaw is outside the service area.",
    ),
    "RIDE_OWNER_NO_MOBILE": (
        "মালিকের মোবাইল নম্বর নেই, তাই কোড পাঠানো গেল না। {city_short_bn} অফিসে যোগাযোগ করুন।",
        "The owner has no mobile number, so no code can be sent. Ask at a {city_short_en} office.",
    ),
    "RIDE_NO_VEHICLE": (
        "আপনার সঙ্গে কোনো ই-রিকশা যুক্ত নেই।",
        "No e-rickshaw is linked to you.",
    ),
    "RIDE_LINK_ENDED": (
        "এই ই-রিকশা চালানোর জন্য মালিকের সম্মতি শেষ হয়েছে।",
        "The owner's consent for this e-rickshaw has ended.",
    ),
}


def _bn_value(value: object) -> str:
    """Bangla digits for amounts, counts and dates; a record number (CASE-2026-000085) stays as
    it is on every screen, so it can be copied into a search (X11, I-39)."""
    text = str(value)
    return text if any("A" <= c <= "Z" for c in text) else bn_digits(value)


def message_pair(code: str, /, **fmt: object) -> tuple[str, str]:
    """(bn, en) for a code; ``{placeholders}`` are filled from ``fmt``."""
    bn, en = MESSAGES.get(code, MESSAGES["server_error"])
    if "{city_" in bn or "{city_" in en:  # the city's own names (X2.5), read only when needed
        from . import city

        c = city.get_city()
        names = {
            "city_name_bn": c.name_bn,
            "city_name_en": c.name_en,
            "city_short_bn": c.short_bn,
            "city_short_en": c.short_en,
        }
        fmt = {**names, **fmt}
    if fmt:
        bn = bn.format(**{k: _bn_value(v) for k, v in fmt.items()})
        en = en.format(**fmt)
    return bn, en
