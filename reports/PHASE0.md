# Phase 0: imagery options (Delhi)

Bar: 0.5 m/px or better (ideally 0.3 m), licence that permits ML inference, and
ideally redistribution of image crops (the failure gallery and the released labels
need that).

| Source | Resolution over Delhi | Licence / access | Verdict |
|---|---|---|---|
| Bhuvan / Bhoonidhi (NRSC) | Cartosat-3 PAN+MX 0.45 m listed | Finer than 5 m is priced via NSIL; free only to government entities. Open data is coarser than 5 m | Priced for an independent researcher. NSIL (Nov 2026): licence terms acceptable, research discount only for government entities. Free or discounted only via a government institution such as IIT Delhi |
| Planet E&R Basic | PlanetScope, about 3 m | University email required; Basic plan excludes SkySat per Planet support | Fails resolution and eligibility |
| Mapbox Satellite | Likely sub-metre | Product Terms (20 Oct 2026) s.1.5(ii) bars using the service to train or operate ML; s.2.8.1 bars distributing content via screenshots or static images | Out |
| OpenAerialMap | None. Zero images over Delhi or the wider NCR (checked 2026-11-12) | CC-BY 4.0, redistributable | Out: no coverage |
| Esri World Imagery | Sub-metre in cities | Automated extraction allowed non-commercial inside ArcGIS, derived rasters not shareable outside the originator's org, 150k tile cap. A Nov 2025 terms notice also bars ML-generated external databases | Conflicts with publishing the gallery and labels. Needs ArcGIS Pro + Image Analyst |
| Google Earth Engine (public catalog) | Nothing free at 0.5 m or finer over Delhi. SkySat public set is about 0.8 m, 2014 to 2016, Delhi coverage unverified. NICFI is 4.77 m and not public. NAIP is US only | Non-commercial research use allowed (terms 2.1) | Out: fails resolution |

Google Maps, Earth and Bing are excluded by the brief. Google's Map Tiles policy
explicitly bars image analysis and object detection.

## Recommendation
No free source verified as clearing both bars. Next checks, in order:
1. Done: OpenAerialMap has no Delhi coverage (see below).
2. Email NSIL/NRSC (bhoonidhi@nrsc.gov.in, data@nrsc.gov.in) asking for academic or
   research terms and a quote for Cartosat-3 over one Delhi area.
3. Done: Mapbox ruled out (see below).
4. If all fail, run the fallback: hand-collected rooftop images from permitted sources.

## Delhi official counts (Phase 1 preview, from press reports, not yet primary-sourced)
- BSES (BRPL + BYPL): more than 13,600 connections, about 260 MWp
- TPDDL: 10,466 systems, 160.3 MWp as of April 2026
- Granularity is DISCOM level. Ward level not found. Comparison must be indicative.
  Note TPDDL (north/northwest) and BYPL (east/central) cover different areas, so the
  study area should sit wholly inside one DISCOM's territory.

## OpenAerialMap check (2026-11-12)
Queried `https://api.openaerialmap.org/meta` with `limit=100`:
- Delhi bbox 76.8,28.4,77.4,28.9: 0 results.
- Wider NCR bbox 76.0,28.0,78.0,29.5: 0 results.
- Control, South Asia bbox 68,6,98,36: 1,019 results, so the query itself works.
  Holdings are mostly drone surveys in Nepal and Bangladesh, plus scattered Indian
  sites (Raichur, Vijayawada, Rajasthan villages). Nothing in or near Delhi.
Verdict: OpenAerialMap is out for this study area.

## Mapbox terms check (2026-11-12)
Read: Terms of Service (last updated 31 March 2024) and Mapbox Product Terms PDF
dated 20 October 2026, linked from mapbox.com/legal/product-terms. Deciding clauses,
verbatim from the Product Terms:

- s.1.5: "Customer shall not ... (ii) use the Service Offerings to train, operate or
  improve machine-learning or artificial intelligence (AI) technologies (except with
  respect to Mapbox Traffic Data and Mapbox Movement Data only if expressly permitted
  under an active Order)".
- s.1.6: "Customer shall not trace or otherwise derive or extract content, data and/or
  information from the Service Offerings except that Customer may use Studio or
  third-party software to trace Mapbox Maps solely comprised of satellite imagery to
  produce derivative vector datasets (i) for non-commercial purposes or (ii) for
  OpenStreetMap."
- s.2.8.1: "Customer shall not distribute Licensed Map Content, including from a cache,
  by proxying, or by using a screenshot or other static image instead of accessing
  Licensed Map Content directly from the Mapping APIs."

Reading: s.1.6 would allow non-commercial tracing of rooftops into vectors, but s.1.5(ii)
separately bars operating ML on the service, and running a detection model over the
tiles is exactly that. s.2.8.1 rules out publishing crops for the failure gallery.
Verdict: out for this study. Not legal advice; the only route back in would be a
written exception from Mapbox.

## Google Earth Engine check (2026-11-12)
Terms (earthengine.google.com/terms, last modified 29 Sep 2022), 2.1(c): "Services can
be used only for Non-Commercial Activities or Government Research Activities." So the
licence is fine; the catalog is not. Checked:
- NAIP: continental US only.
- Planet NICFI Asia: "Pixel size: 4.77 meters", "not publicly accessible".
- SKYSAT/GEN-A/PUBLIC/ORTHO/RGB: "approximately 0.8m per pixel", CC-BY-4.0, dates
  2014-07 to 2016-12. Fails the 0.5 m bar and predates most Delhi rooftop PV.
