# Official Urdu-language statute sources: research note

Retrieval date for every claim below: **2026-11-11**, unless a different date is quoted from the source itself.
Tooling limit: I had WebFetch and WebSearch only (no shell, no curl, no pdftotext). I could not run text extraction on any PDF, so every "text layer" statement is either an inference from embedded font metadata or a visual page render, and is labelled as such.

## 1. What I could and could not verify

Verified by fetching the live page:
- Punjab Code Urdu listing and one Urdu article page and its PDF (22 pages).
- KP Code Urdu listing, two Urdu law pages, and one Urdu PDF.
- Sindh Code Act listing (English page 1 only), and one Urdu PDF (50 pages).
- Balochistan Code home page and its Urdu-interface page.
- PID press release of 7 Feb 2024 on the federal Urdu launch.

NOT verified (blocked):
- **pakistancode.gov.pk: every fetch failed with "unable to verify the first certificate"** (tried http/https, with and without www, /urdu/index.php, /english/UHyrdu.php, /english/sHyuRiF.php, the FAQ page, and the Publication of Laws Act PDF). na.gov.pk fails the same way. Everything below about the Pakistan Code's Urdu section comes from WebSearch snippets of pages I could not open. Operationally: a scraper must tolerate or pin an incomplete certificate chain on these hosts, or fetch via a client with the intermediate installed. This is a separate finding for the scraper owner.
- Total counts for Urdu on Pakistan Code, KP, Sindh and Balochistan (not displayed on any page I could open).
- Whether any PDF has a usable Unicode text layer.
- Any primary-source statement of which language version is authoritative (none found).
- pabalochistan.gov.pk/acts: the dedicated fetch returned nothing; only the home page was retrieved.

## 2. Summary table

| Portal | Official Urdu text? | Format (observed) | URL pattern for Urdu | Linked to English of same instrument? | Approx. count | Terms of use |
|---|---|---|---|---|---|---|
| Pakistan Code (federal), pakistancode.gov.pk | Yes per ministry press release; UNVERIFIED by me (site unreachable) | Unknown. One third-party repo says ~50 Urdu PDFs have an empty/unusable text layer (unverified) | Search-snippet only: `/english/UHyrdu.php` ("Urdu Laws" list); PDFs live under `/pdffiles/administrator<hash>.pdf` | Unknown | PID 7 Feb 2024: 995 federal laws on site, Urdu only for "most frequently viewed"; Dawn: "approximately 35" at launch; LawCodex README: "50 laws (incl. the Constitution)". Three conflicting figures. | Not retrieved |
| Ministry of Law, molaw.gov.pk | Menu entry "Urdu Laws" pointing to `molaw.gov.pk/urdulaws.html` | That URL returned HTTP 404 | n/a | n/a | n/a | n/a |
| Punjab Code, punjabcode.punjab.gov.pk | Yes, a full Urdu interface and Urdu article pages | PDF (Urdu, Nastaleeq font with ToUnicode map embedded, 22 pp for the sample; text layer inferred, not extracted) | List: `/urdu/get_laws`, `/urdu/alphabetical/all/50/{offset}`. Article: `/urdu/show_article/{id}`. PDF: `/uploads/articles/{Urdu-title}.pdf` | No. Urdu article page carries only a generic link to the English home page; the encoded article ID did not resolve to English text (English page said "File not found") | Urdu list: **851** entries (laws + rules category). English `/en/get_laws`: 746 entries. Not the same categories necessarily; unexplained | Footer: "for information purposes"; disclaimer page says users act at own risk, no statement on reuse or authoritative language. © Government of Punjab |
| Sindh Code, sindhlaws.gov.pk | Yes, per-instrument Urdu and Sindhi PDFs for a minority of entries | PDF (sample Urdu PDF is 50 pp, bilingual headings; text layer inferred from font maps only) | English `setup/Publications_SindhCode/PUB-xx-nnnnnn.pdf`; Urdu `...-U.pdf`; Sindhi `...-S.pdf` or `...-U-S.pdf` (suffix not consistent). Listing: `Alpha.aspx?pg=ACT|ORDINANCE|RULE` (ASP.NET postback paging) | Yes, English, Urdu, Sindhi links sit on the same listing row for the same PubID | Only 6 of 30 Acts on page 1 had a live Urdu link (about 20%); total not shown (at least 11 pages) | No terms page seen. Page carries "© 2026 All Rights Reserved" and a disclaimer that official legislation is authoritative |
| KP Code, kpcode.kp.gov.pk | Yes: Urdu list of laws with Urdu titles and Urdu PDFs | PDF (Urdu; sample renders as Urdu text; Noori-type font; text layer not verified) | List: `/homepage/urdu` then `/homepage/search_by_year_urdu/{yearID}` (year IDs are not the year). Law: `/homepage/lawDetails/{id}`. PDF: `/uploads/{name}.pdf` (English-style filename, Urdu content) | Partly. Same `lawDetails/{id}` family; no per-law English link; English name only in PDF filename | English list: **575** records. Urdu total not displayed (year index spans 96 year links) | "Developed only for informational purposes", subject to a Disclaimer; `/homepage/disclaimer` returned 404 |
| Balochistan Code, balochistancode.gob.pk (note `.gob.pk`, not `.gov.pk`) | Urdu interface exists (`/urdu`); Urdu law texts NOT observed | Only the Constitution PDF link appeared; no per-law links on the pages I got | Listing: `laws_rules.aspx?wise=...&opento=...&dst=...`; viewer `pdfviewer.aspx?embd=<file>.pdf` | Urdu page links back to English home only | Not shown | Not seen |
| Provincial Assembly of Balochistan, pabalochistan.gov.pk | No Urdu section observed (home page); Acts page not retrievable | PDFs at `/storage/{id}/{hash}_{name}.pdf` | n/a | n/a | n/a | n/a |
| Gazette of Pakistan / NA / Senate | Not established | n/a | n/a | n/a | n/a | n/a |

