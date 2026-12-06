# SwollenHippo Industries CRM — Prompt and Interaction Log

**Developer:** Lauren Agee  
**Course / Project:** Agentic AI-Assisted Application Development (Final Project)  
**Client:** SwollenHippo Industries (Cookeville, Tennessee)  
**AI Development Harness:** Claude Code (guided by `AGENTS.md`, plus `CLAUDE.md` added in Phase 11)  

---

## 1. Development & Testing Interaction Log

### Interaction #1 | 30-November 2026
**Development Phase:** Phase 1 & Phase 2 – Requirements & AI Configuration (`AGENTS.md`)  
**Prompt (RTCFC Summary):**  
> **Role:** Senior Python desktop developer building a CRM for SwollenHippo Industries.  
> **Task:** Configure `AGENTS.md` with project standards and complete Phase 1 requirements review.  
> **Context:** Python 3, `customtkinter`, `sqlite3`, `Pillow`; Hungarian notation + `camelCase`; darker blue theme; linked UUID + readable IDs (`Q-2026-0001` / `O-2026-0001`).  
> **Format:** Confirmed functional scope summary + clarifying questions for approval.  
> **Constraints:** Do not write code yet; pause after each phase for human approval.

**Human Evaluation:**  
Establishing `AGENTS.md` up front locked in coding conventions, soft-delete rules, and stop-and-check checkpoints before generating any project files.

**Decision and Follow-Up:**  
Accepted. Saved `AGENTS.md` as the master project standards file and initiated Phase 1 requirements review.

---

### Interaction #2 | 01-December 2026
**Development Phase:** Phase 1 & Phase 3 – Requirements Approval & Architecture Planning  
**Prompt (RTCFC Summary):**  
> Approved Phase 1 defaults with three modifications: (1) enforce `AGENTS.md` Hungarian prefixes (`flt`, `cmb`) while storing currency as integer cents in SQLite, (2) keep Tracking Number required for all carriers including "Other," and (3) generate a dark-blue geometric SwollenHippo logo PNG with `Pillow`.  
> **Role:** Senior Python desktop application architect.  
> **Task:** Complete Phase 3 by proposing the folder/file structure, relational SQLite schema, and quote/order lifecycle state machine.  
> **Context:** Approved Phase 1 rules + `AGENTS.md` standards (single-window 1366×768 UI, parameterized SQL, soft-delete only).  
> **Format:** 4-part architectural plan (File Structure, SQLite Schema, State Machine, UI/Module Architecture).  
> **Constraints:** Do not create code or database files yet; wait for human approval.

**Human Evaluation:**  
Claude Code raised 31 edge-case questions in Phase 1. Most defaults (integer cents for currency, mandatory cancellation reasons) were solid, but I overrode the optional tracking number rule for `"Other"` carriers and had `Pillow` generate a custom logo so every approved library had a clear purpose.

**Decision and Follow-Up:**  
Modified those two items, accepted the remaining defaults, and instructed Claude Code to present the Phase 3 architectural plan.

---

### Interaction #3 | 01-December 2026
**Development Phase:** Phase 3 & Phase 4 – Architecture Approval & Database Design  
**Prompt (RTCFC Summary):**  
> Approved all 9 Phase 3 architectural decisions (`docs/PLAN.md` + adding `tbl`, `swt`, `tab`, `img` prefixes to `AGENTS.md`).  
> **Role:** Senior Python and SQLite database engineer.  
> **Task:** Complete Phase 4 by creating the SQLite initialization/connection module and verifying all tables, keys, constraints, and delete-blocking triggers.  
> **Context:** `sqlite3` with `PRAGMA foreign_keys = ON;`, parameterized `?` queries, integer cents, ISO dates, and `BEFORE DELETE` triggers on historical tables.  
> **Format:** Created files, schema/trigger summary, and verification test output.  
> **Constraints:** Do not implement GUI screens or seed sample data yet; pause for approval.

**Human Evaluation:**  
Claude Code proposed a clean four-layer architecture (`gui/`, `logic/`, `validation/`, `database/`) using standard-library `ttk.Treeview` (avoiding unapproved dependencies) and built the database schema, but noted that `shipments` did not yet have a `BEFORE DELETE` trigger.