- Other sub-metre collections seen are national datasets for the US, Netherlands and
  Switzerland.
The basemap shown in the Code Editor is Google Maps imagery, excluded by the brief.
Only about 40 percent of the catalog listing was read line by line, so this is not an
exhaustive search, but no India sub-metre collection is known to exist there.
Verdict: out on resolution.

## Useful by-product: Google Open Buildings v3
Building footprints for India (country list includes "IND India"), "derived from
high-resolution 50 cm satellite imagery", inference May 2023. Licence: "Creative Commons
Attribution (CC BY-4.0) license and the Open Data Commons Open Database License (ODbL)
v1.0 license ... you can pick which of the two licenses you prefer". Cite Sirko et al.
2021, arXiv:2107.12283. Not imagery, but usable in Phase 1 (rooftop counts in the study
area) and Phase 2 (stratified sampling of rooftops to label).

## NRSC / NSIL replies (2026-11-13)
- NRSC (DPOG support): standard reply. Finer than 5 m is priced via NSIL. Cartosat-3 is
  tasked on demand only ("No default Imaging collections are done"), so archive
  coverage over the study area is not guaranteed. Cartosat-2S (0.6 m PAN, 0.65 m
  merged) has archive from 2017 but fails the 0.5 m bar. Cartosat-3 merged is 0.45 m.
- NSIL: shared a price catalogue. Research discount applies to government entities
  only. Licence terms reported acceptable by the project owner. Minimum order area and
  delivery time not stated.
- Catalogue prices (as reported by the project owner from the NSIL catalogue; GST and
  archive-vs-tasking pricing not stated):
  | Product | Scene size | Price |
  |---|---|---|
  | Cartosat-3 0.45 m ortho-rectified | 17 x 17 km | Rs 4,810 |
  | Cartosat-3 0.45 m pan-sharpened | 10 x 10 km | Rs 2,400 |
  | Cartosat-2S 0.6 m geo ortho-kit | 9.8 x 9.8 km | Rs 2,060 |
  | Cartosat-2S 0.6 m ortho-rectified | 9.8 x 9.8 km | Rs 3,400 |
  All free for government entities.
- Still to record: exact licence wording, verbatim.

## Second sweep of global sources (2026-11-13)
| Source | Resolution | Eligibility / licence | Verdict |
|---|---|---|---|
| DINAMIS (CNES facility for Airbus Pleiades 0.5 m, Pleiades Neo 0.3 m, SPOT) | 0.3 to 0.5 m | Membership is per institution (labs, universities); "other countries around the world" eligible. Non-EU members "do not have access to requests for new imagery (archives, programming)", only free download of products DINAMIS already bought. Footnote: "Nationality restrictions may apply" for Pleiades/Neo. Licence PDFs not yet read | Lead, via an institution (IIT Delhi). Check the DINAMIS catalogue for scenes already bought over Delhi |
| Survey of India drone survey of Delhi | Drone, cm-level | About 550 sq km mapped, shared with DDA and MCD (press report). No public release found | Lead, institutional. Ask via IIT Delhi or DDA |
| ESA Third Party Missions (Pleiades, WorldView) | 0.3 to 0.5 m | Pleiades terms (Oct 2024): users in ESA Member and Cooperating/Associate States only. WorldView: ESA states, EU, China (Dragon) | Out: eligibility |
| NASA CSDA (Maxar, Planet SkySat, Airbus, BlackSky) | Sub-metre | US-government-funded researchers | Out: eligibility |
| European Space Imaging open data / Green Deal / Copernicus CCM | WorldView | EU institutions, EU research projects, EU member-state applicants; coverage Europe-focused | Out: eligibility |
| Vantor (ex-Maxar) Open Data Program | 0.3 to 0.5 m | CC BY-NC 4.0, disaster events only; only India event found is Uttarakhand 2021 | Out: no Delhi coverage |
| Satellogic EarthView (AWS, Hugging Face) | 1 m | Gated; licence not read | Out: resolution |
| OpenEarthMap | 0.25 to 0.5 m | No Indian region in the attribution table | Out: no coverage |
| Soar SkyMap50 | 0.5 m | Paid; free tier is Landsat/Sentinel | Out under no-paid-imagery decision |
| Airbus OneAtlas academic licence / free trial | 0.3 to 0.5 m | Paid academic pricing; trial at Airbus's discretion, 30 days | Paid; licence unread |
| OSM India data sources | n/a | Lists Bing/Esri/Maxar tracing only; no Indian government imagery | Nothing new |
| Existing Delhi rooftop PV datasets | n/a | None found. Pune dataset is a solar-potential table from OSM footprints, not imagery | Nothing usable |

Verdict: no new source is free to an independent researcher outside Europe and the US.
Both new leads (DINAMIS, Survey of India drone data) need an institution, which points
again to IIT Delhi.
| Google DeepMind PARDIG and SatWeave (released 2026-11-13) | PARDIG: precipitation, about 10 km, 15-min. SatWeave: hourly global mosaic from six geostationary weather satellites, 17 channels | Open datasets behind WeatherNext 3 | Out: weather data, kilometre scale. Possible later use for cloud cover and irradiance in PV output modelling, not for detection |
