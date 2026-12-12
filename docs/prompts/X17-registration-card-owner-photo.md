# X17 — Owner's photo missing on the printed registration card (bug fix)

> Revision X · Phase X17 (1 sub-phase, bug fix) · Model: **Sonnet 5.5** (switch to Opus if the cause is not found within the first hour) · Review: ★ independent check · Depends on: R5.3 card printing, W5.3 uploads.

## 1. The bug

After an e-rickshaw is registered and the card is printed (officer portal → Registration → Print card), the photo box on the front of the card is **empty**. The owner's passport-size photo, uploaded with the application, should be there.

`backend/apps/workflow/card_print.py` and `backend/templates/pdf/card.html` already *try* to print it. The template has `<img src="{{ photo }}">`, and printing is meant to be blocked when there is no photo (`CARD_NO_PHOTO`). So a photo **is** found, but it does not appear in the PDF, or the wrong file is found. Find the real cause first; do not guess.

## 2. Leads to check, in this order (write down what you find for each)

1. **Truncated image.** `storage.read_object(key, max_bytes=MAX_PHOTO_BYTES)` reads at most `max_bytes + 1` bytes and does not fail when the object is larger. `MAX_PHOTO_BYTES` is 3,000,000, and phone photos are often 3–8 MB. A cut-off JPEG makes WeasyPrint draw nothing and print no error. Check the size of the stored photo for the demo registrations and for one made by uploading a real phone photo.
2. **Which file is chosen.** `profiles.photo_of(person)` asks `workflow.selectors.photo_for_profile` for the PHOTO document of the latest application in `ISSUED_STATES` (`READY_FOR_COLLECTION`, `COLLECTED`). When the card is printed **before** the application reaches those states, the provider returns nothing and the code falls back to `person.photo_file`. Check:
   - what state the application is in at print time;
   - what `person.photo_file` points to for an online applicant and for a counter applicant. It may be empty, the NID copy, or a file from another flow.
3. **Two photos.** The registration needs two PHOTO documents (`required_documents.py`, `count=2`). Check that both are the **owner's** photos and not one owner and one driver, or a vehicle photo. Check that the newest one is a sensible choice.
4. **Format and MIME type.** Check:
   - `file.mime_type` (for example `image/jpg`, `application/octet-stream` or empty) against the real bytes;
   - HEIC/HEIF, WEBP, PNG with transparency, CMYK JPEG, 16-bit PNG;
   - EXIF rotation, which prints the photo sideways.

   Find what WeasyPrint actually renders, using the version installed in the backend image.
5. **CSS.** `.photo img { object-fit: cover }` inside an absolutely positioned box. Confirm that the installed WeasyPrint supports it. If not, the image may get zero height.
6. **Demo seed.** Check what `--profile demo` puts in as the owner photo: a real image, or a 1×1 or blank placeholder.
7. **Old prints.** `card-pdf` returns the **last printed** card. A card printed before a fix will still look wrong.

Write a reproduction test **before** fixing. It renders a card for a registration whose owner uploaded a real photo (for example a 4 MB, EXIF-rotated JPEG fixture) and asserts that the PDF contains a raster image of the expected size whose pixels are not all one colour (use `pypdf` or `pdfimages` on the result).

## 3. Fix (whatever the cause, make all of these true)

1. **Photos are normalised at upload.** On every upload of a PHOTO or SIGNATURE (online, counter, mobile):
   - decode with Pillow (with `pillow-heif` if HEIC is to be accepted; otherwise refuse HEIC with a clear message);
   - apply the EXIF rotation and strip EXIF;
   - convert to RGB;
   - fit within 1200 × 1500 px;
   - save as JPEG at quality 85, normally under 400 KB;
   - store the normalised file as the document. Keep the original only if a setting says so (`KEEP_ORIGINAL_UPLOADS`, default off).

   The existing blur and resolution checks run on the normalised image.