**Decision and Follow-Up:**  
Approved the architecture and schema with one addition: instructed Claude Code to add a `BEFORE DELETE` trigger to `shipments` so every historical table is protected at the database level.

---

### Interaction #4 | 01-December 2026
**Development Phase:** Phase 4 & Phase 5 – Trigger Addition & Customer Management / Notes  
**Prompt (RTCFC Summary):**  
> Confirmed adding the `shipments` delete-blocking trigger and updating `docs/PLAN.md`.  
> **Role:** Senior Python desktop application developer.  
> **Task:** Complete Phase 5 by implementing the single-window navigation shell, dark-blue theme, `Pillow` logo generator, validators, and Customer Management + Customer Notes modules.  
> **Context:** `docs/PLAN.md` and `AGENTS.md` standards (UUIDs, unique email check, formatted phone/ZIP, Active/Inactive soft-delete, reverse-chronological notes).  
> **Format:** Files created/modified, logic summary, and manual launch instructions.  
> **Constraints:** Do not implement Quotes, Orders, Shipping, or permanent sample data seeding yet; wait for manual testing feedback.

**Human Evaluation:**  
Claude Code built the application shell, theme, validators, and Customer/Notes views. Manual testing confirmed customer creation, red field error highlighting, duplicate email blocking, soft-deactivation, and reverse-chronological notes worked as specified.

**Decision and Follow-Up:**  
Accepted Phase 5 implementation and requested an automated UI test run to verify layout behavior and edge cases.

---

### Interaction #5 | 02-December 2026
**Development Phase:** Phase 5 – Automated UI Inspection & Layout Bug Fix  
**Prompt:**  
> "It all works on my end. Double check with agentic testing interactions."

**Human Evaluation:**  
Claude Code ran a 70-check automated UI test simulating real clicks and typing. While 82 unit tests passed, the UI test caught a layout clipping bug: at 1366×768 resolution, the green `"Customer added."` banner pushed the Customer Detail screen down and clipped the `"Add Note"` button off the bottom of the window. Claude fixed this by placing Employee Name and Category side by side and making the note box resize dynamically (`gui/widgets.py` and `gui/views/customer_detail_view.py`), and noted that rapid double-clicking on `"Add Note"` triggered a harmless `"Note is required"` warning on the second click.

**Decision and Follow-Up:**  
Accepted the 1366×768 layout fix, requested a brief button debounce on `"Add Note"` to prevent double-click warnings, and authorized Phase 6.

---

### Interaction #6 | 04-December 2026
**Development Phase:** Phase 6 – Quote Management  
**Prompt (RTCFC Summary):**  
> Approved the `"Add Note"` button debounce.  
> **Role:** Senior Python desktop application developer.  
> **Task:** Complete Phase 6 by implementing Quote data access, validation rules, and the Quote Management UI (plus linked quotes on Customer Detail).  
> **Context:** Auto-generated UUID + `Q-2026-XXXX` IDs, fixed 6 SwollenHippo service types, `> $0.00` quote amounts, date validation, blocking quotes for Inactive customers, and converting `Accepted` quotes into linked `Accepted` orders without re-entering data.  
> **Format:** Files created/modified, Quote-to-Order workflow summary, and manual test steps.  
> **Constraints:** Do not implement Order progression, Shipping screens, or permanent database seeding yet; pause for approval.

**Human Evaluation:**  
Claude Code implemented `quote_repository.py`, `quote_service.py`, and the Quote screens. Accepting a `Pending` quote verified the customer was `Active`, locked the quote, created a linked Order (`O-2026-XXXX`) with copied project fields, and wrote the initial status history entry in one transaction.

**Decision and Follow-Up:**  
Accepted Phase 6 implementation and proceeded to Phase 7.

---

