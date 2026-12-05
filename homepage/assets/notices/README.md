# The files of the notices

A notice may point at a file here — a PDF of a gazette, a form, a picture. The link is built by
`js/site.js` from the `file` field of the entry in `homepage/content/notices.json`:

```json
{ "date": "2026-12-05", "bn": "…", "en": "…", "file": "notice-2026-12-05.pdf" }
```

The file itself goes **in this folder**, with the name the entry names. A notice without a
`file` field is shown as plain text — no link, no missing file.

Keep the names short and ASCII: they end up in a URL.
