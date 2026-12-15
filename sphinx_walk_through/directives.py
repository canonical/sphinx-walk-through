"""Directive implementations for ``sphinx-walk-through``."""

import ast
import re
from typing import ClassVar

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util.docutils import SphinxDirective
from sphinx.util.typing import OptionSpec

from .nodes import (
    walk_through_heading_spec,
    walk_through_step_section,
    walk_through_step_spec,
)

STEP_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class HeadingDirective(SphinxDirective):
    """Inner directive: ``.. heading:: <title>``."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = False

    def run(self):
        return [
            walk_through_heading_spec(
                title=self.arguments[0].strip(),
                lineno=self.lineno,
            )
        ]


class StepDirective(SphinxDirective):
    """Inner directive: ``.. step:: <name> [title]``."""

    required_arguments = 1
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec: ClassVar[OptionSpec] = {
        "symbol": directives.unchanged,
        "start-at": directives.unchanged,
        "start-at-first": directives.unchanged,
        "start-after": directives.unchanged,
        "start-after-first": directives.unchanged,
        "end-at": directives.unchanged,
        "end-at-first": directives.unchanged,
        "end-before": directives.unchanged,
        "end-before-first": directives.unchanged,
        "emphasize-lines": directives.unchanged,
        "hide-lines": directives.unchanged,
        "dim-lines": directives.unchanged,
    }

    def run(self):
        name = self.arguments[0].strip()
        if not STEP_NAME_RE.match(name):
            return [
                self.state_machine.reporter.error(
                    f"WalkThrough step name '{name}' must match [A-Za-z0-9_-]+",
                    line=self.lineno,
                )
            ]

        title = self.arguments[1].strip() if len(self.arguments) > 1 else name
        spec = walk_through_step_spec(
            name=name,
            title=title,
            options=dict(self.options),
            lineno=self.lineno,
        )

        if self.content:
            prose_box = nodes.container(
                classes=[
                    "walk-through-prose",
                    "walk-through-item",
                    f"walk-through-step-{name}",
                ]
            )
            self.state.nested_parse(self.content, self.content_offset, prose_box)
            if prose_box.children:
                spec += prose_box

        return [spec]


class WalkThroughDirective(SphinxDirective):
    has_content = True
    required_arguments = 1
    optional_arguments = 0

    def _parse_steps(self):
        nested = nodes.Element()
        self.state.nested_parse(self.content, self.content_offset, nested)

        steps = []
        headings = []
        messages = []
        current_heading = None
        used_heading_ids = set()

        for child in nested.children:
            if isinstance(child, nodes.system_message):
                messages.append(child)
            elif isinstance(child, walk_through_heading_spec):
                h_title = child["title"]
                base_slug = nodes.make_id(h_title) or "section"
                slug = base_slug
                suffix = 2
                while slug in used_heading_ids:
                    slug = f"{base_slug}-{suffix}"
                    suffix += 1
                used_heading_ids.add(slug)
                current_heading = {
                    "id": f"heading-{slug}",
                    "title": h_title,
                    "lineno": child["lineno"],
                    "steps": [],
                }
                headings.append(current_heading)
            elif isinstance(child, walk_through_step_spec):
                steps.append(
                    {
                        "name": child["name"],
                        "title": child["title"],
                        "options": child["options"],
                        "prose_node": child.children[0] if child.children else None,
                        "lineno": child["lineno"],
                        "heading": current_heading,
                    }
                )
            else:
                messages.append(
                    self.state_machine.reporter.error(
                        "walk-through may only contain 'step' and 'heading' directives",
                        line=getattr(child, "line", None) or self.lineno,
                    )
                )

        return steps, headings, messages

    def _find_unique_line(
        self, step, opt_name, lines, needle, start_from, end_at, allow_multiple=False
    ):
        matches = _find_lines_matching(
            lines, needle, start_from=start_from, end_at=end_at
        )
        if not matches:
            self.state_machine.reporter.error(
                f"WalkThrough step '{step['name']}': {opt_name} '{needle}' not found",
                line=step["lineno"],
            )
            return None
        if len(matches) > 1 and not allow_multiple:
            line_list = ", ".join(str(n) for n in matches)
            self.state_machine.reporter.error(
                f"WalkThrough step '{step['name']}': ambiguous {opt_name} '{needle}' (matches lines {line_list})",
                line=step["lineno"],
            )
            return None
        return matches[0]

    def _resolve_step_span(self, step, lines, source_text):
        opts = step["options"]
        lineno = step["lineno"]
        total_lines = len(lines)

        bound_start = 1
        bound_end = total_lines

        if "symbol" in opts:
            span = _find_symbol_span(source_text, opts["symbol"])
            if span is None:
                self.state_machine.reporter.error(
                    f"WalkThrough step '{step['name']}': symbol '{opts['symbol']}' not found",
                    line=lineno,
                )
                return None
            bound_start, bound_end = span

        start_line = bound_start
        for opt_name, allow_multiple, is_after in (
            ("start-at", False, False),
            ("start-at-first", True, False),
            ("start-after", False, True),
            ("start-after-first", True, True),
        ):
            if opt_name in opts:
                found = self._find_unique_line(
                    step,
                    opt_name,
                    lines,
                    opts[opt_name],
                    bound_start,
                    bound_end,
                    allow_multiple=allow_multiple,
                )
                if found is None:
                    return None
                start_line = min(found + 1, bound_end) if is_after else found
                break

        end_line = bound_end
        for opt_name, allow_multiple, is_before in (
            ("end-at", False, False),
            ("end-at-first", True, False),
            ("end-before", False, True),
            ("end-before-first", True, True),
        ):
            if opt_name in opts:
                search_start = start_line + 1 if is_before else start_line
                found = self._find_unique_line(
                    step,
                    opt_name,
                    lines,
                    opts[opt_name],
                    search_start,
                    bound_end,
                    allow_multiple=allow_multiple,
                )
                if found is None:
                    return None
                end_line = max(start_line, found - 1) if is_before else found
                break

        return start_line, end_line

    def _make_step_header(self, step, step_num, prev_name, next_name, sublevel=False):
        name = step["name"]

        section = walk_through_step_section(
            ids=[f"step-{name}"],
            classes=["walk-through-step", "walk-through-item", f"walk-through-step-{name}"],
            sublevel=sublevel,
        )
        title_node = nodes.title(classes=["walk-through-step-title", "walk-through-step-header"])
        title_node += nodes.inline(text=str(step_num), classes=["walk-through-numeral"])
        title_strong = nodes.strong(classes=["walk-through-title"])
        inlines, _ = self.state.inline_text(step["title"], step["lineno"])
        title_strong.extend(inlines)
        title_node += title_strong

        nav = nodes.inline(classes=["walk-through-nav"])
        nav_parts = []
        if prev_name is not None:
            nav_parts.append(nodes.reference("", "Previous", refid=f"step-{prev_name}"))
        if next_name is not None:
            nav_parts.append(nodes.reference("", "Next", refid=f"step-{next_name}"))

        for i, ref in enumerate(nav_parts):
            if i > 0:
                nav += nodes.Text(" · ")
            nav += ref

        if nav_parts:
            title_node += nav

        section += title_node
        return section

    def run(self):
        env = self.env
        rel_filename, filename = env.relfn2path(self.arguments[0])
        env.note_dependency(filename)

        try:
            with open(filename, "r", encoding="utf-8") as f:
                source_text = f.read()
        except OSError as exc:
            return [
                self.state_machine.reporter.error(
                    f"Cannot read walk-through source '{rel_filename}': {exc}",
                    line=self.lineno,
                )
            ]

        lines = source_text.splitlines()
        total_lines = len(lines)

        steps, headings, messages = self._parse_steps()
        seen_names = set()
        valid_steps = []

        for s in steps:
            name = s["name"]
            if name in seen_names:
                self.state_machine.reporter.warning(
                    f"Duplicate walk-through step: {name}",
                    line=s["lineno"],
                )
                continue
            seen_names.add(name)
            span = self._resolve_step_span(s, lines, source_text)
            if span is None:
                continue
            s["start"], s["end"] = span
            s["step_index"] = len(valid_steps)
            s["hl_abs"] = set()
            if "emphasize-lines" in s["options"]:
                try:
                    rel_lines = _parse_line_spec(s["options"]["emphasize-lines"])
                    s["hl_abs"] = {s["start"] + n - 1 for n in rel_lines}
                except ValueError:
                    self.state_machine.reporter.warning(
                        f"WalkThrough step '{name}': invalid emphasize-lines '{s['options']['emphasize-lines']}'",
                        line=s["lineno"],
                    )
            s["hide_abs"] = set()
            if "hide-lines" in s["options"]:
                try:
                    rel_lines = _parse_line_spec(s["options"]["hide-lines"])
                    s["hide_abs"] = {s["start"] + n - 1 for n in rel_lines}
                except ValueError:
                    self.state_machine.reporter.warning(
                        f"WalkThrough step '{name}': invalid hide-lines '{s['options']['hide-lines']}'",
                        line=s["lineno"],
                    )
            s["dim_abs"] = set()
            if "dim-lines" in s["options"]:
                try:
                    rel_lines = _parse_line_spec(s["options"]["dim-lines"])
                    s["dim_abs"] = {s["start"] + n - 1 for n in rel_lines}
                except ValueError:
                    self.state_machine.reporter.warning(
                        f"WalkThrough step '{name}': invalid dim-lines '{s['options']['dim-lines']}'",
                        line=s["lineno"],
                    )
            valid_steps.append(s)
            if s.get("heading") is not None:
                s["heading"]["steps"].append(s["name"])

        for h in headings:
            if not h["steps"]:
                self.state_machine.reporter.warning(
                    f"WalkThrough heading '{h['title']}' has no steps",
                    line=h["lineno"],
                )

        ordered_names = [s["name"] for s in valid_steps]
        if not hasattr(env, "walk_through_steps"):
            env.walk_through_steps = {}
        env.walk_through_steps[env.docname] = {
            s["name"]: {
                "num": s["step_index"] + 1,
                "title": s["title"],
                "title_nodes": [
                    node.deepcopy()
                    for node in self.state.inline_text(s["title"], s["lineno"])[0]
                ],
            }
            for s in valid_steps
        }
        if not hasattr(env, "walk_through_headings"):
            env.walk_through_headings = {}
        env.walk_through_headings[env.docname] = [
            {
                "id": h["id"],
                "title": h["title"],
                "first_step": h["steps"][0],
                "steps": list(h["steps"]),
            }
            for h in headings
            if h["steps"]
        ]
        steps_by_start = {}
        for s in valid_steps:
            steps_by_start.setdefault(s["start"], []).append(s)

        boundaries = {1, total_lines + 1}
        for s in valid_steps:
            boundaries.add(s["start"])
            boundaries.add(s["end"] + 1)
        sorted_bounds = sorted(boundaries)

        output = list(messages)

        if ordered_names:
            start_bar = nodes.paragraph(classes=["walk-through-start"])
            start_bar += nodes.reference(
                "", "Start walk-through", refid=f"step-{ordered_names[0]}"
            )
            output.append(start_bar)

        for i in range(len(sorted_bounds) - 1):
            seg_start = sorted_bounds[i]
            seg_end = sorted_bounds[i + 1] - 1
            if seg_start > total_lines:
                break

            for s in steps_by_start.get(seg_start, []):
                step_idx = s["step_index"]
                prev_name = ordered_names[step_idx - 1] if step_idx > 0 else None
                next_name = (
                    ordered_names[step_idx + 1]
                    if step_idx + 1 < len(ordered_names)
                    else None
                )
                output.append(
                    self._make_step_header(s, step_idx + 1, prev_name, next_name)
                )
                if s["prose_node"] is not None:
                    output.append(s["prose_node"])

            seg_lines = lines[seg_start - 1 : seg_end]
            actual_start = seg_start
            while seg_lines and not seg_lines[0].strip():
                seg_lines.pop(0)
                actual_start += 1
            while seg_lines and not seg_lines[-1].strip():
                seg_lines.pop()

            if seg_lines:
                actual_end = actual_start + len(seg_lines) - 1
                active_steps = [
                    s
                    for s in valid_steps
                    if s["start"] <= seg_start and seg_end <= s["end"]
                ]
                step_classes = [f"walk-through-step-{s['name']}" for s in active_steps]
                hl_lines = sorted(
                    {
                        abs_line - actual_start + 1
                        for s in active_steps
                        for abs_line in s["hl_abs"]
                        if actual_start <= abs_line <= actual_end
                    }
                )
                hl_idx_map = {ln: idx for idx, ln in enumerate(hl_lines)}
                hl_classes = [
                    f"walk-through-hl-{s['name']}-{hl_idx_map[abs_line - actual_start + 1]}"
                    for s in active_steps
                    for abs_line in sorted(s["hl_abs"])
                    if actual_start <= abs_line <= actual_end
                ]
                hide_classes = []
                for s in active_steps:
                    hidden_idxs = [
                        abs_line - actual_start
                        for abs_line in s["hide_abs"]
                        if actual_start <= abs_line <= actual_end
                    ]
                    for r_start, r_end in _contiguous_ranges(hidden_idxs):
                        hide_classes.append(
                            f"walk-through-hide-{s['name']}-{r_start}-{r_end}"
                        )
                    dim_idxs = [
                        abs_line - actual_start
                        for abs_line in s["dim_abs"]
                        if actual_start <= abs_line <= actual_end
                    ]
                    for r_start, r_end in _contiguous_ranges(dim_idxs):
                        hide_classes.append(
                            f"walk-through-dim-{s['name']}-{r_start}-{r_end}"
                        )
                code_text = "\n".join(seg_lines)
                code_node = nodes.literal_block(
                    code_text,
                    code_text,
                    language="python",
                    classes=["walk-through-code", "walk-through-item"]
                    + step_classes
                    + hl_classes
                    + hide_classes,
                )
                code_node["linenos"] = True
                highlight_args = {"linenostart": actual_start}
                if hl_lines:
                    highlight_args["hl_lines"] = hl_lines
                code_node["highlight_args"] = highlight_args
                output.append(code_node)

        return output


def _contiguous_ranges(indices):
    if not indices:
        return []
    sorted_idx = sorted(indices)
    ranges = []
    start = end = sorted_idx[0]
    for idx in sorted_idx[1:]:
        if idx == end + 1:
            end = idx
        else:
            ranges.append((start, end))
            start = end = idx
    ranges.append((start, end))
    return ranges


def _parse_line_spec(spec):
    lines = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            lines.update(range(int(start_s), int(end_s) + 1))
        else:
            lines.add(int(part))
    return lines


def _find_symbol_span(source_text, symbol_path):
    tree = ast.parse(source_text)
    parts = symbol_path.split(".")

    def search(body, remaining):
        target = remaining[0]
        for node in body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == target:
                    if len(remaining) == 1:
                        return node.lineno, node.end_lineno
                    return search(node.body, remaining[1:])
        return None

    return search(tree.body, parts)


def _find_lines_matching(lines, needle, start_from=1, end_at=None):
    limit = min(end_at, len(lines)) if end_at is not None else len(lines)
    return [
        lineno
        for lineno in range(start_from, limit + 1)
        if needle in lines[lineno - 1]
    ]