Hostname note: `balochistancode.gov.pk` does not resolve (ENOTFOUND). `code.punjab.gov.pk` refused connection (ECONNREFUSED). The live hosts are `punjabcode.punjab.gov.pk` and `balochistancode.gob.pk`.

## 3. Per-portal detail

### 3.1 Federal

**Pakistan Code.** Could not open. What I can attribute:
- Press release PR No. 53, Islamabad, 7 Feb 2024: the Law Minister launched "Urdu translation of federal laws"; website hosts 995 federal laws; "most frequently viewed Laws have been uploaded so far"; accessible at www.pakistancode.gov.pk and Android/iOS apps; purpose "to provide easy access to the general public in national language i.e. Urdu". Source: https://pid.gov.pk/site/press_detail/24543 (fetched).
- Dawn, 8 Feb 2024: "approximately 35 laws in Urdu". https://dawn.com/news/1812144/federal-laws-now-in-urdu-on-website-mobile-app (fetched).
- Radio Pakistan, 7 Feb 2024: no count given. https://radio.gov.pk/07-02-2024/law-ministry-launches-website-mobile-apps-for-federal-laws (fetched).
- Search snippet only (page not opened): "Urdu Laws" page at https://pakistancode.gov.pk/english/UHyrdu.php; Pakistan Code URL families seen in search results: `/english/sHyuRiF.php`, `/english/LGu0xAD?alp=`, `/english/UY2Fq...-sg-jjjjjjjjjjjjj` (per-Act page, encoded), `/pdffiles/administrator<32hex>.pdf` (Act PDF).
- Third-party (not official): LawCodex README says Pakistan Code publishes "Urdu translations of 50 laws (incl. the Constitution) as PDFs" with text layer "empty or unusable (glyphs without Unicode mapping)". https://github.com/LawCodex/pk. This is a claim about glyph mapping that I did not reproduce; treat as a hypothesis to test with pdftotext. If true, Urdu from this portal would need OCR.
- Whether the Urdu entries are linked to the English Act page by shared ID: not observable.