### Interaction #7 | 04-December 2026
**Development Phase:** Phase 7 – Order Management & Shipping Management  
**Prompt (RTCFC Summary):**  
> **Role:** Senior Python desktop application developer.  
> **Task:** Complete Phase 7 by implementing the Order lifecycle state machine, Shipping validation/entry, and Order/Shipping GUI screens.  
> **Context:** Strict forward transitions (`Accepted` → `Scheduled` → `In-Progress` → `Ready To Ship` → `Shipped` → `Delivered`), cancellation with mandatory reason/employee name, full status audit trail, and blocking `Shipped` until required shipping details (including Tracking Number for all carriers) are saved.  
> **Format:** Files created/modified, state machine/shipping guard summary, and manual test steps.  
> **Constraints:** Do not implement live Dashboard metrics or database seeding yet; pause for manual testing.

**Human Evaluation:**  
Claude Code implemented Order and Shipping management cleanly. Because the database was still empty prior to Phase 8 seeding, Claude offered manual test data creation (Option 1) or an early seed script (Option 2).

**Decision and Follow-Up:**  
Chose Option 1 and manually created a test customer, quotes, and orders in the GUI to verify quote acceptance, order status progression, cancellation, and shipping guards end-to-end. Confirmed everything worked and approved Phase 8.

---

### Interaction #8 | 04-December 2026
**Development Phase:** Phase 8 – GUI Refinement, Live Dashboard & Sample Data Seeding  
**Prompt (RTCFC Summary):**  
> **Role:** Senior Python desktop application developer.  
> **Task:** Complete Phase 8 by wiring up the live Operational Dashboard, refining table sizing and UI layout, and creating `scripts/seed_data.py` with strictly fictional sample data.  
> **Context:** Live SQLite counts across 6 dashboard cards, clickable metric shortcuts, 30-second auto-refresh, responsive column widths, and at least 5 fictional customers, 10 notes, and 8 quotes/orders across all lifecycle statuses (`@example.com` / `555` numbers only).  
> **Format:** Files created/modified, commands to run `seed_data.py` and verify data, and UI refinement summary.  
> **Constraints:** Zero real PII; no unapproved libraries; pause for manual verification.

**Human Evaluation:**  
Claude Code built `dashboard_view.py` and `dashboard_repository.py`, fixed wide-table column clipping across all views, and created `scripts/seed_data.py`. Running `seed_data.py --reset` populated 6 fictional customers, 12 notes, 12 quotes, and 9 orders across all statuses.

**Decision and Follow-Up:**  
Verified the seeded dataset and dashboard counts in the live GUI, approved Phase 8, and moved to Phase 9.

---

### Interaction #9 | 05-December 2026
**Development Phase:** Phase 9 – Agentic Testing & Defect Resolution (Part 1)  
**Prompt:**  
> "Standards: Hungarian camelCase naming everywhere — can you ensure this will be fixed?"

**Human Evaluation:**  
Phase 9 agentic testing and standards auditing identified four defects: `DEFECT-01` (full-width Unicode digits like `３８５０１` in a ZIP code triggered a misleading duplicate-email error), `DEFECT-02` (no upper bound on currency amounts), `DEFECT-03` (unrealistic date year ranges), and `DEFECT-04` (37 identifiers across app and older test files not strictly following Hungarian `camelCase` prefixes).

**Decision and Follow-Up:**  
Directed Claude Code to fix `DEFECT-04` using the approved `obj` prefix for callback parameters so `AGENTS.md` required no new prefix, and reviewed bounds for `DEFECT-02` and `DEFECT-03`.

---

### Interaction #10 | 05-December 2026
**Development Phase:** Phase 9 – Defect Resolution & Input Normalization (Part 2)  
**Prompt:**  
> "I think those are both realistic limits, maybe 2026–2099, since you can't go back in time."  
> *(Follow-up after Claude noted 2026 would block 2025 historical dates next year)*:  
> "Then let's do 2000–2099 then. Can you use something like `strip()` to fix the ZIP?"

**Human Evaluation:**  
Claude Code explained why `strip()` only removes whitespace rather than full-width Unicode digits (`３８５０１`), and proposed `unicodedata.normalize("NFKC", ...)` for numeric fields (ZIP, phone, money, dates) alongside fixing `customer_service.py` so duplicate-email messages only trigger on actual email uniqueness violations. After applying these fixes, all 177 automated unit tests passed (including automated scenario tests covering `MT01`–`MT20`), and I verified key workflows directly in the GUI.