2. **The card reads the photo safely.** A read that hits the limit is an error, not a silent cut. Raise `CARD_PHOTO_UNREADABLE` with a clear message to the officer: "মালিকের ছবি পড়া যাচ্ছে না — নতুন ছবি আপলোড করুন" (the owner's photo cannot be read — upload a new photo). Before embedding, validate that the bytes decode as an image; never embed bytes that do not decode.
3. **The right photo is chosen.**
   - The owner's photo of **this registration's application** is used first, whatever the application state at print time.
   - Then the latest issued application of the same owner.
   - Then a verified person photo.
   - Never the NID copy or a driver's photo.

   If the uploads cannot tell owner photos from driver photos apart, add a `subject` (OWNER / DRIVER) to the document with a migration that fills it for existing rows. In a registration application, all PHOTO documents without a driver step are the owner's.
4. **The card template** sizes the photo with explicit width and height in mm (no reliance on `object-fit` if it is unsupported). Crop to 3:4 on the server (centre crop) and embed the cropped JPEG.
5. **No photo means no print.** If none of the photos in (3) exists, printing stays blocked with `CARD_NO_PHOTO`, and the officer sees a button "Upload owner photo". The button goes to the existing document upload for that application and is audited. Do not invent a placeholder on a real card.
6. **Same check on every document with a person's photo.** Check the Blue Book, the driving licence, the learner permit, the plate form and any licence card that shows a photo. Apply the same safe-read, choose and crop logic through one shared helper (`apps/core/photos.py`).
7. **Existing data:** a management command `normalise_photos --dry-run/--apply`. It re-encodes every stored PHOTO and SIGNATURE file that is too large, of an unsupported type, rotated or CMYK, keeps a log, and is idempotent.
8. **Re-printing a defective card.** A super admin (permission `card.reprint_defect`) can re-print the **current cycle's** card without a new fee invoice. A reason is required, the action is audited, and the new print record is linked to the old one. The citizen-facing "download card" then returns the new one.
9. **Demo seed:** use real, different, small JPEG face images, invented or synthetic and not of real people, for the demo owners, so screenshots show a photo.

## 4. Not in this sub-phase

- Changing the card layout, the fee rules or the print gate (other than the defective re-print in §3.8).

## 5. Tests (must exist and pass)

- **The reproduction test from §2:** red before, green after.
- **Upload normalisation:**
  - JPEG (EXIF rotated, CMYK, 6 MB);
  - PNG with transparency;
  - WEBP;
  - HEIC (accepted or refused as decided);
  - a non-image with an image extension is refused.

  For each, assert size, mode, orientation and that EXIF is gone.
- **Choice of photo:**
  - application state at print time = approved / ready / collected;
  - counter versus online;
  - two photos;
  - a driver photo present;
  - no photo → `CARD_NO_PHOTO`.
- **Unreadable or too-large stored file** → `CARD_PHOTO_UNREADABLE`, never a PDF with an empty box.
- **The PDF contains the image:** for the card, the Blue Book and the driving licence.
- **`normalise_photos`:** a dry run changes nothing; apply converts only what needs it; a second run does nothing.
- **Defective re-print:** permission, reason, audit, no new invoice, linked records, citizen download gets the new one.
- **E2E:** a citizen uploads a real phone-size photo → registration issued → the officer prints the card → the downloaded PDF has the photo (check with an image-count helper in the test).

## 6. Verify

```bash
make test-be && make test-fe && make lint && make e2e && make ci
```

## 7. Update docs

- `docs/BUSINESS_RULES.md`: the upload normalisation rule and the photo choice for printed documents.
- `docs/DECISIONS.md`: **ADR-X17**, photos normalised at upload; documents embed only decodable images.
- `MANUALS.md`: what to do when "owner photo cannot be read" appears.
- `STATUS.md`, `TODO.md`: X17 done; write the root cause in one line.

## 8. Manual test for the human

1. On your laptop, upload a normal phone photo (3–6 MB) as the owner photo in a new citizen application.
2. Take it through to registration with the demo helpers.
3. Print the card. The owner's face is in the box, the right way up.
4. On the VM, after deploying, run `normalise_photos --dry-run` and read the list, then `--apply`.
5. Re-print one old card with "Re-print (defective card)" and check that the new PDF has the photo.

Commit: `fix(workflow): owner photo printed on the registration card; photos normalised at upload`, footer `Refs: X17`.
