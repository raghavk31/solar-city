# Phase 1 desk research: Singh Nagar, Vijayawada

Compiled 27 Nov 2026. All web pages were read on 27 Nov 2026 unless a different date is given. Every figure below has its source URL, publisher, geography and as-of date. Primary sources (government, DISCOM, OAM API) are kept apart from press reports, and press reports are labelled as such. "Not found" means I looked and found nothing. Where I looked is listed.

---

## 1. Imagery licence, checked at source

### 1.1 What the OAM API says (queried 27 Nov 2026)

Query: `https://api.openaerialmap.org/meta?bbox=80.55,16.45,80.75,16.60` returned 5 records. Per-record detail from `https://api.openaerialmap.org/meta/<id>` and the uploader profiles at `https://api.openaerialmap.org/user/<user_id>`.

| OAM id | Title | Provider field | GSD (m) | acquisition_start (UTC) | uploaded_at (UTC) | Licence field | bbox |
|---|---|---|---|---|---|---|---|
| 680883fecd738b2388b1efdf | VJWD_FLOODS | Bhuvan | 0.0289 | 2025-04-22T18:30:00Z | 2025-04-23T06:09Z | `properties.license` = "CC-BY 4.0" (top-level `license` is null) | 80.62869, 16.522701, 80.649243, 16.536108 |
| 680889decd738b2388b1f6de | VJWD_FLOODS (second copy, same bbox and size) | Bhuvan | 0.0289 | 2025-04-22T18:30:00Z | 2025-04-23T06:34Z | same | same |
| 680889bacd738b2388b1f6b5 | VJWD_FLOODS1 (a single 256 x 256 px tile) | Bhuvan | 0.0289 | 2025-04-22T18:30:00Z | 2025-04-23T06:33Z | same | tiny |
| 66de854dcd0baa0001b61fe9 | vja-floods-2024-singhnagar-06092024-1100 | Vayukah Drones Systems And Services Pvt Ltd | 0.0523 | 2024-09-06T05:30Z to 18:00Z | 2024-09-09T05:19Z | `properties.license` = "CC-BY 4.0" | 80.632336, 16.531699, 80.639128, 16.538739 |
| 66de6a50cd0baa0001b61fe3 | vja-floods-2024-singhnagar-sample | Vayukah Drones | 0.0524 | 2024-09-03T05:30Z to 06:00Z | 2024-09-09T03:24Z | `properties.license` = "CC-BY 4.0" | 80.632724, 16.532243, 80.634359, 16.535791 |

Sensor fields: VJWD_FLOODS "APS-C"; Vayukah "Sony A6100".

### 1.2 OAM's own terms

Source: OpenAerialMap, "Terms and License", https://openaerialmap.org/legal (read 27 Nov 2026). Exact wording:

> "By submitting imagery to OpenAerialMap, you agree to place your imagery into the Open Imagery Network (OIN) through OpenAerialMap. The original copyright remains with the original source or holder of the imagery but you grant OAM to license the imagery as CC-BY 4.0, with attribution as contributors of Open Imagery Network. All imagery is available to be traced in OpenStreetMap."

The page then reproduces the CC BY 4.0 Section 5 disclaimer (no warranty, including of title or non-infringement).

Source: OpenAerialMap, "About", https://openaerialmap.org/about/ (read 27 Nov 2026):

> "All imagery contained in OIN is licensed CC-BY 4.0, with attribution as contributors of Open Imagery Network."