**Decision and Follow-Up:**  
Approved the `2000–2099` year range, `$9,999,999.99` currency cap, and `unicodedata.normalize("NFKC", ...)` fix, then proceeded to Phase 10.

---

### Interaction #11 | 05-December 2026
**Development Phase:** Phase 10 – AI-Assisted Code Walkthrough  
**Prompt (RTCFC Summary):**  
> **Role:** Senior Python software engineer and technical mentor.  
> **Task:** Walk me step-by-step through the completed codebase across all 12 required areas in Section 10 (startup initialization, folder layering, CustomTkinter GUI, callbacks, SQLite connections, parameterized SQL, customer notes ordering, quote-to-order conversion, status state machine, input validation, error handling, and session persistence).  
> **Context:** Completed Phase 9 testing; walkthrough must reference exact file names, Hungarian `camelCase` identifiers, and SQL queries in plain language.  
> **Format:** 12 numbered sections matching the required topics.  
> **Constraints:** Do not modify any code or database files; pause for follow-up questions.

**Human Evaluation:**  
Claude Code delivered a clear 12-section walkthrough showing how user actions flow through `gui/` → `logic/` → `validation/` → `database/`.

**Decision and Follow-Up:**  
Reviewed all 12 sections, proposed targeted UI visual improvements, and asked follow-up technical questions.

---

### Interaction #12 | 05-December 2026
**Development Phase:** Phase 10 – UI Differentiation & Table Readability Refinement  
**Prompt:**  
> "After looking at other people's programs, they all kinda look the same. I know since we're all using AI it will be similar, but how can we make it different?"  
> *(Follow-up)*: "Can you give a sample image of what the amber would look like? Also, one main concern I have is when looking at the columns of data, it's hard to tell when one part is ending and the line next to it starts."  
> *(Follow-up)*: "I like both! How much will we have to redo? Yes."

**Human Evaluation:**  
Claude Code generated preview screenshots showing two targeted visual updates: adding an amber highlight color (`#F59E0B`) for table headings, dashboard card numbers, and the sidebar subtitle, plus adding 1-pixel vertical column divider lines and font-measured `"…"` text truncation in `DataTable` (`gui/widgets.py`) so adjacent columns never bleed together. All 177 tests passed with zero changes to the database or business logic.

**Decision and Follow-Up:**  
Approved both UI updates and logged the design decision in `docs/PLAN.md`.

---

### Interaction #13 | 05-December 2026
**Development Phase:** Phase 10 – Code Walkthrough Follow-Up Questions  
**Prompt:**  
> 1. "Can you explain how `runTransaction()` works in simple terms? Specifically, what does `yield` actually do there, and how does it undo the first database change if the second one fails?"  
> 2. "Why do we have to run `PRAGMA foreign_keys = ON` every single time we connect to SQLite instead of just once when the database is created? Also, if we already have `ON DELETE RESTRICT` on the foreign keys, why do we still need the `BEFORE DELETE` triggers?"  
> 3. "In Section 4, you mentioned that `destroy()` cancels pending `after()` timers when switching screens. What would happen if we didn't cancel that search timer when the user clicks to another screen?"

