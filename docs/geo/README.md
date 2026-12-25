# docs/geo — DSCC geography sources

What is here and how the ward geography was made (Revision R, R1.1).

| Path | What |
| --- | --- |
| `source/DSCC_E-Rickshaw_Zone_Map_2026.pdf` | The DSCC E-Rickshaw Zone Map (Urban Planning Dept, Nov 2026), 36×23 in, vector PDF. **The source of truth** for colour zones, the 10 administrative zones, the 75 wards and the ward → administrative-zone list. |
| `source/bdg_admin_boundaries.geojson/` | **Not committed** (git-ignored, 130 MB). It is the national OCHA/COD-AB boundary set (admin0–3). Its finest level is the city corporation, so it has **no wards**; it is used only to validate the outer outline (below). |
| `source/DSCC_Zones_Wards_Mahallas_2021-02.pdf` | DSCC's own list "অঞ্চল, ওয়ার্ড ও মহল্লা (সংশ্লিষ্ট গেজেট অনুযায়ী)", a 6-page scan signed by the Urban Planning Department in February 2021 (from the DSCC website, through the Internet Archive copy of 2025-03-27). **The source of the area (mahalla) list.** |
| `../../backend/apps/geo/fixtures/areas.dscc_2021.csv` | That list typed out: 775 areas, all 75 wards. `seed_areas` (part of `seed_all`) loads it **once per file name**, so an administrator's changes stay; a newer list is a new file. Bangla names follow the document (a missing comma split, wards 71–72 turned from boundary descriptions into place names, holding numbers kept where a road lies in more than one ward). **The English spellings are ours, not DSCC's.** |
| `derived/wards_traced.geojson` | Symlink (Linux/macOS; on Windows or in a zip copy the target file) to `backend/apps/geo/fixtures/wards.dscc_map_traced.geojson`: the 75 traced ward polygons (EPSG:4326, simplified to ~4 m). `seed_geo` loads it. |
| `derived/areas_draft.xlsx` | **Draft** area (mahalla) names extracted from the map text (R1.2): `ward_no, name_en, confidence, lat, lon`. Not used: the official list above replaced it (2026-12-25). |
| `derived/preview.html` | Wards over OpenStreetMap tiles for the manual check (`make`-free: `docker compose exec backend python manage.py export_geo_preview`, then copy out, see below). |

## Why the wards are traced from the PDF

The prompt's first choice is the geodash.gov.bd layer `geonode:dhaka_administrative_boundaries`. On 2026-11-23 the host `geodash.gov.bd` did not resolve from the development machine (nor through Google public DNS: SERVFAIL), so the human downloaded a national boundary set instead. It contains Dhaka South City Corporation as **one polygon** and no wards, so every ward uses the fallback in the prompt: **trace from the PDF** (`boundary_source = DSCC_MAP_TRACED`).

| Ward group | Source |
| --- | --- |
| 1–75 (all) | `DSCC_MAP_TRACED` (PDF) |
| geodash.gov.bd | not available; `import_ward_boundaries` accepts such a file later (`--boundary-source OFFICIAL`) |

## Tracing method (`apps/geo/tracing.py`, `manage.py trace_wards_from_pdf`)

1. **Read the vectors** with PyMuPDF: the dash-dot green *ward boundary* strokes, the four filled *colour-zone* polygons (Purple, Blue, Orange, Green: they follow roads), the white-on-blue ward-number markers (75), and the graticule tick marks with their labels.
2. **Georeference.** The map is in WGS84 / **UTM zone 46N** (the graticule leans 1.1°, matching UTM convergence at this longitude). A similarity transform page → UTM (scale, rotation, translation; 4 parameters) is fitted by least squares to the **14 graticule ticks** (5 meridians × top and bottom, 4 parallels: 90°22′…90°30′E, 23°40′…23°46′N). **RMS error 0.52 m, max 0.82 m** (limit 30 m). Scale 8.19 m per PDF point.
3. **Partition.** Ward lines and colour-zone outlines are rasterised (1 px = 1 pt ≈ 8 m) as barriers. Every pixel inside the DSCC outline goes to the ward whose number marker is nearest by *walking distance*, where crossing a barrier costs 60× more than open ground. This closes the small gaps in the dashed ward lines without inventing a boundary, and leaves no gaps or overlaps between wards.
4. **Vectorise** each ward, simplify at 0.5 pt (~4 m), convert to lon/lat.

