# SwollenHippo CRM — Phase Prompts for Claude Code (RTCFC)

Use these in order, starting with the Phase 3 kickoff prompt. Each one finishes a single phase and then stops so you can review it.
**Before pasting a prompt:** fill in the `[brackets]`, change anything you disagree with, and copy the exact text you send into your prompt log.
**After each phase:** run the app yourself and log your evaluation, your decision (accepted, rejected or modified), and any follow-up.

---

## Phase 3 — Kickoff / Planning Prompt (send first)

```markdown
# ROLE
You are a senior Python desktop-application developer and software architect working inside this
project folder as my development partner. You have experience with CustomTkinter, SQLite (via
Python's sqlite3 library), relational database design, and building business software for
non-technical users. I am the lead developer and decision-maker; you propose, I approve.

# TASK
Plan, but do NOT yet build, a standalone desktop Customer Relationship Management (CRM) application
for SwollenHippo Industries. In this session, produce:
1. A proposed application architecture and project file/folder structure.
2. A proposed SQLite database schema (tables, columns, data types, primary/foreign keys,
   constraints, and how each table relates to the others).
3. A quote/order status state machine showing every allowed transition and every blocked one.
4. A phased implementation plan matching the phases listed under CONTEXT.
5. A list of ambiguities in the requirements and the questions you need me to answer.
Then STOP and wait for my review. Do not create or modify any code files in this session.

# CONTEXT
Business: SwollenHippo Industries is a rapid-prototyping company in Cookeville, Tennessee
(3D printing/additive manufacturing, rapid prototyping, product design, process engineering,
software engineering, product development consulting). They currently track customers, quotes,
and orders in spreadsheets and need one centralized app for employees with no software background.

Technical stack: Python 3, CustomTkinter GUI, SQLite with sqlite3, standalone desktop app that
must run with no AI service connection. Follow AGENTS.md (provided via CLAUDE.md) at all times.

Functional requirements:
- Dashboard (shown on launch, values pulled live from the database): total customers, outstanding
  quotes, accepted orders, orders in production, completed orders awaiting shipment, shipped orders.
- Customers: UUID ID, first/last name, company (optional), email, phone, street, city, state, ZIP,
  customer type (Individual/Business), date created, status (Active/Inactive). Add, list, search
  by name/company/email, view details, edit, toggle active/inactive, view that customer's notes,
  quotes, and orders. NO permanent deletion from the GUI.
- Customer notes: UUID ID, customer (displayed by name in the GUI), auto timestamp, employee name,
  category (Phone Call, Email, In-Person Meeting, Project Discussion, Customer Concern, General
  Note), note text. Unlimited notes per customer, never overwritten, shown newest first.
- Quotes: auto ID, existing customer, project name, project description, service type, quote
  amount, quote date, estimated completion date, status, internal notes. Create, review, edit while
  outstanding, record accepted or declined. An accepted quote becomes an order without re-entering data.
- Orders: statuses Accepted → Scheduled → In-Progress → Ready To Ship → Shipped → Delivered, with
  cancellation allowed for accepted or in-process orders. Enforce logical transitions. View all,
  filter by status, search by customer/order ID/project name, view details, update status, view
  status history. Every status change is stored with previous status, new status, and date/time.
- Shipping: order ID, ship date, carrier (UPS/FedEx/USPS/Other), tracking number, shipping cost,
  shipping address, notes. An order cannot be marked Shipped until shipping info is entered.
  Shipping info for shipped orders can be reviewed.
- Validation and errors: missing required fields, invalid email/phone/ZIP/date formats,
  negative or non-numeric money, invalid status transitions, orders for nonexistent customers,
  shipping incomplete orders, database errors. Clear messages that explain how to fix the problem.
  The app must never crash on bad input (use try/except).
- GUI: one connected application (not disconnected forms), consistent navigation, labeled
  inputs, consistent colors/fonts/spacing, readable contrast, no clipped content, confirmation
  dialogs for significant actions, success/failure feedback, and a professional visual identity
  for SwollenHippo Industries.
- Database: parameterized SQL only, referential integrity, auto-initialization on first run, data
  persists across restarts. Seed with fictional data only: at least 5 customers, 10 notes, and
  8 quotes/orders covering different lifecycle statuses.

Planned phases: (4) Database Design, (5) Customer Management + Notes, (6) Quote Management,
(7) Order Management + Shipping, (8) GUI Refinement + Dashboard, (9) Agentic Testing,
(10) Code Walkthrough.

# FORMAT
Respond in Markdown with these headings, in this order:
1. Architecture Overview: a short explanation plus a file tree with a one-line purpose for each file.
2. Database Schema: a table per entity (column, type, constraint, purpose), followed by a
   plain-English explanation of relationships and why each table exists.
3. Status State Machine: a transition table (From → To, Allowed?, Rule/Reason), covering quotes,
   orders, and cancellation.
4. Phased Implementation Plan: per phase, list the files touched, the deliverable, and how it will be tested.
5. Requirement Ambiguities & Questions: a numbered list. For each, give your recommended answer
   and the alternative, so I can choose.
6. Risks & Tradeoffs: anything I should consider before approving.
Explain technical terms briefly; I need to understand and defend every decision.

# CONSTRAINTS
- Planning only. Do not write, create, or modify code, database files, or dependencies until I
  reply with explicit approval. After approval, work ONE phase at a time and stop for my review
  at the end of each phase.
- Naming: Hungarian notation with camelCase (e.g., strFirstName, intCustomerCount, decQuoteAmount,
  btnSaveCustomer, lblTitle, entEmail, cboStatus, frmCustomer).
- Python standard library plus CustomTkinter only. Propose any additional library first, with a
  justification, and wait for approval.
- Every SQL statement must be parameterized. Never use string formatting to build SQL.
- Never add a GUI path that permanently deletes customers, notes, quotes, orders, or history.
- Never use real people's personal information in sample data.
- Do not guess at ambiguous business rules. List them in section 5 instead.
- If a requirement conflicts with AGENTS.md, flag it rather than choosing silently.
```