**Human Evaluation:**  
Claude Code clearly explained how `@contextmanager` and `yield` wrap multi-table writes between `BEGIN;` and `COMMIT;` (rolling back via SQLite's journal on error), why `PRAGMA foreign_keys = ON` is per-connection while triggers protect data regardless of how the database file is opened, and how cancelling `after()` timers prevents stale callbacks on destroyed widgets.

**Decision and Follow-Up:**  
Added the three Q&A answers to the walkthrough documentation and initiated Phase 11 final delivery packaging.

---

### Interaction #14 | 05-December 2026
**Development Phase:** Phase 11 – Final Delivery & Packaging Check  
**Prompt (RTCFC Summary):**  
> **Role:** Senior Python software engineer preparing final project delivery.  
> **Task:** Create `README.md`, verify `AGENTS.md` and `CLAUDE.md` against the final codebase, and audit all required deliverables for packaging.  
> **Context:** All phases (1–10) and testing complete; ZIP submission must include source code, seeded SQLite database (`data/swollenhippo_crm.db`), assets, `README.md`, and final `AGENTS.md`.  
> **Format:** Confirmation of documentation updates + pre-submission file and database checklist.  
> **Constraints:** Do not overwrite or wipe the seeded sample database; stop after presenting the checklist.

**Human Evaluation:**  
Claude Code created `README.md` (covering installation on Linux Mint/Windows/macOS, launch instructions, database initialization/reset/verification, tests, and troubleshooting), updated `AGENTS.md` to match the final codebase (folder layout, complete prefix list, integer-cent/ISO storage, approved bounds, and delete triggers), and added `CLAUDE.md` as a concise reference pointing to `AGENTS.md`. The audit confirmed 177/177 tests passing, `verify_database.py` passing, and fictional-only sample data intact (6 customers, 12 notes, 12 quotes, 9 orders).

**Decision and Follow-Up:**  
Accepted. Excluded `.venv/`, `__pycache__/`, and `data/*.backup-*.db` backup files when creating the final submission ZIP archive.

---

## 2. Testing Checklist (Section 9.2 Scenarios `MT01`–`MT20`)

**Test Date:** 05-December 2026  
**Tester:** Lauren Agee  
**Environment:** Python 3.12.3, CustomTkinter [X.X.X], Pillow [XX.X.X], SQLite3 *(replace bracketed versions with output from `pip show customtkinter Pillow`)*  

> **Testing Note:** All 20 required scenarios (`MT01`–`MT20`) were verified via repeatable automated scenario tests (`tests/test_manual_scenarios.py`, part of the 177-test suite) alongside hands-on GUI spot-checking across customer, note, quote, order, shipping, dashboard, and persistence workflows. *(If you also run any remaining cases directly in the GUI before submitting, update the "Verification Method" column to `Manual GUI`.)*

| Test ID | Test Case Description | Expected Result | Verification Method | Outcome | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **MT01** | Create a customer with valid information | Customer saved with auto-generated UUID and timestamp | Manual GUI + Automated | Accept | Saved cleanly and appeared in customer table |
| **MT02** | Attempt to create a customer with missing required information | Validation error displayed; record not saved; app stays open | Manual GUI + Automated | Accept | Missing fields highlighted in red; dialog listed errors |
| **MT03** | Attempt to enter an invalid email address | Clear email format error message displayed | Manual GUI + Automated | Accept | Rejected invalid format with clear guidance |
| **MT04** | Search for an existing customer | Matching customer(s) returned by name, company, or email | Manual GUI + Automated | Accept | Case-insensitive partial search and special characters (`O'Brien`, `%`) handled safely |
| **MT05** | Edit an existing customer record | Updated fields saved and reflected in GUI and SQLite | Manual GUI + Automated | Accept | Confirmation prompt shown; changes persisted |
| **MT06** | Mark a customer as inactive | Customer status set to Inactive without permanent deletion | Manual GUI + Automated | Accept | Hidden by default; visible and faded when "Show inactive" is toggled |
| **MT07** | Add multiple notes to a customer | All notes saved without overwriting previous notes | Manual GUI + Automated | Accept | Appended new notes while retaining all prior notes |
| **MT08** | Verify that notes are displayed chronologically, newest first | Notes appear in reverse chronological order | Manual GUI + Automated | Accept | Ordered by `note_timestamp DESC, rowid DESC` |
| **MT09** | Create a quote for an existing customer | Quote saved with auto-generated ID (`Q-2026-XXXX`) and `Pending` status | Manual GUI + Automated | Accept | Blocked for Inactive customers; saved cleanly for Active customers |
| **MT10** | Modify an outstanding quote | Changes saved while quote remains `Pending` | Automated (`test_manual_scenarios.py`) | Accept | Edits persisted; Accepted/Declined quotes locked |
| **MT11** | Accept a quote | Quote marked `Accepted`; linked Order (`O-2026-XXXX`) created without re-entering data | Manual GUI + Automated | Accept | Project name, description, service, amount, and dates copied automatically |
| **MT12** | Decline a quote | Quote marked `Declined`; no order generated | Automated (`test_manual_scenarios.py`) | Accept | Quote locked as Declined; no order created |
| **MT13** | Move an order into processing | Status transitions cleanly (`Accepted` → `Scheduled` → `In-Progress`) | Manual GUI + Automated | Accept | Forward transitions worked and logged employee name |
| **MT14** | Mark an order as completed | Status transitions to `Ready To Ship` | Manual GUI + Automated | Accept | Transitioned cleanly and enabled shipping form |
| **MT15** | Record shipping information and ship an order | Shipping details saved; order transitions to `Shipped` | Manual GUI + Automated | Accept | Carrier, tracking number, cost, date, and address saved and locked once shipped |
| **MT16** | Attempt an invalid order status transition | Blocked with informative error message (e.g., shipping before `Ready To Ship` or missing shipping info) | Manual GUI + Automated | Accept | Blocked by state machine and shipping guard with clear message |
| **MT17** | Attempt to enter a negative quote amount | Validation error displayed; quote rejected | Automated (`test_manual_scenarios.py`) | Accept | Negative and `$0.00` quote amounts rejected |
| **MT18** | Verify that order status history is retained | Audit log shows previous status, new status, employee, and timestamp | Manual GUI + Automated | Accept | Full chronological audit trail displayed on Order Detail screen |
| **MT19** | Verify that dashboard values update correctly | Counts match live SQLite records for customers, quotes, and orders | Manual GUI + Automated | Accept | All 6 dashboard cards updated immediately on refresh/navigation |
| **MT20** | Close and reopen the application and verify data persistence | All customers, notes, quotes, orders, and shipments persist | Manual GUI + Automated | Accept | Closed and relaunched app; all records remained intact |

---

## 3. Final Project Reflection

**Where was artificial intelligence most effective during development?**  
Artificial intelligence was most effective at translating our approved architectural plan into clean, layered modules and writing comprehensive automated tests. Once the four-layer structure (`gui/`, `logic/`, `validation/`, `database/`) and `AGENTS.md` standards were established, Claude Code consistently generated parameterized SQL queries, CustomTkinter views, and 177 repeatable unit tests that validated edge cases far faster than manual testing alone could have.

**Where did artificial intelligence require human intervention?**  
Human intervention was essential for resolving business-rule ambiguities, preventing scope creep, and catching subtle usability issues. At the start of the project, Claude Code generated 31 edge-case questions that required clear decisions—such as keeping tracking numbers required for all shipping carriers and using `Pillow` to generate a custom logo. Later, human review was needed to define realistic upper bounds for currency and dates, evaluate normalization options (`NFKC`) for full-width digits, and refine table column dividers and amber accent colors so records were easier to distinguish visually.

**What was an example of an incorrect or inappropriate AI recommendation?**  
During Phase 1, Claude Code recommended making the tracking number optional when the shipping carrier was set to `"Other"`, which conflicted with the requirement that an order cannot be marked `Shipped` until all required shipping information is recorded. Additionally, during Phase 9, agentic testing uncovered `DEFECT-01` in `customer_service.py`, where non-email errors (such as full-width Unicode digits in a ZIP code) triggered a misleading duplicate-email error message; after discussing options such as `strip()` versus `unicodedata.normalize("NFKC", ...)`, I approved normalizing numeric inputs and restricting duplicate-email messages strictly to email uniqueness errors.

**How did your approach to prompting change throughout the project?**  
Early on, I relied on broad planning prompts, which caused Claude Code to ask dozens of questions at once. As the project progressed, my prompts became much more structured using the RTCFC framework defining exact tasks, referencing `docs/PLAN.md` and `AGENTS.md`, specifying output formats, and setting strict constraints so Claude stopped after each phase for my review.

**How confident are you in your ability to explain and maintain the resulting application?**  
I feel confident explaining and maintaining the application because we built it incrementally across 11 phases rather than generating everything in one shot, and the Phase 10 code walkthrough broke down how data flows from CustomTkinter callbacks through the service and validation layers into SQLite transactions. Having 'beginner friendly' inline comments and consistent Hungarian naming across every file also makes the codebase straightforward to read and update.

**What would you do differently on a future AI-assisted development project?**  
In a future project, I would define numeric bounds (such as maximum dollar amounts and valid year ranges) and exact UI table formatting requirements (such as column dividers and text truncation) directly inside `AGENTS.md` before coding begins, rather than discovering them during late-stage testing and visual review.