Run it (the PDF is outside the backend bind mount, so copy it in):

```bash
docker compose cp docs/geo/source/DSCC_E-Rickshaw_Zone_Map_2026.pdf backend:/tmp/map.pdf
docker compose exec backend python manage.py trace_wards_from_pdf --pdf /tmp/map.pdf --out apps/geo/fixtures/wards.dscc_map_traced.geojson
docker compose exec backend python manage.py import_ward_boundaries --source apps/geo/fixtures/wards.dscc_map_traced.geojson --dry-run
docker compose exec backend python manage.py rebuild_zone_geometry
docker compose exec backend python manage.py export_geo_preview --out /tmp/preview.html
docker compose cp backend:/tmp/preview.html docs/geo/derived/preview.html
```

PyMuPDF, numpy and scipy are **dev-only** dependencies (`backend/requirements/dev.txt`); the production image does not contain them and does not need them: it only loads the committed GeoJSON.

## Accuracy

* Georeferencing (ticks): RMS 0.52 m. Independent check: the union of the traced zone polygons against the OCHA "Dhaka South City Corporation" polygon: area 97.9 km² vs 99.0 km², IoU 0.94. The difference is mostly rivers and the map's clipping at the river banks.
* Ward lines come from the PDF drawing; a ward line that the map draws only along a road is as good as the road's position on the map (the map is 1:23,500; 1 mm ≈ 23 m).
* Simplification makes neighbouring wards overlap by thin slivers (≈ 0.02 km² in total across 75 wards, a few metres wide). Zone boundaries are unions of wards, so they are conserved to 0.1 %.
* The four **colour zones follow roads, not wards**. A ward can straddle two colour zones; its *default* colour zone (judged from the map, `assignment_source = MAP_JUDGEMENT`) is only a default, and areas override it (R1.2, R-D3). The traced colour-zone polygons themselves are not stored; the stored zone shapes are unions of wards.
* Some places on the map are not part of any zone (the grey area near ward 63, rivers): they stay outside every ward.

## Licences and attribution

* The zone map is DSCC's own document. Derived shapes are for DSCC's internal use.
* OCHA/COD-AB boundaries (used only for the outline check) are published under CC BY-IGO.
* The preview loads OpenStreetMap tiles: © OpenStreetMap contributors (ODbL). The public tile server is for development only (ADR-012).

## Replacing the boundaries when DSCC supplies GIS data

1. Put the official file in `docs/geo/source/` (GeoJSON, EPSG:4326, one feature per ward with the ward number in a property).
2. `manage.py import_ward_boundaries --source <file> --number-field <field> --boundary-source OFFICIAL --dry-run`, then without `--dry-run`. Ward ids, names (unless a name field is given) and colour-zone assignments are kept; colour-zone and administrative-zone boundaries are recomputed.
3. Review `preview.html`.

## Area labels from the map (R1.2)

`manage.py extract_areas_from_map --pdf <map.pdf> --out areas_draft.xlsx` (`apps/geo/map_labels.py`):

1. The map stores its text character by character, often as text on a path and **in reverse order**. A label is a run of consecutive characters that stay close together; the run is reversed when its characters move against the text direction.
2. Stacked lines of one label are merged by proximity and font size.
3. Labels that are obviously not areas are dropped: roads (Road, Lane, Sarani, Avenue…), rivers/canals, Upazila/District/DNCC, ward and zone labels, graticule and legend text, single letters and numbers.
4. Each label gets a `confidence` (landmarks such as hospitals, colleges, blocks, labels cut off mid-word and slanted road-like labels score lower), is placed with the R1.1 georeference and assigned to a ward by point-in-polygon (empty `ward_no` = outside every ward).

Result on the DSCC map: 696 candidate labels → 651 rows, 632 inside a ward (all 75 wards have rows), 481 with confidence ≥ 0.5. Expect fragments and some landmarks: that is what the human review is for.
