"""Sphinx extension providing the ``walk-through`` directive."""

import os
import re

from docutils import nodes as docutils_nodes
from sphinx import addnodes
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


def _step_name_from_toc_li(li):
    ref = li.next_node(docutils_nodes.reference)
    if ref is not None:
        anchor = ref.get("anchorname", "")
        if anchor.startswith("#step-"):
            return anchor[len("#step-") :]
    return None


def _clean_step_toc_li(li):
    ref = li.next_node(docutils_nodes.reference)
    if ref is None:
        return
    new_children = []
    for child in ref.children:
        classes = child.get("classes", []) if isinstance(child, docutils_nodes.Element) else []
        if "walk-through-nav" in classes:
            continue
        if "walk-through-numeral" in classes:
            new_children.append(docutils_nodes.Text(f"{child.astext()}. "))
        elif "walk-through-title" in classes:
            new_children.extend(child.children)
        else:
            new_children.append(child)
    ref.children = []
    ref.extend(new_children)


def _update_walk_through_toc(app, doctree):
    docname = app.env.docname
    toc = app.env.tocs.get(docname)
    if toc is None:
        return

    steps = getattr(app.env, "walk_through_steps", {}).get(docname, {})
    headings = getattr(app.env, "walk_through_headings", {}).get(docname, [])
    if not steps and not headings:
        return

    for bl in list(toc.findall(docutils_nodes.bullet_list)):
        step_lis = {}
        first_step_idx = None
        for idx, child in enumerate(bl.children):
            if isinstance(child, docutils_nodes.list_item):
                name = _step_name_from_toc_li(child)
                if name is not None:
                    if first_step_idx is None:
                        first_step_idx = idx
                    _clean_step_toc_li(child)
                    step_lis[name] = child

        if not step_lis:
            continue

        if headings:
            replacement_lis = []
            for h in headings:
                children_lis = [step_lis[s] for s in h["steps"] if s in step_lis]
                heading_ref = docutils_nodes.reference(
                    "",
                    h["title"],
                    internal=True,
                    refuri=docname,
                    anchorname=f"#step-{h['first_step']}",
                )
                heading_p = addnodes.compact_paragraph("", "", heading_ref)
                heading_li = docutils_nodes.list_item("", heading_p)
                if children_lis:
                    heading_li += docutils_nodes.bullet_list("", *children_lis)
                replacement_lis.append(heading_li)
        else:
            replacement_lis = [
                li
                for _, li in sorted(
                    step_lis.items(),
                    key=lambda kv: steps.get(kv[0], {}).get("num", 0),
                )
            ]

        new_children = []
        inserted = False
        for child in bl.children:
            if isinstance(child, docutils_nodes.list_item) and _step_name_from_toc_li(child) is not None:
                if not inserted:
                    new_children.extend(replacement_lis)
                    inserted = True
            else:
                new_children.append(child)
        bl.children = []
        bl.extend(new_children)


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
    app.connect("doctree-read", _update_walk_through_toc, priority=600)
    app.connect("doctree-resolved", _resolve_step_xrefs)
    app.connect("builder-inited", _add_static_path)
    app.add_css_file("walk-through.css")
    app.add_js_file("walk-through.js")
    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
