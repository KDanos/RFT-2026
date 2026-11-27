# Plan: View-owned columns (AnalysisView user dataset)

**Date:** 2026-11-23  
**Status:** Ready for Modular Build  
**Scope:** Analysis view tabular data — immutable analysis columns + mutable / computed view columns

---

## Goal

- Analysis-imported columns stay **immutable** in the filterable table.
- `AnalysisView` owns a **mutable** `user_dataset` (extra columns only; same rows as analysis data).
- Tabular sidebar gains a **View Data** tree (alongside Analysis Data).
- Filterable table (and charts via the proxy) see one **combined** dataframe: analysis projection ⊕ user columns.
- Initial seed columns: **Include**, **Zone**, **Flag**, **Depth_shifted**.
- Later: formula-driven columns (e.g. `Depth_shifted = Vertical Depth + 2`), evaluated with **`simpleeval`**.

---

## Ownership / SSOT

| Store | Owns | Mutable via this table? |
|---|---|---|
| `AnalysisObject.analysis_dataset` | Imported/merged analysis data | No |
| `AnalysisView.user_dataset` | View-only columns (`dataframe` + `column_specs`) | Yes (manual edits / formulas) |
| `AnalysisView.df` + `column_specs` | **Display** frame for table/proxy (combined) | Rebuild from sources; not the long-term home of user values |

**Preferred:** keep raw user values only in `user_dataset`; rebuild combined `view.df` when analysis selection or user data changes.

Use the type name **`AnalysisView`** (not “AnalysisViewObject”) in docs and comments.

---

## Data shape

### `user_dataset`

Same pattern as `DataSet` (or a slim twin): `dataframe` + `column_specs`.

- Row count/order aligned with analysis rows (shared index; reindex on analysis dataset change).
- Columns only — never add analysis rows via this feature.

### Initial columns (seed specs)

| Column | Role | Suggested `quantity_key` |
|---|---|---|
| **Include** | Yes/no | boolean or dimensionless categorical |
| **Zone** | Text label | dimensionless (text) |
| **Flag** | Integer flag | dimensionless (integer) |
| **Depth_shifted** | Length (computed or seeded) | `length` (+ project default length unit) |

### Later: formula columns

Store expression metadata (on the spec or a side map) and recompute into `user_dataset.dataframe`.  
Example: `Depth_shifted = "Vertical Depth" + 2` (length = length + constant in user units, then store SI as elsewhere).

**Engine:** use **[`simpleeval`](https://github.com/danthedeckie/simpleeval)** (`pip install simpleeval`) to evaluate user formulas safely (AST sandbox). Pass allowed column Series (and any whitelisted helpers) as names/functions. Do **not** use raw Python `eval` or untrusted `pandas.eval` on free-typed formulas.

---

## Merge (single pipeline)

Helper in `analysis_view_data_manager` (conceptually):

```text
combined_df, combined_specs = merge(analysis_projection, user_dataset)
```

- Concatenate **columns** only; no new rows.
- Call from **every** rebuild path (`_load_filterable_table`, `_on_view_df_change`, dataset/unit refresh that reloads the table) — not only load.
- **Do not** merge inside the proxy or inside `FilterableTable` (keep the table single-`df`).
- **Do not** special-case `_pass_df_to_plots`: the proxy already feeds filtered rows from the table’s model; if the model is combined, plots see the same row set.

`_load_filterable_table` is a **call site**, not the only merge site.

---

## UI

1. **Tabular sidebar — View Data tree** — show/hide user columns (mirror Analysis Data pattern).
2. **Filterable table** — one combined df.
   - Today the whole table is already display-only (`PandasTableModel` has no edit `flags`/`setData`).
   - Later: **opt-in editability** for user columns only; analysis columns remain non-editable.
3. **Charts** — unchanged path: filtered combined df from proxy.

---

## Edit / formula write-back

- Cell edits on user columns → write to `user_dataset`, then refresh combined `view.df` (prefer write to `user_dataset` first).
- Formula columns: define expression once → evaluate with **`simpleeval`** over analysis (+ other user) columns → fill `user_dataset` column → merge.

---

## Read-only note

No separate “lock analysis columns” feature is required first: the table is already immutable.  
When user columns become editable, enforce **selective** editability (user cols only).

---

## Risks to handle early

- **Row alignment** when the analysis dataset is replaced/edited (reindex, fill NA, or wipe user rows).
- **`column_filters` keyed by index** shifting when columns are inserted → prefer name-based keys or rebuild filters after merge.
- **Persistence:** serialize `user_dataset` with the view in the project file.

---

## Formula engine (decision)

**Chosen library: [`simpleeval`](https://github.com/danthedeckie/simpleeval)** — add via `pip install simpleeval` when Modular Build reaches formula columns.

| Piece | Owner |
|---|---|
| Expression evaluation | **`simpleeval`** (import) |
| Formula dialog / column pickers UI | Project-built (PyQt); no Excel-like calculator widget is imported |

Nothing in-repo provides a column-formula UI today. `simpleeval` covers **safe evaluation** only; the dialog is still ours to build.

---

## Suggested Modular Build order

1. Model: `user_dataset` on `AnalysisView` + default four columns (Include, Zone, Flag, Depth_shifted).
2. Merge helper + wire rebuild call sites.
3. Table shows combined df (still all read-only).
4. Selective editability for user columns + write-back.
5. View Data tree in tabular sidebar.
6. Formula dialog + **`simpleeval`** evaluation for derived columns (e.g. Depth_shifted from Vertical Depth).

---

## Clarifications locked in

1. Read-only of analysis data is already the table default; later work is opt-in edit for user cols.
2. Computed columns (e.g. depth shift) are in scope as a later phase of `user_dataset`.
3. Fourth seed column is **Depth_shifted** (`length`), not Pres_now.
4. Formula engine: **`simpleeval`** (required for this feature); formula dialog UI is project-built.
