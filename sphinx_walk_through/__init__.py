"""Sphinx extension providing the ``walk-through`` directive."""

import html
import os
import re

from docutils import nodes as docutils_nodes
from sphinx.util import logging

from .directives import HeadingDirective, StepDirective, WalkThroughDirective
from .nodes import (
    _depart_step_section,
    _visit_step_section,
    step_xref,
    walk_through_step_section,
)

__version__ = "0.1.0"

logger = logging.getLogger(__name__)

STEP_TOC_ITEM_RE = re.compile(
    r'<li><a class="reference internal" href="#step-[A-Za-z0-9_-]+">.*?<span class="walk-through-numeral">(\d+)</span>.*?</a></li>'
)
STEP_TOC_GROUP_RE = re.compile(
    r'(?:<li><a class="reference internal" href="#step-[A-Za-z0-9_-]+">.*?</a></li>\s*)+'
)
STEP_TOC_NAV_RE = re.compile(r'<span class="walk-through-nav">.*?</span>')
STEP_TOC_SPAN_RE = re.compile(
    r'<span class="walk-through-numeral">(\d+)</span><strong class="walk-through-title">(.*?)</strong>'
)
ROLE_TARGET_RE = re.compile(r"^(.+?)\s*<([A-Za-z0-9_-]+)>$")


def _step_role(name, rawtext, text, lineno, inliner, options=None, content=None):
    match = ROLE_TARGET_RE.match(text.strip())
    if match:
        label, target = match.group(1).strip(), match.group(2)
        has_explicit_label = True
    else:
        label, target = text.strip(), text.strip()
        has_explicit_label = False

    node = step_xref(
        rawtext,
        target=target,
        label=label,
        has_explicit_label=has_explicit_label,
    )
    node.line = lineno
    return [node], []


def _purge_walk_through_steps(app, env, docname):
    if hasattr(env, "walk_through_steps"):
        env.walk_through_steps.pop(docname, None)
    if hasattr(env, "walk_through_headings"):
        env.walk_through_headings.pop(docname, None)


def _resolve_step_xrefs(app, doctree, fromdocname):
    steps_by_doc = getattr(app.env, "walk_through_steps", {})
    for node in doctree.findall(step_xref):
        target = node["target"]
        found = None
        target_doc = None
        if target in steps_by_doc.get(fromdocname, {}):
            found = steps_by_doc[fromdocname][target]
            target_doc = fromdocname
        else:
            for docname, doc_steps in steps_by_doc.items():
                if target in doc_steps:
                    found = doc_steps[target]
                    target_doc = docname
                    break

        if found is None:
            logger.warning(
                "Unknown walk-through step '%s'",
                target,
                location=node,
            )
            node.replace_self(docutils_nodes.literal(node["label"], node["label"]))
            continue

        ref = docutils_nodes.reference("", "", classes=["walk-through-step-ref"])
        if target_doc == fromdocname:
            ref["refid"] = f"step-{target}"
        else:
            ref["refuri"] = (
                app.builder.get_relative_uri(fromdocname, target_doc)
                + f"#step-{target}"
            )

        if node["has_explicit_label"]:
            ref += docutils_nodes.Text(node["label"])
        else:
            ref.extend(n.deepcopy() for n in found["title_nodes"])

        node.replace_self(ref)


def _add_static_path(app):
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if static_dir not in app.config.html_static_path:
        app.config.html_static_path.append(static_dir)


HEADING_TOC_ITEM_RE = re.compile(
    r'<li>(<a class="reference internal" href="#(heading-[A-Za-z0-9_-]+)">.*?</a>)</li>'
)
WALK_THROUGH_TOC_GROUP_RE = re.compile(
    r'(?:<li><a class="reference internal" href="#(?:step|heading)-[A-Za-z0-9_-]+">.*?</a></li>\s*)+'
)


def _sort_walk_through_toc(app, pagename, templatename, context, doctree):
    toc = context.get("toc")
    if not toc or ("#step-" not in toc and "#heading-" not in toc):
        return

    headings = []
    if app is not None and hasattr(app, "env"):
        headings = getattr(app.env, "walk_through_headings", {}).get(pagename, [])

    if headings:
        step_lis = {}
        for m in STEP_TOC_ITEM_RE.finditer(toc):
            href_m = re.search(r'href="#step-([A-Za-z0-9_-]+)"', m.group(0))
            if href_m:
                cleaned = STEP_TOC_SPAN_RE.sub(
                    r"\1. \2", STEP_TOC_NAV_RE.sub("", m.group(0))
                )
                step_lis[href_m.group(1)] = cleaned

        def rebuild_group(match):
            parts = []
            for h in headings:
                children = [step_lis[s] for s in h["steps"] if s in step_lis]
                label = html.escape(h["title"])
                anchor = f'<a class="reference internal" href="#step-{h["first_step"]}">{label}</a>'
                if children:
                    parts.append(
                        f"<li>{anchor}<ul>\n" + "\n".join(children) + "\n</ul></li>"
                    )
                else:
                    parts.append(f"<li>{anchor}</li>")
            return "\n".join(parts) if parts else match.group(0)

        context["toc"] = WALK_THROUGH_TOC_GROUP_RE.sub(rebuild_group, toc)
        return

    def sort_group(match):
        lis = list(STEP_TOC_ITEM_RE.finditer(match.group(0)))
        if not lis:
            return match.group(0)
        sorted_lis = sorted(lis, key=lambda m: int(m.group(1)))
        cleaned = [
            STEP_TOC_SPAN_RE.sub(r"\1. \2", STEP_TOC_NAV_RE.sub("", m.group(0)))
            for m in sorted_lis
        ]
        return "\n".join(cleaned)

    context["toc"] = STEP_TOC_GROUP_RE.sub(sort_group, toc)


def setup(app):
    app.add_node(
        walk_through_step_section,
        html=(_visit_step_section, _depart_step_section),
    )
    app.add_directive("walk-through", WalkThroughDirective)
    app.add_directive("step", StepDirective)
    app.add_directive("heading", HeadingDirective)
    app.add_role("step", _step_role)
    app.connect("env-purge-doc", _purge_walk_through_steps)
    app.connect("doctree-resolved", _resolve_step_xrefs)
    app.connect("builder-inited", _add_static_path)
    app.add_css_file("walk-through.css")
    app.add_js_file("walk-through.js")
    app.connect("html-page-context", _sort_walk_through_toc)
    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
