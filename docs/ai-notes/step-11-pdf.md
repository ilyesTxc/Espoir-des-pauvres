# Step 11: PdfService (A4 PDF documents)

**Asked:** implement `PdfService` (no `NotImplementedError` left) with reportlab (added to `requirements.txt`),
A4, the association's name in the header; the offer sheet, the redistribution documents and what the design asks
for; an "Imprimer en PDF" button on the pages concerned; tests that the PDF is generated, not empty and starts
with `%PDF`. `docs/specifications.md` does not exist.

**What the design asks for:** activity 2 "Print the A4 item sheets"; activity 3 and sequence 3
`shuttle_sheet(redistribution)`; sequence 5 `statistics_report(year, sections)`; use cases "Print offer
documents", "Print stock documents", "Archive year + annual report". The method names come from the class
reference: `tracking_sheet`, `referencing_sheet`, `shuttle_sheet`, `item_sheet`, `stock_sheet`,
`statistics_report`, `annual_report`.

**Implemented** (`app/services/pdf_service.py`; each method returns the PDF as bytes)
- Every page: A4 (210 x 297 mm), the association's name (`ASSOCIATION_NAME` setting, default "L'espoir des
  Pauvres") and the document title in the header, the print date (Tunis time) and the page number in the footer;
  table headers repeated on each page.
- `tracking_sheet(offer)`: the offer sheet: status, dates, planned place, transport (date, carriers, vehicles),
  donor, offered lines with their properties, confirmations, items created at delivery.
- `referencing_sheet(offer)`: the references given to the items of the offer (or a note before delivery).
- `item_sheet(*items)`: the A4 item sheet (reference in large type, category, description, state, place, offer,
  properties, full history with who did it); one page per item, so all the items of an offer print together.
- `stock_sheet(places)`: the stock by place, as `StockService.stock_by_place()` gives it.
- `shuttle_sheet(redistribution)`: the item, its destination and receiving party (with the phone and address
  needed to hand it over), the state of the confirmations; the sale of a deposit.
- `statistics_report(year, sections)` and `annual_report(year, sections)`: `sections` is a list of (title,
  column names, rows). `StatisticsService` (a later step) will compute them; the PDF only lays them out.
- Typed text is escaped (`html.escape`): reportlab reads a little HTML, so a description like "lit <i>x</i> & y"
  is printed as typed and never taken for markup.

**Buttons** (`app/views/pdf.py`, GET, member only, `Content-Disposition: inline`, never cached because the
documents hold personal data): offer page "Imprimer en PDF" (offer sheet), plus "Fiche de référencement" and
"Fiches objets A4" once the items exist; item page; stock page; redistribution page "Imprimer la fiche navette".
After recording a redistribution the message asks to print the shuttle sheet (sequence 3). No button for the
statistics yet (the statistics page is still a placeholder).

**Other changes**
- `reportlab>=4.4` in `requirements.txt` (5.1.2 installed); CI installs it through `requirements-dev.txt`.
- The French labels moved to `app/labels.py`, shared by the template filter and the PDFs.
- `test_structure.py`: the PDF methods take arguments now; they are tested in `test_step11_pdf.py`.
- `RedistributionService.record`: the Step 8 TODO about the shuttle sheet is done.
- bandit flags `xml.sax.saxutils.escape` (B406, a false positive: nothing is parsed); `html.escape` does the
  same escaping without the warning, so no `# nosec` was needed.

**Tests:** `tests/test_step11_pdf.py` (45 tests). Every document is a PDF (starts with `%PDF`, ends with `%%EOF`,
more than 1 kB), A4 (`MediaBox`), with the association's name and its title; its content is checked by reading
the text drawn on the pages (`text_of` decodes the streams); one page per item sheet; a long stock on several
pages with the header on each; typed markup printed as text; the buttons, the PDF responses (type, file name,
no cache), login required, 404 for unknown documents.

**Open questions**
1. "Tracking sheet" and "referencing sheet": read as the offer sheet and the list of new references
   (`TODO(question)` in the code). Are they the paper sheets of the association? The paper sheets are still not
   in the repository (question 1 of Step 10).
2. Shuttle sheet: should it have signature boxes (association, receiving person)?
3. Annual report: what besides the statistics (activities, word of the president, accounts)?
4. Arabic names: the standard PDF fonts only cover Latin letters (accents and "—" are fine). Arabic text needs a
   TrueType font (e.g. Amiri or Noto Naskh Arabic) and right-to-left shaping. Needed?
5. Printing: open the PDF in the browser (current, `inline`) or download it?

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; `check --deploy --fail-level WARNING`
with production variables: no issues; 829 tests green + 2 skipped (the two concurrency tests, SQLite);
`pdf_service.py` 100 percent covered.
