## Round 35 — FIX delivery tracking mixed up after editing quote items (2026-06-XX)
- BUG: delivered state stored as item INDEXES; editing a quote (add/remove item) shifted indexes so the "delivered" flag pointed to the wrong product.
- FIX: each quote item now gets a stable `line_id` (uuid). Delivery tracking uses `delivered_line_ids` instead of indexes. quotes.py: _assign_line_ids on create/update; _ensure_line_ids_and_migrate on get_quote + delivery-note (backfills line_ids and migrates legacy index-based delivered_items → delivered_line_ids, one-time persist + unset old field). On item update, delivered_line_ids pruned to lines that still exist. QuoteItem model gained line_id (round-trips through QuoteForm via spread).
- Frontend QuoteView: deliveredSet from delivered_line_ids; all checks by it.line_id (dialog list, warning, status card, pre-create warning).
- Verified via curl: inserting a new item at the front keeps the flag on the originally-delivered product (no shift); legacy delivered_items=[1] migrates correctly to the right line on first GET.

## Round 34 — 'Teslim Edildi/Geliefert' quote status + vertical feature chips (2026-06-XX)
- New quote status 'teslim_edildi' (TR 'Teslim Edildi' / DE 'Geliefert', emerald badge). Added to: backend VALID_STATUSES (quotes.py), StatusBadge MAP, QuoteView STATUS_KEYS, i18n status blocks (both). Verified via curl (PUT status=teslim_edildi persists).
- QuoteForm item features chips now stack vertically (flex-col items-start) instead of wrapping side-by-side.

## Round 33 — İrsaliye: VN/HRB under logo + cleaner signature blocks (2026-06-XX)
- DeliveryNoteTemplate: added tax number (VN/St-Nr.) + HRB No line under the logo company-info block.
- Redesigned signature fields to classic "sign above the line" style (blank space → thin line → small label under it) for TESLİM EDEN (Ad Soyad, Yer/Tarih, İmza) and TESLİM ALAN ONAYI (Ad Soyad, Yer/Tarih, İmza+Kaşe). Replaces the sparse floating-label look. Style-only; compiles; still single page.

## Round 32 — İrsaliye refinements + customer Country + address in all forms (2026-06-XX)
- DeliveryNoteTemplate redesign: bigger logo (68px) + company info block under logo; order-data box without underlines and WITHOUT Sipariş No/Auftragsnr. row; items table with NO filler rows (only real items); single-page layout (removed minHeight 297mm + marginTop:auto that caused spill to page 2 — verified 242.7mm for 1 item); signature blocks without fill lines — ÜBERGABE/Teslim Eden gained a Name field, EMPFANGSBESTÄTIGUNG/Teslim Alan lost the '(Büyük Harf)' text.
- İrsaliye note: 'Not Ekle/Notiz hinzufügen' button (dn-add-note-btn) → textarea (dn-note-input) in the create dialog; note passed to template and rendered in Notlar/Hinweise area. Fully separate from quote notes.
- Customer Country: CustomerBase.country added; Customers form Ülke/Land field (customer-country); i18n customers.country. New helper lib/api.js fullAddress()=address+city+country; used in QuotePDFTemplate + DeliveryNoteTemplate customer address.
- Verified: frontend 100% (iteration_24, 8/8 incl. layout measurement via MutationObserver, note flow, country persistence, warning+bilingual regressions). Test data cleaned.