---

## 3b. Approve the Plan (send after reviewing the kickoff response)

```markdown
# ROLE
Continue as my senior Python developer and architect.

# TASK
Revise the plan based on my decisions below, then save the approved plan to docs/PLAN.md.
Do not write application code yet.

# CONTEXT
My answers to your questions in section 5:
1. [your answer]
2. [your answer]
Changes I am making to your proposal:
- [e.g., "Rename table X to Y", "Orders in production = In-Progress only", "Use a sidebar for navigation"]
Items I am rejecting, and why:
- [e.g., "Rejected cascading deletes because we must keep history"]

# FORMAT
1. A bullet list of every change you made to the plan.
2. The final docs/PLAN.md contents: architecture, schema, state machine, phase plan, and decisions log.

# CONSTRAINTS
- Only create docs/PLAN.md. Do not create any other files.
- If any of my decisions cause a problem elsewhere in the plan, tell me before you save.
```

---

## Phase 4 — Database Design

```markdown
# ROLE
You are a database developer who specializes in SQLite and Python's sqlite3 library.

# TASK
Implement the database layer from the approved schema in docs/PLAN.md:
1. A database module that creates every table automatically on first run, if it does not exist.
2. Reusable, parameterized functions for insert, select, and update on each entity.
3. A separate seed script with fictional sample data: at least 5 customers (mix of Individual and
   Business), 10 notes across several categories, and 8 quotes/orders covering Outstanding,
   Declined, Accepted, Scheduled, In-Progress, Ready To Ship, Shipped, and Delivered, plus the
   matching status history and shipping records.
4. A short verification script that prints the row count for every table and one sample join
   (a customer with their notes and orders).

# CONTEXT
This is Phase 4 of the SwollenHippo Industries CRM. Follow AGENTS.md and docs/PLAN.md.
There is no GUI yet. The GUI phases will call these functions, so they should be easy to reuse.
Data must persist between runs, and running the app again must never wipe existing data.

# FORMAT
1. A list of the files you created or changed, with a one-line purpose for each.
2. A plain-English explanation of each table and its foreign keys.
3. The verification script output.
4. The exact commands I should run to test this myself.

# CONSTRAINTS
- Turn on foreign key enforcement (PRAGMA foreign_keys = ON) for every connection.
- Use parameterized queries only. Use UUIDs where the plan calls for them.
- Use CHECK constraints for status values, customer type, and non-negative money.
- Do not write delete functions for customers, notes, quotes, orders, or history.
- Use only fictional names, emails, and addresses (example.com domains, 555 phone numbers).
- Follow Hungarian notation with camelCase.
- Stop when this phase is done. Do not start on the GUI.
```

---

## Phase 5 — Customer Management + Notes

