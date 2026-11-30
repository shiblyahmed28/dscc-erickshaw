# GLOSSARY.md — Bangla/English terms

Use these exact terms in UI strings, PDFs, notifications and code comments. Code identifiers use the English column (snake_case/PascalCase).

| English (UI) | Bangla (UI) | Code identifier | Note |
| --- | --- | --- | --- |
| Dhaka South City Corporation | ঢাকা দক্ষিণ সিটি কর্পোরেশন | DSCC | |
| E-rickshaw | ই-রিকশা | vehicle | Gazette: তিন চাকার স্বল্পগতির ব্যাটারিচালিত রিকশা |
| Registration | নিবন্ধন | registration | |
| Registration/Licence No. | নিবন্ধন/লাইসেন্স নম্বর | registration_no | one field |
| Renewal | নবায়ন | renewal | yearly |
| Number plate | নম্বর প্লেট | plate | |
| Area code | অঞ্চলের কোড | area_code | ক, খ, গ, ঘ |
| Operating zone | চলাচল অঞ্চল | op_zone | 4 zones |
| Administrative zone | প্রশাসনিক অঞ্চল | admin_zone | DSCC offices |
| Ward | ওয়ার্ড | ward | 75 |
| Route | রুট | route | |
| Restricted road | নিষিদ্ধ সড়ক | restricted_road | |
| Owner | মালিক | owner | |
| Driver | চালক | driver | |
| Driver number | চালক নম্বর | driver_no | system-generated |
| Driver ID card | চালক পরিচয়পত্র | driver card | |
| National ID (NID) | জাতীয় পরিচয়পত্র (এনআইডি) | nid | |
| Father's / Mother's name | পিতার নাম / মাতার নাম | father_name / mother_name | |
| Date of birth | জন্ম তারিখ | date_of_birth | |
| Present / Permanent address | বর্তমান ঠিকানা / স্থায়ী ঠিকানা | present_address / permanent_address | |
| Educational qualification | শিক্ষাগত যোগ্যতা | education | |
| Occupation | পেশা | occupation | |
| Family status | পারিবারিক অবস্থা | marital_status + dependants_count | |
| Chassis number | চেসিস নম্বর | chassis_no | |
| Motor number | মোটর নম্বর | motor_no | |
| Manufacturer / Model | প্রস্তুতকারক / মডেল | manufacturer / model | |
| Passenger capacity | যাত্রী ধারণক্ষমতা | passenger_capacity | 2 or 4 |
| Fitness certificate | ফিটনেস সনদ | fitness_certificate | |
| Countersign | প্রতিস্বাক্ষর | countersign | Traffic Division |
| Inspection | পরিদর্শন | inspection | |
| Blue Book | ব্লু-বুক | blue_book | |
| Garage | গ্যারেজ | garage | |
| Charging station (screens say "Charging points" / চার্জিং পয়েন্ট) | চার্জিং স্টেশন | charging_point | |
| Parking area | পার্কিং এলাকা | parking_area | |
| Driver licence (not the driver identity card) | চালক লাইসেন্স | driver_licence | `DL-YYYY-NNNNNN`; server only (W9.2) |
| Manufacturer licence | প্রস্তুতকারকের লাইসেন্স | manufacturer licence_no | required to add or submit chassis |
| Application | আবেদন | application | |
| Approve / Reject | অনুমোদন / প্রত্যাখ্যান | approve / reject | |
| Return for correction | সংশোধনের জন্য ফেরত | return | |
| Escalate | ঊর্ধ্বতনের কাছে পাঠান | escalate | |
| Appeal | আপিল | appeal | |
| Fee | ফি | fee | |
| Invoice | চালান/ইনভয়েস | invoice | |
| Payment | পরিশোধ | payment | |
| Receipt | রসিদ | receipt | |
| Arrears / Dues | বকেয়া | arrears | |
| Revenue | রাজস্ব | revenue | |
| Legally eligible to operate | চলাচলের আইনগত যোগ্য | eligible | §5 BUSINESS_RULES |
| Operating now (observed) | এখন চলমান (পর্যবেক্ষিত) | observed | |
| Suspended | স্থগিত | SUSPENDED | |
| Cancelled | বাতিল | CANCELLED | |
| Economic life | অর্থনৈতিক আয়ুষ্কাল | economic_life | 12 years |
| Violation / Offence | অপরাধ | violation | |
| Case | মামলা | case | |
| Complaint | অভিযোগ | complaint | |
| Accident | দুর্ঘটনা | accident | |
| Role / Permission | রোল / অনুমতি | role / permission | |
| Dashboard | ড্যাশবোর্ড | dashboard | |
| Report | রিপোর্ট | report | |
| Working day | কার্যদিবস | working_day | |
| Theme: DSCC / Light / Dark | থিম: ডিএসসিসি / লাইট / ডার্ক | skin | |

## Revision W terms (added in W0.2)

| Term | Meaning |
| --- | --- |
| Organisation | DSCC, Bangladesh Police (Traffic), Government treasury (payee only), a Manufacturer, or the Citizen group; users, roles and settings belong to one |
| Payee | who receives a fee: DSCC or the Government treasury; one payee per invoice |
| Buy Form | the first paid step: BDT 100, issues the application number |
| Form-1 / Form-3 / Form-4 | Gazette Schedule I (application), Schedule III (number plate sample), Schedule IV (fitness certificate) |
| Countersign | the second police signature that makes the fitness certificate valid |
| CRO | the DSCC officer who takes the final decision on a registration and approves chassis lists |
| Request number | the own number of every later request (renewal, service change, driver licence) linked to the original application |
| Handover | giving the plate, card and Blue Book to the owner after a one-time code check |
| Batch | a manufacturer's submitted list of chassis records |
| Division | a police traffic division; wards map to divisions for routing inspections |
