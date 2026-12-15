Developer set-up
================

Project layout
--------------

- ``sphinx_walk_through/__init__.py``: Sphinx extension setup, ``:step:`` role, cross-reference resolution, and TOC sorting.
- ``sphinx_walk_through/directives.py``: ``WalkThroughDirective``, ``StepDirective``, and ``HeadingDirective``.
- ``sphinx_walk_through/nodes.py``: custom docutils nodes and HTML visitors.
- ``sphinx_walk_through/static/``: ``walk-through.js`` and ``walk-through.css``.
- ``tests/test_walk_through.py``: pytest suite.

Testing
-------

..  code-block:: bash

    make test

Building documentation
----------------------

..  code-block:: bash

    make docs
