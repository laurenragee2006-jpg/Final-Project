# CLAUDE.md — SwollenHippo Industries CRM

The project rules for AI coding assistants live in **`AGENTS.md`**; read it first and follow it exactly. This file is a short summary for tools that look for `CLAUDE.md`.

- **Status:** all development phases (1–11) are complete. Do not change code, the schema, status rules, or the sample database without the lead developer's explicit approval.
- **Libraries:** Python standard library, `customtkinter`, and `Pillow` only.
- **Naming:** Hungarian camelCase with the approved prefixes `str int flt bln lst tpl dct obj frm lbl btn ent cmb txt tbl swt tab img`.
- **SQL:** only in `database/`, always with `?` placeholders, writes inside `db_manager.runTransaction()`. There are no DELETE statements; triggers block deletes.
- **Layers:** `gui` → `logic` → `validation` / `database`.
- **Data:** never modify or reset `data/swollenhippo_crm.db` unless asked. Sample data must stay fictional.
- **Tests:** `python3 -m unittest discover -s tests -t . -v` (temporary databases only) and `python3 scripts/verify_database.py`.
- **History:** every approved decision is recorded in `docs/PLAN.md`; setup and launch steps are in `README.md`.
