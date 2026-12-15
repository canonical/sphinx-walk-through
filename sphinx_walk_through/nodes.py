"""Custom docutils nodes for ``sphinx-walk-through``."""

from docutils import nodes


class step_xref(nodes.Inline, nodes.Element):
    """Pending cross-reference to a walk-through step."""


class walk_through_step_section(nodes.section):
    """Section for a walk-through step, optionally rendered one heading level deeper."""


class walk_through_step_spec(nodes.Element):
    """Intermediate node produced by ``.. step::`` inside ``.. walk-through::``."""


class walk_through_heading_spec(nodes.Element):
    """Intermediate node produced by ``.. heading::`` inside ``.. walk-through::``."""


def _visit_step_section(translator, node):
    if node.get("sublevel"):
        translator.section_level += 1
    translator.visit_section(node)


def _depart_step_section(translator, node):
    translator.depart_section(node)
    if node.get("sublevel"):
        translator.section_level -= 1