**Ministry of Law (molaw.gov.pk).** Home page menu lists "Urdu Laws" at https://molaw.gov.pk/urdulaws.html; that URL returned 404 on 2026-11-11. A National Assembly question reply (search snippet; PDF not opened due to TLS failure) says the Constitution was translated into Urdu by the ministry's Translation Wing and published 04-06-2018: https://na.gov.pk/uploads/documents/questions/1626428336_841.pdf.

**NA / Senate / Gazette of Pakistan.** Not established. NA host fails TLS. Senate Acts list exists (https://senate.gov.pk/en/acts.php, search result only). No Urdu statute set found.

### 3.2 Punjab (https://punjabcode.punjab.gov.pk)
- Urdu home `/urdu/index`; Urdu list `/urdu/get_laws` shows "Showing 1 to 50 of 851 entries", 20/50/100 per page, paging `/urdu/alphabetical/all/50/{offset}`.
- Sample: Antiquities Act 1975, `/urdu/show_article/ATNRbws4BTc-`, download `https://punjabcode.punjab.gov.pk/uploads/articles/آثارِ_قدیمہ_ایکٹ،1975.pdf` (22 pp; first page rendered: Urdu contents page; font Jameel Noori Nastaleeq with ToUnicode map, so a text layer is likely but NOT verified).
- English list `/en/get_laws`: 746 entries, paging `/en/alphabetical/all/100/{offset}`.
- Matching: the Urdu article ID did not resolve to an English article when substituted into `/en/show_article/` (page reported "File not found"). No cross-language ID relation observed. Title-based matching would be needed.
- PITB 8 May 2015: laws "being translated from English to Urdu"; ongoing, no number. https://pitb.gov.pk/node/543. Tribune 2015 says Urdu translation of laws since 1947 is available (search snippet): https://tribune.com.pk/story/872253/law-portal-all-provincial-laws-now-accessible-online (fetch returned 403).
- Disclaimer (https://punjabcode.punjab.gov.pk/urdu/page/disclaimer, fetched): English body; use at own risk; tampering penal; silent on reuse and on which version is authoritative.

### 3.3 Sindh (https://www.sindhlaws.gov.pk)
- Language switch: `SindhIndex.aspx`, `SindhIndex_Urdu.aspx`, `SindhIndex_Sindhi.aspx`. The Urdu interface uses the same listing URLs as English; only the interface labels differ.
- Alphabetical Act list `Alpha.aspx?pg=ACT`: 30 rows per page, paging by ASP.NET `__doPostBack(... 'Page$N')`, at least 11 pages. A plain GET fetches page 1 only; a scraper must replay the postback with `__VIEWSTATE`.
- Each row can carry three file links: English `PUB-NEW-19-000031.pdf`, Urdu `PUB-NEW-19-000031-U.pdf`, Sindhi `...-U-S.pdf` (another row used `PUB-15-000519-S.pdf`). Grey/unlinked means not available. The project's own scraper `e:\Nizam_e_Qanoon\data\sindh_scraper.py` already records `urdu_available` and `sindhi_available` per entry, using this convention (read only lines 20, 221, 401-412).
- Page 1 yield: Urdu on 6 of 30 Acts (Sindh Service Tribunals (Second Amendment) Act 2015; Adaptation of Laws Order 1975; Forest (Sind Amendment) Act 1972; Institute of Music and Performing Art Act 2021; Larkana Development Authority (Amendment) Act 2014; Local Government (Second Amendment) Act 2019). Plus one in Most Viewed: Kidney Centre PG Training Institute Ordinance 2001. One page is not a sample; the full count should come from the project's existing Sindh scrape (`data\sindh_code-20260817T003015Z-1-001.zip`, not opened).
- Sample Urdu PDF `setup/Publications_SindhCode/PUB-15-000519-U.pdf`: 50 pp; page 1 renders as Urdu with English parentheticals ("Contents", "Short Title and Commencement"). Text layer not verified.
- Separate Dawn items (undated, secondary) say the Sindhi Language Authority was translating law books into Sindhi; not about this portal.
- Terms: none seen; disclaimer line states official legislation is authoritative (in the context of AI-generated info).

### 3.4 Khyber Pakhtunkhwa (https://kpcode.kp.gov.pk)
- Urdu index `/homepage/urdu` (96 year links, 1860 to 2047 as printed) -> `/homepage/search_by_year_urdu/{yearID}` (e.g. 164 = 1860, 3 = 1947) -> `/homepage/lawDetails/{id}`. Each year page shows "کل قانون ملا: N".
- English list `/homepage/list_all_law`: "Total Records Found 575", 15/page, `/homepage/list_all_law/0/15/{offset}`. Urdu total not displayed; year-page sampling gave 1 law for 1860 and 1 for 1947.
- Law pages show an Urdu title and one Download link. Sample 1: `lawDetails/463` -> `/uploads/Societies_registration_Act_1860.pdf`. I fetched it and rendered page 1: it is Urdu body text (a plain-language Urdu rendering with its own section wording), no gazette marking, no statement on authority. Sample 2: `lawDetails/1052` -> `/uploads/1947_03_Act_No_III_The_Khyber_Pakhtunkhwa_Abolition_of_Haq_i_Tora_Act_1946.pdf` (not opened).
- English-named files can therefore hold Urdu text. Do not infer language from filename.
- No per-law English counterpart link; the English-name appears only in the filename. Likely the same `lawDetails` ID space as the English list (the 1052 and 463 pages were reached from the Urdu index and carry Urdu titles); not verified that English list items share those IDs.
- Terms: "developed only for informational purposes"; disclaimer URL I guessed returned 404.

### 3.5 Balochistan
- `balochistancode.gob.pk` (home, English) states it is the Law & Parliamentary Affairs Department's repository maintained by the Science & IT Department; Urdu toggle at `/urdu`. The Urdu page has Urdu browse labels and the same `laws_rules.aspx?wise=...&opento=...&dst=...` listing; dst IDs: Acts 3, Ordinances 5, Service Rules 1, General Rules 2, Gazette Notifications 7, Bye Laws 8, Regulations 9, Policies 10. Only a PDF link for the Constitution of Pakistan appeared. I did not get a listing page with instruments, so I cannot say whether Urdu instrument texts exist there. Per-law PDFs open in `pdfviewer.aspx?embd=<file>.pdf`.
- Compilation: APP reports laws 1812 to 2021 in six volumes uploaded to the department website (https://www.app.com.pk/?p=597464, https://quettavoice.com/?p=22731); languages not stated.
- Provincial Assembly (https://pabalochistan.gov.pk/): navigation English only; Acts under `/acts`; PDFs `/storage/{id}/{hash}_{name}.pdf`. I could not retrieve `/acts` directly. Search results show recent Acts (e.g. CPC (Balochistan Amendment) Act 2026) as English notifications.
- The ~12 Urdu-only Balochistan Acts in the project corpus: I found no official page that confirms or explains this. Unresolved. Recommended route: ask the Law Department or Assembly Secretariat which instruments were enacted in Urdu, or check the original Gazette.
- A third-party search snippet mentions an Urdu translation of the Balochistan Wildlife Protection Act 1974 (not opened; not confirmed as official).

## 4. Legal status of Urdu (primary sources only)

- **Article 251(1)**: I fetched only a private mirror (https://pakistani.org/pakistan/constitution/part12.ch4.html), which quotes "The National language of Pakistan is Urdu, and arrangements shall be made for its being used for official and other purposes" with a fifteen-year period from the commencing day. That is not an official source. The official Constitution PDFs (pakistancode, na.gov.pk) were unreachable (TLS), and the KP-hosted `uploads/Pakistan_Code.pdf` was compressed and unreadable by my tool. So Article 251 is **not verified against an official source this session**; the text needs a quick pdftotext check of an official copy.
- **Publication of Laws of Pakistan Act, 2016 (Act XIII of 2016)**: search results indicate Pakistan Code hosts it at https://pakistancode.gov.pk/pdffiles/administrator2c06120ab1557a3a4d49b5cab1c70811.pdf and that it requires an Urdu translation of laws to be maintained (s.5) and gives the Laws of Pakistan Cell a role in "Translation of the laws of Pakistan" (s.17). I could not open the PDF, and the search summaries disagreed on the title of s.5. **Unverified; read the PDF directly.** Secondary coverage: https://dawn.com/news/1248791.
- **Supreme Court, 8 Sep 2015 (Kokab Iqbal)**: only secondary reports found (Dawn https://www.dawn.com/news/1205823, SCC Online blog https://www.scconline.com/blog/post/2015/09/11/directions-given-for-the-implementation-of-urdu-as-the-official-language-of-pakistan/); directed translation of federal and provincial laws into Urdu. I did not retrieve the judgment from supremecourt.gov.pk. **Primary text unverified.**
- **Which version is authoritative**: I found no statute or portal statement saying the Urdu text is, or is not, authoritative. The portal disclaimers I could read (Punjab, Sindh) do not address it. Not adjudicated here.

## 5. Observations relevant to ingestion (facts only)

- Published Urdu is sparse and uneven: Sindh about a fifth of the Acts on page 1; federal tens, not hundreds; Punjab hundreds; KP unknown; Balochistan unconfirmed.
- Punjab and KP Urdu items are not ID-linked to English; Sindh is linked by PubID suffix.
- Whether these Urdu PDFs are an official gazetted translation or a convenience rendering is not stated on any page read. The KP sample's wording suggests a plain-language translation but I am not interpreting that.
- Next checks that need a shell: `pdftotext` on one Urdu PDF per portal (Punjab sample 22 pp, Sindh 50 pp, KP 1860 Societies Act), saved locally by this session under `C:\Users\bilaa\.claude\projects\e--Nizam-e-Qanoon\466bb25c-46a8-4dfd-b31a-7bb8cec5cb06\tool-results\` as `webfetch-1794418926269-fsfy37.pdf` (Punjab), `webfetch-1794419026593-dh6j8d.pdf` (Sindh), `webfetch-1794419043559-jpdhae.pdf` (KP); and a TLS-tolerant fetch of pakistancode.gov.pk `/english/UHyrdu.php`.

## Sources (all accessed 2026-11-11)
- https://pid.gov.pk/site/press_detail/24543
- https://dawn.com/news/1812144/federal-laws-now-in-urdu-on-website-mobile-app
- https://radio.gov.pk/07-02-2024/law-ministry-launches-website-mobile-apps-for-federal-laws
- https://www.app.com.pk/?p=748610
- https://pakistancode.gov.pk/english/UHyrdu.php (search snippet only)
- https://github.com/LawCodex/pk (third party)
- https://molaw.gov.pk (menu), https://molaw.gov.pk/urdulaws.html (404)
- https://punjabcode.punjab.gov.pk/urdu/get_laws, /en/get_laws, /urdu/show_article/ATNRbws4BTc-, /urdu/page/disclaimer
- https://pitb.gov.pk/node/543, https://pitb.gov.pk/lpkb
- https://www.sindhlaws.gov.pk/Alpha.aspx?pg=ACT, /SindhIndex_Urdu.aspx, /setup/Publications_SindhCode/PUB-15-000519-U.pdf
- https://kpcode.kp.gov.pk/homepage/urdu, /homepage/list_all_law, /homepage/search_by_year_urdu/164, /homepage/lawDetails/463, /homepage/lawDetails/1052, /uploads/Societies_registration_Act_1860.pdf
- https://balochistancode.gob.pk, https://balochistancode.gob.pk/urdu, https://pabalochistan.gov.pk/
- https://www.app.com.pk/?p=597464, https://quettavoice.com/?p=22731
- https://pakistani.org/pakistan/constitution/part12.ch4.html (private mirror)
- https://www.scconline.com/blog/post/2015/09/11/directions-given-for-the-implementation-of-urdu-as-the-official-language-of-pakistan/