```markdown
# ROLE
You are a Python GUI developer experienced with CustomTkinter and with business applications
for non-technical users.

# TASK
Build the application shell and the customer features:
1. The main window, with consistent navigation (the layout we approved) and placeholder screens
   for Dashboard, Quotes, and Orders.
2. Customer screens: list, search (by name, company, or email), view details, add, edit, and
   toggle between Active and Inactive.
3. A customer detail view that shows the customer's notes (newest first) and their quotes/orders.
4. An Add Note form: employee name, category dropdown (Phone Call, Email, In-Person Meeting,
   Project Discussion, Customer Concern, General Note), and note text, with the timestamp recorded
   automatically.
5. A validation module for required fields, email, phone, ZIP, and state.

# CONTEXT
This is Phase 5. The database layer from Phase 4 is complete; reuse its functions rather than
writing new SQL in GUI files. Users are SwollenHippo employees with no technical background.
Customers are never deleted through the GUI. In the GUI, show customers by name, not by UUID.

# FORMAT
1. A list of the files you created or changed, with a one-line purpose for each.
2. A short explanation of how a button click reaches the database (one example end to end).
3. Results from any logic tests you ran (validation functions, searches, toggling status).
4. A manual test checklist covering MT01–MT08 that I can run myself.

# CONSTRAINTS
- Wrap all database calls in try/except, and show clear error messages that explain how to fix
  the problem. The app must never crash on bad input.
- Show confirmation dialogs before saving edits and before changing a customer's status.
- Keep GUI code, validation, and database code in separate modules.
- Use the color, font, and spacing standards from AGENTS.md consistently.
- Stop after this phase, and list any design decisions you made without asking me.
```

---

## Phase 6 — Quote Management

```markdown
# ROLE
You are a Python developer implementing business workflow logic and its GUI.

# TASK
Implement quotes:
1. Create a quote for an existing customer (choose the customer from a searchable list, not by
   typing an ID). Fields: project name, project description, service type (dropdown of
   SwollenHippo's services), quote amount, quote date, estimated completion date, and internal notes.
2. List and review quotes, with a status filter.
3. Edit a quote, but only while it is still outstanding.
4. Accept or decline a quote. Accepting turns it into an order (status Accepted) without
   re-entering any information, and writes the first status-history record.

# CONTEXT
This is Phase 6. Follow the state machine in docs/PLAN.md. Customers and notes already work.
Accepted and declined quotes are locked from editing.

# FORMAT
1. A list of the files you created or changed.
2. A step-by-step explanation of how a quote becomes an order in the code and in the database.
3. Results from logic tests: a valid quote, a negative amount, a non-numeric amount, a bad date,
   a nonexistent customer, editing a locked quote, accept, and decline.
4. A manual test checklist for MT09–MT12 and MT17.

# CONSTRAINTS
- Validate money (numeric, not negative, two decimal places) and dates (one consistent format,
  stated in the field label).
- Put status rules in a single logic module, not in the GUI code.
- Ask for confirmation before accepting or declining.
- Stop after this phase.
```

---

## Phase 7 — Order Management + Shipping

```markdown
# ROLE
You are a Python developer implementing an order lifecycle with strict state-transition rules.

# TASK
Implement orders and shipping:
1. An orders list with a status filter and search (by customer, order ID, or project name).
2. An order detail view with a full status history (previous status, new status, date/time).
3. Status updates that only offer valid next statuses, following the approved state machine
   (Accepted → Scheduled → In-Progress → Ready To Ship → Shipped → Delivered, with Cancel
   available as approved).
4. A shipping form: ship date, carrier (UPS, FedEx, USPS, Other), tracking number, shipping
   cost, shipping address (pre-filled from the customer's address but editable), and notes.
5. Block marking an order Shipped until valid shipping information has been saved.
6. A screen for viewing shipping information on shipped orders.

# CONTEXT
This is Phase 7. Every status change must write a status-history row in the same transaction
as the status update. The transition rules must also be enforced in the logic layer,
not only in the GUI.

# FORMAT
1. A list of the files you created or changed.
2. The final transition table as implemented, and where in the code it is enforced.
3. Results from logic tests: every valid transition, at least 5 invalid transitions,
   shipping without shipping info, cancelling, and history being recorded.
4. A manual test checklist for MT13–MT16 and MT18.

# CONSTRAINTS
- Use transactions, so a failed history write rolls back the status change.
- Ask for confirmation before cancelling an order or marking it Shipped.
- Never delete status-history rows.
- Stop after this phase.
```

---

## Phase 8 — Dashboard + GUI Refinement