What this means:
- The licence we receive is CC BY 4.0, granted by OAM on the uploader's behalf. The uploader keeps copyright.
- The OSM wiki and an OSM Community thread say the OAM upload form lets uploaders add SA or NC conditions, and that per-image metadata can then differ from the site-wide CC BY 4.0 statement (https://wiki.openstreetmap.org/wiki/OpenAerialMap ; https://community.openstreetmap.org/t/orthophotos-licensed-under-cc-inoam-should-not-be-used-directly-in-osm/112492). I could not find an official OAM statement on which one wins in that case. **It does not matter for us**, because the per-image field and the site-wide terms agree on all five records ("CC-BY 4.0", no NC or SA).
- OAM's terms only cover what the uploader had the right to grant. The disclaimer explicitly gives no warranty of title. So the licence is only as good as the uploader's rights (see 1.4).

### 1.3 Attribution string to use

CC BY 4.0 Section 3(a) requires: the creator's name if supplied, a copyright notice, a link to the licence, and a note of any changes. OAM asks for "contributors of Open Imagery Network". Recommended string (gallery, site footer, WRITEUP.md, and any released crops):

> Imagery: "VJWD_FLOODS" (uploaded by OAM user "Bhuvan deep work", provider listed as "Bhuvan") and "vja-floods-2024-singhnagar-06092024-1100" (Vayukah Drones Systems And Services Pvt Ltd), via OpenAerialMap. © Open Imagery Network contributors. Licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Resampled to about 0.3 m and cropped by the Solar City project.

Put the OAM record links next to it in the methods section: `https://map.openaerialmap.org/` plus the ids above. If only one mosaic is used, drop the other name.

### 1.4 Doubt about who "Bhuvan" is

The evidence points to an individual or small-team uploader, **not** NRSC's Bhuvan geoportal:
- Contact field: the name "Bhuvan deep work" plus a **personal Gmail address** (in the public metadata; I have not copied it here).
- OAM user profile `680867f0cd738b2388b1c980`: display name "Bhuvan deep work", no website, no bio. Its only uploads are the three VJWD records, all uploaded within 25 minutes on 23 Apr 2025.
- NRSC's published products for these floods are satellite inundation maps and a Budameru flood model posted on the AP Space Applications Centre site, for example https://apsac.ap.gov.in/wp-content/uploads/2024/09/Budameru_Flood%20Modelling_NRSC.pdf. I found no NRSC or Bhuvan drone survey of Singh Nagar.
- "Bhuvan" is also a common given name.

Risk: if the uploader is not the person or firm that flew the drone, the CC BY 4.0 grant may not be valid. Searched: web search for NRSC/Bhuvan UAV surveys of the Vijayawada floods, the APSAC flood-map listing, and the OAM user API. Nothing resolves it. The Vayukah records have a company contact on the company's own domain, so they carry less risk.

### 1.5 HOT or OAM disaster activation

- HOT Tasking Manager project **17520, "Andhra Pradesh Flood Mappping 2024"** (spelling as published), organisation OSM India, created 2024-09-04, status archived. Its description is headed "DISASTER ACTIVATION" and covers NTR, Guntur and Prakasam districts. Source: HOT Tasking Manager API, https://tasking-manager-production-api.hotosm.org/api/v2/projects/17520/ (read 27 Nov 2026). **The project's imagery setting is "EsriWorldImagery"**, and its instructions say "Please use ESRI Imagery". It does not mention the OAM uploads.
- No Tasking Manager project names Vijayawada (text search "Vijayawada" returned nothing).
- Conclusion: there was an OSM India / HOT Tasking Manager activation for the September 2024 AP floods. **I found no evidence that either OAM upload was part of it or requested by it.** The Vayukah upload (9 Sep 2024) falls inside the activation window, but that is only timing.
- Also checked: International Charter activation 907 (flood in India) lists satellite products, not these drone mosaics (https://download.disasterscharter.org/web/guest/activations/-/article/flood-in-india-activation-907-).

### 1.6 Capture date of VJWD_FLOODS

- `acquisition_start` = 2025-04-22T18:30:00Z, which is **exactly midnight IST on 23 Apr 2025**, the same day as the upload (06:09 UTC, 11:39 IST). That pattern looks like a date-only form entry or a form default on the upload day, not a real capture time.
- The GeoTIFF header (first 256 KB, range request) holds only GDAL structural metadata. There is no capture date, camera EXIF or processing-software tag, because OAM re-processes uploads into Cloud Optimised GeoTIFFs.
- **The actual capture date was not found.** The floodwater in the mosaic fits the September 2024 Budameru flood. The Vayukah mosaic of 6 Sep 2024 lies inside the VJWD footprint, so a side-by-side look at the overlap (water extent, parked vehicles, tarps) could narrow the date. The only way to confirm it is to ask the uploader through the contact listed on OAM. That is the owner's call.
- Treat "2025-04-22" as the upload date in all writing. Describe the capture date as "unconfirmed, probably September 2024 (floodwater visible)".

---

## 2. Official rooftop solar counts

### 2.1 Which DISCOM serves Vijayawada

**APCPDCL, confirmed.** APCPDCL's own PM Surya Ghar report lists "VIJAYAWADA TOWN" as a division in its NTR circle, with a section named "SEC-AJITSINGHNAGAR" (https://apcpdcl.in/PMSURYAGHAR/pmsgHome, read 27 Nov 2026). The corporate office is at Gunadala, Vijayawada. The same report lists eight districts in APCPDCL's area as of 27 Nov 2026: Bapatla, Eluru, Guntur, Krishna, Markapuram, NTR, Palnadu, Prakasam. Older pages and Wikipedia list six, so the area has changed with the 2025-26 district reorganisation.

### 2.2 Finest-grained primary figure: APCPDCL section level (Singh Nagar)

Source: APCPDCL, "PM Suryaghar Report", https://apcpdcl.in/PMSURYAGHAR/pmsgHome (division and section drill-down through `getPmsgReport?caste=ALL&flag=sec&value=VIJAYAWADA TOWN`). Publisher: APCPDCL. **Data as on 27-NOV-2026** (stamped on the page). Live figures, so they will change. The column the report labels "Installation Completed" is used. "Number of Households" is the report's own label, probably domestic service connections in that unit.

APCPDCL's electrical sections do not match VMC wards. Which sections cover the imagery bbox is a **name-based guess** (see section 3).

| APCPDCL section (division) | "Number of Households" | Installations completed (nos) | Capacity installed (kW) | Inspection completed (nos) |
|---|---|---|---|---|
| SEC-AJITSINGHNAGAR (Vijayawada Town) | 35,938 | 688 | 2,391 | 661 |
| SEC-PAYAKAPURAM (Vijayawada Town) | 25,084 | 589 | 2,018 | 579 |
| SEC-MUTYALAMPADU (Vijayawada Town) | 19,442 | 375 | 1,437 | 365 |
| SEC-MADHURANAGAR (Vijayawada Town) | 22,257 | 420 | 1,488 | 413 |
| SEC-NUNNA (Gunadala) | 32,826 | 526 | 1,831 | 521 |

The same report split by caste category, Ajit Singh Nagar section: SC/ST 27 installations (92 kW); "Other than SC/ST" 660 (2,298 kW). Payakapuram: SC/ST 12 (39 kW); other 577 (1,980 kW). The SC/ST and other rows add to 687 for Ajit Singh Nagar, not the 688 shown under "ALL". That is a one-unit inconsistency in the source.

Derived ratio (my arithmetic on the same source, not an official figure): installations per "household" are 1.9 % in Ajit Singh Nagar section, 2.3 % in Payakapuram and 1.9 % in Mutyalampadu.

**Important caveat.** This report appears to cover only applications made through the national portal (the CAPEX or subsidy route). Its APCPDCL-wide SC/ST total is 2,253 installations, while APCPDCL said in a press report that 1,58,800 SC/ST households had systems under the Utility-Led Aggregation (ULA) programme as of 22 Nov 2026 (see 2.5). So **ULA installations are probably missing from these section counts**. That is my inference from the mismatch; the report does not say so. I found no public ULA report by section or district. The ULA vendor portal (https://apcpdcl.in/GCRTS/) is login-only.

The report also links per-section record downloads (`pmsgreportDownload`). I did not open them because they may hold consumer-level personal data.

### 2.3 Division, district and DISCOM level (same APCPDCL report, as on 27-NOV-2026)

| Unit | "Number of Households" | Installations completed | Capacity (kW) |
|---|---|---|---|
| Vijayawada Town division (NTR circle) | 308,731 | 4,035 | 14,871 |
| Gunadala division (NTR circle) | 292,958 | 4,401 | 20,029 |
| Vijayawada Rural division (NTR circle) | 242,029 | 3,859 | 13,373 |
| NTR circle (4 divisions incl. Nuzvidu) | 1,019,696 | 15,014 | 57,575 |
| **NTR district** (district view) | 777,286 | **10,852** | **42,519** |
| **APCPDCL total, all 8 districts** | 4,303,231 | **67,766** | **241,290** |

The NTR circle and NTR district totals differ because circles and districts have different boundaries. The district view is the one that matches NTR district.

Data-quality flags in this source: in some rows the capacity under "Application Submitted" is implausible (NTR district 17,548 applications against 618,203 kW). One section (SEC-RING ROAD) shows 290 installations against 4,497 kW. The installation columns are otherwise internally consistent.

### 2.4 Vijayawada city and VMC wards

- **Ward level: not found.** No ward-wise rooftop solar figure exists in the APCPDCL report, on the national portal's public pages, in APERC filings or in press coverage. APCPDCL publishes by electrical section, not by ward.
- **City level: not found** as a single figure. Vijayawada city spans the Vijayawada Town division and parts of the Gunadala and Vijayawada Rural divisions, which also take in areas outside the city. Do not add those up and call it the city.
- Searched: apcpdcl.in (report, annual reports and ARR pages), pmsuryaghar.gov.in, ntr.ap.gov.in, VMC news, press.

### 2.5 Andhra Pradesh and APCPDCL: other primary and press figures

Primary (Government of India):
- **Lok Sabha Unstarred Q. 523, answered 22.07.2026** (MNRE), Annexure-I: Andhra Pradesh **9,13,019 applications** and **2,31,280 installations** under PM-SGMBY **as on 16.07.2026**. https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU523_k3dafk.pdf. (In the PDF's layout view the columns look shifted by one row. The raw text order confirms AP = 913019 / 231280.)
- **Lok Sabha Unstarred Q. 1698, answered 29.07.2026** (MNRE), Annexure: Andhra Pradesh **2,54,701 installations**, **2,59,171 households**, CFA released **Rs 1,358.36 crore**, **as on 27.07.2026**. https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU1698_2rIKl9.pdf. Note the rise of 23,421 installations in 11 days compared with Q. 523. I have not reconciled it.
- **MNRE, "State-wise (Location based) installed capacity of Renewable Power as on 31.10.2026"**: Andhra Pradesh "RTS (including PM-Surya Ghar Yojana)" **1,314.54 MW**. This covers all rooftop solar (residential, commercial and government), not only households. Check: 6,898.83 ground-mounted + 1,314.54 RTS + 679.76 hybrid + 88.82 off-grid/KUSUM-B = 8,981.95 MW solar total, which matches the row. https://mnre.gov.in/static/uploads/2026/11/4519bf2a3faca1ef18d71b8a267812a6.pdf
- **PM Surya Ghar national portal (pmsuryaghar.gov.in): not obtained.** The public site is an Angular app. Its bundles call login-gated APIs. No public state or district dashboard URL could be found, and Firecrawl's fetch got HTTP 403. The Lok Sabha annexures above are the portal's figures as released by MNRE.

Press reports (not primary):
- *The Hans India*, 18 Nov 2026, "AP ranks fourth nationally in PM-Surya Ghar scheme" (https://www.thehansindia.com/andhra-pradesh/ap-ranks-fourth-nationally-in-pm-surya-ghar-scheme-1143216). Quotes Special Chief Secretary (Energy) K Vijayanand: AP **7,39,260 households as of 15 Nov 2026**, of which **ULA 5,09,004** (mainly SC/ST) and **CAPEX 2,30,256**. It gives DISCOM figures of APSPDCL 2,00,196, **APCPDCL 1,56,840** and APEPDCL 1,51,968 households. **These three add to exactly 5,09,004, the ULA total**, so they are probably ULA-only, though the article presents them as DISCOM totals. No capacity figure.
- *The Morning Voice*, 24 Nov 2026, "1.58 Lakh Households Get Solar Power Under PM Surya Ghar Scheme" (https://tmv.in/article/158-lakh-households-get-solar-power-under-pm-surya-ghar-scheme). Quotes APCPDCL CMD P Pulla Reddy: SC/ST programme in APCPDCL area, **1,91,242 households targeted (382.48 MW)**, **1,58,800 completed (317 MW) as of 22 Nov 2026**, eight districts.
- *The Hans India*, 26 Jul 2026, "APCPDCL crosses 50K rooftop solar units" (https://www.thehansindia.com/news/cities/vijayawada/apcpdcl-crosses-50k-rooftop-solar-units-1101428): **50,114 connections, 180 MW**; 6,489 up to April 2025. **The page itself is marked as a sponsored post** ("content and claims are solely the responsibility of the sponsor"). Treat it as APCPDCL's own claim. AIR News carried the same figure (https://newsonair.gov.in/apcpdcl-crosses-50000-rooftop-solar-connections-under-pm-surya-ghar-scheme/).

Not found: APERC tariff-order or ARR tables giving rooftop solar counts by circle (looked at the apcpdcl.in ARR filings index only, not every PDF). NREDCAP pages gave no counts.

---

## 3. Which wards and localities the imagery covers

### 3.1 Localities (OpenStreetMap)

Source: OSM through Overpass (place nodes) and Nominatim reverse geocoding on a 3 x 3 grid, run 27 Nov 2026. © OpenStreetMap contributors, ODbL. OSM place points are approximate.

- **VJWD_FLOODS bbox (80.6287-80.6492 E, 16.5227-16.5361 N)**: Ayodhya Nagar, Devi Nagar, Rama Krishna Puram (RK Puram), Muthyalampadu, Satyanarayana Puram, "Pushpatotha Nagar" (OSM spelling), Cement Factory Colony and New Rajarajeswari Peta, with Madhura Nagar on the east edge.
- **The Ajit Singh Nagar point in OSM (16.5395 N, 80.6405 E) is just north of the VJWD bbox.** So VJWD mostly shows the localities south of Singh Nagar proper. Payakapuram (16.549 N) is outside it.
- **Vayukah 6 Sep 2024 mosaic (to 16.5387 N)** reaches into the southern edge of Ajit Singh Nagar and RR Peta.
- In writing, "Singh Nagar area" is fair as a general flood-area name. "Ajit Singh Nagar, Devi Nagar, RK Puram and neighbouring colonies" is more accurate.

### 3.2 VMC wards

- **VMC redrew its wards in September 2026, from 64 to 86 divisions** (Gazette notification reported by *The Hans India*, 15 Sep 2026, https://www.thehansindia.com/news/cities/vijayawada/ward-strength-increased-1122385, press). The Vijayawada Central constituency (VMC Circle-II) now holds Division 1 and Divisions 59 to 86. Ajit Singh Nagar lies in Central constituency per *The Hans India*, 22 Dec 2021 (press). **The new division numbers for these localities were not found.** The gazette itself was not found online. Searched: Hans India, Deccan Chronicle, the cdma.ap.gov.in VMC page and web search for the gazette.
- Old 64-division numbers (press, pre-2026): Ajit Singh Nagar was "59th Division" (Deccan Chronicle, earlier council term) and Vambay Colony was in the "60th division" (*The Hans India*, 20 Dec 2021, https://www.thehansindia.com/news/cities/vijayawada/vijayawada-vambay-colony-lacks-basic-facilities-even-after-years-720626).
- The only open ward GIS layer is DataMeet's **77-ward** Vijayawada set (CC BY-SA 2.5 IN, committed 12 Apr 2018, https://github.com/datameet/Municipal_Spatial_Data/tree/master/Vijayawada, also served by bharatlas.com). It matches neither the 64-division nor the 86-division scheme. Using it anyway, by grid sampling: VJWD bbox is about 35 % ward 42, 21 % ward 21, 20 % ward 20, 12 % ward 23, 8 % ward 22, 3 % ward 18 and under 1 % ward 24. The Vayukah mosaic is about 86 % ward 42, 7 % ward 20 and 7 % ward 43. Ward 20's polygon looks invalid (its stated area is tiny), so its share is unreliable. **Do not cite these numbers as current wards.**

### 3.3 Housing type (press reports and one planning document)

- Ajit Singh Nagar: "once considered as slum area"; poor families and slum dwellers were given house sites in the 1960s; now described as middle class with apartments; "more than 40,000 people". *The Hans India*, 22 Dec 2021, https://thehansindia.com/news/cities/vijayawada/vijayawada-once-a-slum-ajit-singh-nagar-now-teems-with-middleclass-721115 (press).
- Devi Nagar: "one of the most backward colonies in Vijayawada city", between the railway tracks, Vambay Colony and the Budameru drain, with encroachments noted. *The Hans India*, 29 Dec 2021, https://thehansindia.com/news/cities/vijayawada/devi-nagar-most-backward-colony-in-vijayawada-city-722103 (press).
- Vambay Colony (Valmiki Ambedkar Awas Yojana): a VMC-built **resettlement colony**, about 12 years old in 2021, where "thousands of families from different areas of the city were relocated". Individual houses on 40 sq yd plots plus G+3 blocks; mostly daily-wage workers; about 6,000 people. *The Hans India*, 20 Dec 2021 (URL above, press). DataMeet/bharatlas place it in old ward 42 with Devi Nagar and RK Puram. Whether it falls inside the VJWD bbox is not confirmed.
- Budameru encroachment and flooding: NewsMeter, Sept 2024, https://newsmeter.in/top-stories/encroachments-ill-planning-how-peaceful-budameru-turned-ferocious-to-drown-vijayawada-735609 (press).
- No census slum list matched to these localities was found. A VMC solid-waste plan names sanitary divisions including Azith Singh Nagar, Ramakrishnapuram and Devi Nagar but gives no housing data (http://www.ourvmc.org/ph/Draft_CSP.pdf).

---

## 4. Solar water heaters

- **No figure found for Vijayawada or for Andhra Pradesh** on solar water heater ownership or installed collector area.
- National survey figure: CEEW, *India Residential Energy Survey (IRES) 2020: Awareness and Adoption of Energy Efficiency in Indian Homes*, Oct 2020 (21 states, about 15,000 households, survey 2019-20): "just half a per cent use solar water heaters" (all-India, among households). https://www.ceew.in/sites/default/files/CEEW%20-%20IRES%20Awareness%20and%20adoption%20of%20EE%20in%20Indian%20homes%2007Oct20.pdf. In the same report, Figure 21 gives the share of households heating water for bathing. Read from the PDF text layer, it puts **Andhra Pradesh at about 80 %**, against roughly half nationally. Most households heat water on LPG stoves or chulhas. The 80 % comes from the chart's text layer and has not been checked against the rendered chart. No AP-specific solar water heater share is printed.
- CLASP and BEE, *Residential Energy Consumption Patterns and Appliance Ownership in India: Insights from a 2024 Household Survey*, May 2026 (4,321 households, 20 states including AP): "only 6% own water heaters", 97 % of them middle or upper class. It analyses electric geysers and does not split out solar. https://www.clasp.ngo/wp-content/uploads/2026/05/Report_Residential_Energy_Consumption_Survey_India.pdf
- Building rules: the AP Building Rules of 2012 required solar water heating only for group housing of 100+ units, hospitals and hotels (search result summary; the 2017 consolidated text was not checked). This would not touch small independent houses in Singh Nagar.
- Searched and not found: MNRE state-wise solar water heater collector-area tables (Lok Sabha archive eparlib.sansad.in refused connections), NREDCAP website, Census 2011 (no such question), NFHS (no such question).
- Site observation already in DECISIONS.md (27 Nov 2026): no clear solar water heater in 16 sample patches.

---

## What this means for the study

- **Licence: usable, with one open risk.** OAM's terms grant CC BY 4.0 with "Open Imagery Network contributors" attribution, and every record agrees. Use the attribution string in 1.3. The weak point is VJWD_FLOODS: the uploader looks like an individual with a Gmail address, not NRSC, and OAM gives no warranty of title. The Vayukah mosaics are the cleaner choice for any crops that get published.
- **Capture date:** call VJWD_FLOODS "capture date unconfirmed, probably September 2024". Never call it April 2025. Its OAM date is an upload-day placeholder.
- **The best denominator is APCPDCL section level, and it is better than anything found for Delhi.** Ajit Singh Nagar section: 688 installations and 2,391 kW as on 27 Nov 2026. That is still an electrical section with unpublished boundaries, not the imagery footprint, so the comparison stays indicative. Freeze a dated snapshot of the report (an HTML save) before the comparison, because the page is live.
- **The official count is probably an undercount.** The section report seems to leave out the large SC/ST ULA free-solar programme: 1,58,800 APCPDCL households by Nov 2026 in the press, against 2,253 SC/ST installations in the report. If the imagery shows more arrays than the section figure suggests, this is a likely reason. Say so in the writeup rather than calling it model error.
- **No ward figure exists, and the ward map just changed** (64 to 86 divisions, Sept 2026). Describe the site by locality names and the bbox, not by ward number.
- **Housing mix suits the stratified sampling plan:** an ex-slum colony that is now mixed and middle class (Ajit Singh Nagar), a poor colony by the drain (Devi Nagar), and a resettlement colony with G+3 blocks (Vambay). Use those three as strata in Phase 2.
- **The water-heater hypothesis is weak here.** About 80 % of AP households heat bathing water, mostly on stoves, and solar water heaters are about 0.5 % of households nationally. Nothing shows high uptake in Vijayawada, and none were seen in the sample patches. Keep the fourth label key, but expect blue tarps, water tanks and dish antennas to be the main false-positive classes.
- **Blockers for the owner:** (1) whether to contact the OAM uploaders to confirm the VJWD capture date and rights; (2) whether to file an RTI or email APCPDCL for ULA installations by section and for section boundary maps; (3) the VMC 86-division gazette, if ward framing is wanted at all.
