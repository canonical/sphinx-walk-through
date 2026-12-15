Reference
=========

Directives
----------

``.. walk-through:: <source-file>``
    Outer directive that reads ``<source-file>``, resolves its child ``step`` and ``heading`` directives, splits the source into segments at step boundaries, and emits interactive code and prose blocks.

``.. heading:: <title>``
    Optional TOC-only grouping heading inside ``walk-through``. Subsequent steps are nested under this heading in the page table of contents.

``.. step:: <name> [title]``
    Defines a walk-through step with identifier ``<name>`` (matching ``[A-Za-z0-9_-]+``) and an optional inline-rST title (defaulting to ``<name>``). Directive body content is parsed as step prose.

Step options
------------

- ``:symbol:``: dotted Python class or function name (for example ``Alpha.__init__``) resolved via AST to bound the step span.
- ``:start-at:``, ``:start-at-first:``: start the step on the line containing the given substring (unique match vs. first match).
- ``:start-after:``, ``:start-after-first:``: start on the line after the matching line.
- ``:end-at:``, ``:end-at-first:``: end the step on the line containing the given substring.
- ``:end-before:``, ``:end-before-first:``: end on the line before the matching line.
- ``:emphasize-lines:``: comma-separated line numbers or ranges (relative to the step start) to highlight.
- ``:hide-lines:``: relative line numbers or ranges to hide when the step is active.
- ``:dim-lines:``: relative line numbers or ranges to dim when the step is active.

Roles
-----

``:step:`<name>`` / ``:step:`<label> <name>``
    Creates a cross-reference link to the step identified by ``<name>``.