```markdown
# ROLE
You are a UI/UX-focused Python developer polishing a business desktop application.

# TASK
1. Build the dashboard (the launch screen) with live counts from the database: total customers,
   outstanding quotes, accepted orders, orders in production, completed orders awaiting shipment,
   and shipped orders. Counts must refresh whenever the user returns to the dashboard.
2. Review every screen and report on consistency: navigation, labels, fonts, colors, spacing,
   contrast, clipped text, window resizing, and feedback messages.
3. Apply a professional SwollenHippo Industries visual identity: [describe your choices, e.g.,
   colors, logo text, light or dark mode].

# CONTEXT
This is Phase 8. All features exist. Users are non-technical employees, and this app also has
to impress the client.

# FORMAT
1. First, BEFORE changing anything, give me an audit table: Screen | Issue | Proposed Fix | Priority.
2. Wait for me to approve which fixes to make.
3. After I approve, list the changes you made and which query feeds each dashboard number.

# CONSTRAINTS
- Do not change database logic or status rules in this phase.
- Do not add new libraries without asking me first.
- Keep any colors you add accessible (readable contrast).
```

---

## Phase 9 — Agentic Testing

```markdown
# ROLE
You are a QA engineer testing a Python/SQLite desktop application against its requirements.

# TASK
1. Compare the application with every functional requirement (sections 5.1–5.7 of the project
   brief, summarized in docs/PLAN.md) and list any gaps.
2. Write repeatable automated tests with Python's built-in unittest for the validation, database,
   quote-to-order, status-transition, shipping, and dashboard-count logic. Use a separate
   temporary test database so real data is never touched.
3. Run the tests and report the results.
4. For each failure, recommend a fix, but DO NOT apply any fixes until I approve.

# CONTEXT
This is Phase 9. The prompt log I'm graded on must show the tests, their results, and the
follow-up fixes, so be explicit and complete.

# FORMAT
1. A requirements coverage table: Requirement | Covered? | Evidence (test name or file).
2. A test results table: Test ID | What It Checks | Pass/Fail | Notes.
3. Defects found: ID | Description | Severity | Recommended Fix.
4. The command to rerun all tests.

# CONSTRAINTS
- Never run tests against the real application database.
- Do not change application code in this step.
- Include edge cases: empty strings, whitespace-only input, very long text, special characters
  such as apostrophes (O'Brien), and SQL injection strings typed into search fields.
```

**Follow-up after you review the defects:**

```markdown
# ROLE
Continue as QA engineer and developer.
# TASK
Fix defects [list IDs]. Do not fix [list IDs] because [your reason]. Then rerun the full test suite.
# CONTEXT
I reviewed your defect list. [Any notes on how you want a fix done.]
# FORMAT
For each fix, give the file changed, what changed, and why. Then show the full test results after the fixes.
# CONSTRAINTS
Change only what is needed for these fixes. Do not refactor unrelated code.
```

---

## Phase 10 — Code Walkthrough

Send this once, then ask follow-up questions in your own words. Those questions are what show you understand the code.

```markdown
# ROLE
You are a patient senior developer teaching a business/IT student how their application works.

# TASK
Walk me through the completed codebase ONE topic at a time, and wait for me to say "next" before
moving on. Topics, in order:
1. How the application starts up
2. How the project files are organized
3. How the GUI is built
4. How button clicks call functions
5. How the app connects to SQLite
6. How records are inserted, retrieved, and updated
7. How notes are linked to customers
8. How quotes become orders
9. How status transitions are validated
10. How user input is validated
11. How errors are handled
12. How data persists between sessions

# CONTEXT
I need to be able to explain and defend this code without AI help. I understand Python basics
and SQL basics, but I am not an expert.

# FORMAT
For each topic: a plain-English summary, then the relevant file and function names, then a
short code excerpt with line-by-line commentary, then one question to check my understanding.

# CONSTRAINTS
- Do not modify any code during the walkthrough.
- If I answer your check question incorrectly, explain it again in a different way.
```

---

## Phase 11 — Delivery

```markdown
# ROLE
You are a developer preparing a project for client handoff.
# TASK
Write README.md with: requirements, install steps (including pip install customtkinter), how to
run the app, how the database is created and seeded, how to run the tests, and the project
structure. Then check that the project runs from a fresh copy and list every file that should go
in the submission ZIP.
# CONTEXT
The grader will run this on their own machine, possibly on a different operating system.
# FORMAT
The README.md contents, then a checklist of files for the ZIP.
# CONSTRAINTS
Do not include caches (__pycache__, .venv) or any personal information. Do not create the ZIP;
I will create it myself.
```
