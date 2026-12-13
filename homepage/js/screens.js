/* The drawn phone screens of the picture guide (X10.8), from the approved mockup. Static texts and
 * invented sample data only (a made-up number, a made-up plate): no record of anyone. The guide
 * block names a screen ("signup", "otp", ...); the shell calls it with the language helpers. */
(function () {
  "use strict";

  window.HOME_SCREENS = function (ctx) {
    var pick = ctx.pick;
    var d = ctx.d;
    var I = ctx.icons;
    var taka = ctx.taka;
    var tiles = [
      ["erickshaw", "ই-রিকশা নিবন্ধন", "E-rickshaw registration", "green"],
      ["driving", "ই-রিকশা চালক লাইসেন্স", "E-rickshaw driving licence", "blue"],
      ["manufacturer", "প্রস্তুতকারক লাইসেন্স", "Manufacturer licence", "brown"],
      [
        "garage",
        "গ্যারেজ ও চার্জিং লাইসেন্স",
        "Garage and charging licence",
        "plum",
      ],
    ];
    function phone(title, inner) {
      return (
        '<div class="phone" aria-hidden="true"><div class="scr"><div class="bar"><i>‹</i> ' +
        title +
        '</div><div class="body">' +
        inner +
        "</div></div></div>"
      );
    }
    return {
      signup: () =>
        phone(
          pick("নতুন অ্যাকাউন্ট", "New account"),
          `<div class="lab">${pick("মোবাইল নম্বর", "Mobile number")}</div><div class="f on hi">${d("01712 345678")}</div><div class="lab">${pick("কোড কোথায় পাঠাব?", "Send the code by")}</div><div class="f on">◉ SMS &nbsp; ○ ${pick("ইমেইল", "Email")}</div><div class="sb">${pick("কোড পাঠান", "Send code")}</div>`,
        ),
      otp: () =>
        phone(
          pick("কোড দিন", "Enter code"),
          `<p class="mut">${pick("আপনার মোবাইলে ৬ সংখ্যার কোড পাঠানো হয়েছে", "A 6-digit code was sent to your mobile")}</p><div class="otp">${[4, 8, 2, 9, 1, 3].map((x) => `<span>${d(x)}</span>`).join("")}</div><p class="mut ctr">${pick("১০ মিনিট পর্যন্ত কাজ করবে", "Works for 10 minutes")}</p><div class="sb hi">${pick("নিশ্চিত করুন", "Confirm")}</div>`,
        ),
      choose: () =>
        phone(
          pick("নতুন আবেদন", "New application"),
          `<div class="mini-tiles">${tiles.map(([k, bn, en, col], i) => `<div class="c-${col}${i === 0 ? " hi" : ""}">${I[k]}${pick(bn, en)}</div>`).join("")}</div><p class="mut end">${pick("যে সেবা চান তাতে চাপুন", "Press the service you want")}</p>`,
        ),
      pay: () =>
        phone(
          pick("ফি পরিশোধ", "Payment"),
          `<div class="sumrow"><span>${pick("আবেদন ফি", "Application fee")}</span><b>${d(100)} ${taka}</b></div><div class="sumrow"><span>${pick("মোট", "Total")}</span><b>${d(100)} ${taka}</b></div><div class="lab lab-gap">${pick("কীভাবে দেবেন", "Pay with")}</div><div class="paym"><div class="hi">${pick("বিকাশ", "bKash")}</div><div>${pick("নগদ", "Nagad")}</div><div>${pick("রকেট", "Rocket")}</div><div>${pick("কার্ড", "Card")}</div></div><div class="sb">${pick("পরিশোধ করুন", "Pay")}</div>`,
        ),
      form: () =>
        phone(
          pick("আবেদন ফর্ম", "Application form"),
          `<div class="lab">${pick("এনআইডি নম্বর", "NID number")}</div><div class="f on">${d("1987 2694 5531")}</div><div class="lab">${pick("চেসিস নম্বর", "Chassis number")}</div><div class="f on hi">DSE-24-00871</div><div class="lab">${pick("বিক্রয় কোড", "Sale code")}</div><div class="f on hi">K7M-42Q</div><div class="lab">${pick("গ্যারেজ", "Garage")}</div><div class="f">${pick("তালিকা থেকে বাছুন ▾", "Choose from list ▾")}</div><div class="sb">${pick("পরবর্তী", "Next")}</div>`,
        ),
      docs: () =>
        phone(
          pick("কাগজপত্র", "Documents"),
          `<div class="docs"><div class="ok">✓ ${pick("এনআইডি", "NID")}</div><div class="ok">✓ ${pick("ছবি", "Photo")}</div><div class="ok">✓ ${pick("বিক্রয় রসিদ", "Sale invoice")}</div><div>＋ ${pick("অন্যান্য", "Other")}</div></div><p class="mut">${pick("মোবাইলের ক্যামেরা দিয়ে ছবি তুলে দিন", "Take a photo with your phone camera")}</p><div class="sb hi">${pick("জমা দিন", "Submit")}</div>`,
        ),
      done: () =>
        phone(
          pick("জমা হয়েছে", "Submitted"),
          `<div class="tick">${I.check}</div><p class="ctr strong">${pick("আবেদন জমা হয়েছে", "Application submitted")}</p><p class="ctr mut0">${pick("আবেদন নম্বর", "Application no.")}</p><div class="plate plate-sm">AP-${d("2026-004512")}</div><p class="ctr mut0">${pick("নম্বরটি SMS-এও পাঠানো হয়েছে", "This number was also sent by SMS")}</p>`,
        ),
      track: () =>
        phone(
          pick("আমার আবেদন", "My application"),
          `<ul class="trk"><li class="d"><b></b>${pick("ফি পরিশোধ", "Fee paid")}</li><li class="d"><b></b>${pick("জমা দেওয়া", "Submitted")}</li><li class="d"><b></b>${pick("কাগজ যাচাই", "Papers checked")}</li><li class="c"><b></b>${pick("ট্রাফিক অফিসে গাড়ি দেখানো", "Vehicle check at traffic office")}</li><li><b></b>${pick("সিদ্ধান্ত", "Decision")}</li><li><b></b>${pick("নিবন্ধন ফি", "Registration fee")}</li></ul><div class="nextbox">${pick("আপনার করণীয়: তারিখ বেছে নিন", "Your next step: choose a date")}</div><div class="sb hi">${pick("তারিখ বাছুন", "Choose date")}</div>`,
        ),
      collect: () =>
        phone(
          pick("নিবন্ধন সম্পন্ন", "Registration done"),
          `<div class="plate">${pick("ঢাকা দক্ষিণ-ই ১২-৩৪৫৬", "Dhaka South-E 12-3456")}</div><div class="dl">⬇ ${pick("নিবন্ধন কার্ড", "Registration card")}</div><div class="dl">⬇ ${pick("ব্লু-বুক", "Blue Book")}</div><div class="dl">⬇ ${pick("রসিদ", "Receipt")}</div><p class="mut end">${pick("নম্বর প্লেট অঞ্চল অফিস থেকে নিন", "Collect the plate at the zone office")}</p>`,
        ),
    };
  };
})();