## Round 31 — Delivery Note (İrsaliye/Lieferschein) + HRB No (2026-06-XX)
- New feature: generate a delivery note from a quote. QuoteView toolbar 'İrsaliye/Lieferschein' button (delivery-note-btn) opens a dialog to pick WHICH quote items to ship (only that quote's items) + language (TR/DE). Generates a bilingual PDF (title İRSALİYE / LIEFERSCHEIN) with signature areas (modern design) via html2canvas and downloads it (Lieferschein-<no>.pdf / Irsaliye-<no>.pdf).
- Delivered items get a 'Gönderildi/Geliefert' badge; sidebar 'Sevkiyat Durumu/Lieferstatus' card shows shipped vs Offen/Bekliyor per item. Re-selecting an already-delivered item shows a warning + 'Devam Et/Fortfahren' button to proceed anyway.
- Backend: POST /api/quotes/{id}/delivery-note {indexes} → delivery_no = quote_no+'-L'+seq (auto-increment), stores delivered_items (union) + delivery_note_seq; empty→400.
- HRB No: CompanySettings.hrb_number added; Settings company tab field (settings-hrb-number); shown in quote PDF + priceless PDF (pdf.hrbNoShort) and delivery-note PDF footer.
- New files: components/DeliveryNoteTemplate.jsx. Verified: backend curl (seq L1/L2, union, 400) + frontend 100% (iteration_23, 7/7 incl. warning flow, bilingual, HRB in PDF). Test quotes' delivered state reset after testing.

## Round 30 — FIX quote PDF: bank footer clipped + green social strip overflow (2026-06-XX)
- BUG: in normal & priceless quote PDFs the bank-info footer was clipped and the green social strip spilled to page 2 despite room. Cause: QuoteView.generatePdf page-slicer uses safe break points from 'tbody tr, .pdf-section, .pdf-row'; the footer (bank) block and SocialStrip had no such class, so a page cut sliced through them; plus large vertical margins pushed content past one A4 page.
- FIX (QuotePDFTemplate.jsx): added className='pdf-section' to the footer (bank) block AND the SocialStrip (atomic → never split). Reduced margins: parties 16→12, items table 20→14, notes 24→16, footer 28→18, social 18→12.
- Verified (iteration_22): #quote-pdf-root = exactly 297.00mm (single A4), social strip at 164–173mm (well within page 1), both PDF downloads OK, 2 pdf-sections present in normal & priceless. NOTE: preview company has NO bank configured so the bank block itself couldn't be visually reproduced; production has banks (DenizBank AG EUR) and the same .pdf-section footer guarantees it won't be clipped.

## Round 29 — Inventory: EUR default, brand field+filter, empty-stock filter (2026-06-XX)
- New product default currency now EUR (emptyProduct.currency='EUR'; backend create default 'EUR').
- Added BRAND to inventory: from-catalog copies catalog brand; Add/Edit dialog brand input (inventory-brand); brand shown under name in table.
- Brand filter (inventory-brand-filter) populated from GET /api/inventory/facets — only brands actually present in inventory appear. Facets refresh after save/delete.
- Stock filter added 'Girilmemiş/Nicht erfasst' (empty) option → stock_status=empty matches null stock.
- Verified via curl: brand carried (facets shows Kumtel), default EUR, empty filter, brand filter, cleanup. Frontend compiles.

## Round 28 — Inventory enhancements: code, stock warnings, sort, filters + catalog Lager badge (2026-06-XX)
- Catalog: products already moved to inventory show a blue 'Depo/Lager' warehouse badge (catalog list annotates in_inventory via inventory_products.catalog_source_id). moveToInventory reloads list.
- Inventory: added product CODE (Ürün Kodu/Artikelnr.) — stored, shown under name (monospace), input in Add/Edit dialog; from-catalog now copies catalog code.
- Stock warnings: amber pill for low stock (<= LOW_STOCK=5), red + AlertTriangle for out-of-stock (<=0). Low-stock-first sort (aggregation $ifNull pushes empty-stock rows to bottom).
- Search now matches name OR code; new stock-status filter (all/in/low/out) via GET /api/inventory?stock_status=.
- Verified: backend curl (code carried, in_inventory flag, sort 0→3→100→null, filters, code search) + frontend 100% (iteration_21, 9/9 scenarios). No bugs.

## Round 27 — Inventory (Envanter/Bestand) module — independent warehouse stock (2026-06-XX)
- New admin-only "Envanter" page (/envanter) + separate `inventory_products` collection, fully ISOLATED (not synced from feed, not linked to catalog_products/products/quotes — edits/deletes never affect other modules).
- Fields: image, name, purchase_price (Alış), sale_price (Satış), stock, currency (TRY/EUR).
- Backend routes/inventory.py: GET /inventory (search+pagination), POST (manual create), PUT/{id}, DELETE/{id}, POST /bulk-delete, POST /from-catalog {ids} (copies name=title_de||title + image + sale_price=catalog price; purchase_price & stock left null; currency carried; dedupes by catalog_source_id). Admin-only.
- Frontend Envanter.jsx: table (checkbox/image/name/buy/sell/stock/actions), add+edit dialog (with image upload from computer), single+bulk delete, low/zero-stock warning. Katalog.jsx: 'Envantere Taşı / In Bestand' button (catalog-to-inventory-btn) in bulk bar → moves selected. Nav link nav-inventory (DE 'Bestand' / TR 'Envanter'), route adminOnly.
- Verified: backend via curl (create/edit/delete/bulk/from-catalog dedupe + ISOLATION: editing inventory copy did NOT change catalog title). Frontend 100% (iteration_20, 11/11 flows incl. catalog→inventory transfer + isolation regression). Fixed subtitle i18n + dialog a11y.

## Round 26 — Quote custom item: image upload from computer (2026-06-XX)
- Enhancement: in the Quote form custom line item, product image can now be added BOTH via URL and by uploading a file from computer. ItemRow (QuoteForm.jsx) image edit mode now shows: item-image-url-input, item-image-upload-btn (triggers hidden item-image-file-input), uploads via POST /api/uploads (multipart), stores returned URL (prefixes REACT_APP_BACKEND_URL if relative). i18n keys uploadFromComputer/uploading/imageUploaded/done (DE+TR).
- Verified 100% (iteration_19, frontend): url-input + upload-btn + file-input all present; file upload → 200 + toast + thumbnail; URL method works; catalog picker regression OK. No issues.

## Round 25 — FIX catalog title not translated (2026-06-XX)
- BUG: on translate, description+category → German but TITLE stayed Turkish (e.g. "Arıgastro Kahve Posa Çekmecesi Siyah" unchanged). Cause: system prompt said "keep brand and model names UNCHANGED" → gpt-4o-mini treated the whole product name as a brand name.
- FIX (routes/catalog.py translate system prompt): explicit rule — the TITLE is a product name, MUST translate descriptive/common words, keep ONLY the brand name + alphanumeric codes; added a worked example. Verified via curl: DE title now "Arıgastro Kaffeesatzschublade Schwarz".
- NOTE: already-translated products must be re-translated to pick up the new title.

## Round 24 — Catalog currency change (single + bulk) TRY/EUR (2026-06-XX)
- User: change catalog product currency individually and in bulk; reflect in XML & CSV. Choice: only currency LABEL changes (price number stays same); options TRY + EUR.
- Backend (routes/catalog.py): new POST /catalog/bulk-currency {ids, currency} → validates TRY/EUR (400 else), update_many sets currency + edited=True. Individual PUT already accepts currency. Verified via curl (EUR set, invalid→400, revert TRY).
- Frontend (Katalog.jsx): bulk bar currency Select (data-testid=catalog-bulk-currency), edit dialog currency Select (data-testid=edit-currency), saveEdit sends currency. i18n DE/TR.
- XML feed <g:price> already outputs {price}{currency} → reflects change automatically.
- NOTE: ikas CSV (36-col) has NO per-product currency column (store-level currency); CSV price stays numeric. Currency is carried by the XML feed.

## Round 23 — FIX ikas CSV import errors (Satış Kanalı + Açıklama HTML) (2026-06-XX)
- BUG1: ikas rejected rows with "Satış Kanalı: geçerli değerler VISIBLE,HIDDEN,PASSIVE". FIX: export_csv row[32]="VISIBLE", row[35]="true".
- BUG2: product descriptions collapsed into one block in ikas (HTML field ignored \n). FIX: _desc_html() wraps each line in <p>...</p> (html-escaped). Verified via curl.


## Round 22 — FIX catalog count (stale products) + answers (2026-07-14)
- BUG: catalog showed 4193 but live feed has 2860. Cause: import copied from stale `products` collection (daily sync never deletes items removed from feed → 1333 stale accumulated).
- FIX: /api/catalog/import now fetches the LIVE feed (fetch_feed+parse_feed_xml), upserts current items, and delete_many stale products that are no longer in feed AND edited!=True. Edited/translated products preserved across re-import.
- Reset all test translations → clean slate: catalog=2860, translated=0, edited=0, in_export=0.
- Verified 100% (iteration_17): count=2860 matches feed, import idempotent, edit-preservation works, /api/products (quote picker) is a separate dataset unaffected.
- Answered user: (2) the 4 test translations were done during testing and are now cleared; (3) quote-form 'Ürün Ekle' uses `products` collection — German catalog products never appear there.


## Round 21 — German Catalog module (separate, non-synced) (2026-07-14)
- New admin-only "Katalog" page (/katalog) + separate `catalog_products` collection (does NOT touch quote-form feed products in `products`; not auto-synced, so edits/translations persist).
- Backend routes/catalog.py: GET /products (pagination + search/brand/category filters), /facets, /count, POST /import (copy from feed: new inserted, non-edited refreshed, edited preserved), PUT+DELETE+bulk-delete, POST /translate (openai gpt-4o-mini, max 20, title/description/category→DE, sets edited/translated=locked), export add/remove flags, GET /export/info, PUBLIC GET /feed/{token}.xml (Google Shopping structure, German fields, only in_export products — appendable via same link), POST /export-csv (ikas 36-col format, UTF-8 BOM).
- feed_sync.py: additively captures mpn/condition/availability.
- Frontend Katalog.jsx: e-commerce table, bulk bar (translate/add-remove XML/CSV/delete), edit dialog (TR+DE), XML feed link with copy. Nav 'catalog' admin link + i18n (DE/TR).
- Verified 100% (iteration_16). DEPLOY NOTE: on prod open Katalog → "Feed'den İçe Aktar" once to populate catalog_products.


## Earlier rounds (1-20): see git history / prior PRD entries
- Round 20: FIX prod 502 by moving translate.py from emergentintegrations to official openai SDK (openai>=1.40.0 in requirements).
- Rounds 9-19: Projects module, Accounting module, Quote PDF translation (TR/DE), priceless PDF, receipt PDF upload, OpenAI key in Settings, editable expense debt.
- Rounds 5-8: Blueprint redesign, VAT/KDV, Gastromek rebrand (#70c800), i18n (DE default + TR).

## Original Problem Statement
Turkish/German B2B CRM for Gastromek (endüstriyel mutfak ekipmanları): customer management + professional price quotation workflow, XML product sync (Myikas Google Shopping feed), quote PDF gen + email, Admin/Sales roles, i18n (DE default/TR), Accounting & Projects modules, Catalog module (AI translate + XML/CSV export).

## Architecture
- Backend: FastAPI + MongoDB (motor). Routes: auth, users, customers, products, quotes, settings, accounting, projects, catalog, translate, uploads. JWT cookie auth. APScheduler daily feed sync.
- Frontend: React 19 + Router + Tailwind + shadcn/ui + lucide-react. i18n DE/TR.
- Integrations: OpenAI SDK (user key in Settings DB), Myikas XML feed, Resend email.
- DB collections: customers, products, quotes, settings, transactions (accounting), projects/project_incomes/project_expenses, catalog_products (isolated), catalog_meta.

## Prioritized Backlog
- P2: Off-site automated backups (Hetzner Storage Box or S3).
- P1: shadcn Calendar date pickers, quote duplication, bulk email campaigns.

## Test Credentials
See /app/memory/test_credentials.md (preview: admin@arigastro.com / admin123).

## 2026-11-27 — Gönderim tarihleri
- Her irsaliye oluşturulduğunda `quotes.delivery_log` içine {line_id, delivery_no, at} kaydı eklenir.
- Teklif detayında "Teslimat durumu" kartında ve irsaliye penceresinde gönderilen ürünlerin yanında tarih + irsaliye no (örn. 27.11.2026 (L1)) gösterilir; tekrar gönderim uyarısında da tarih yazar.
- Ürün silinince o ürünün log kayıtları da silinir. PUT öncesi eski kayıt migrasyonu çalışır; tekrarlanan line_id'ler yeniden üretilir.
- Test: iteration_25 (backend 7/7, frontend akışı geçti).
- 2026-11-27: İrsaliye penceresinde gönderim tarihi seçimi (varsayılan bugün); seçilen tarih log'a ve irsaliye PDF'ine yazılır. Eski teslimatlar tarihsiz kalır, düzenleme güvenli (iteration_26: 12/12 backend, UI geçti).
- 2026-11-27: Gönderim Geçmişi kartı (DeliveryHistory.jsx): her irsaliyenin (L1, L2..) tarihini düzeltme ve gönderimi silme. Endpoints PUT/DELETE /api/quotes/{id}/deliveries/{delivery_no}. Silmede eski (tarihsiz) teslimatlar korunur (legacy_delivered_line_ids). iteration_27 + pytest 18/18.
