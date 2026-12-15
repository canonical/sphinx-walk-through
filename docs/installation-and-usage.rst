Installation and usage
======================

Installation
------------

Install the package (for example in editable mode from a local checkout):

..  code-block:: bash

    pip install -e /path/to/sphinx-walk-through

Enable the extension in your Sphinx ``conf.py``:

..  code-block:: python

    extensions = ["sphinx_walk_through"]

Writing a walk-through
----------------------

Use the ``.. walk-through::`` directive with a path to a Python source file (resolved relative to the documentation source directory, like ``literalinclude``):

..  code-block:: rst

    ..  walk-through:: example.py

        ..  heading:: Setup

        ..  step:: config Reading configuration
            :start-at: CONFIG =
            :end-at: }
            :emphasize-lines: 2

            Loads the default configuration dictionary.

        ..  step:: run_main Entry point
            :symbol: main
            :hide-lines: 1

            Runs the main loop.

Cross-referencing steps
-----------------------

Link to any step in the project using the ``:step:`` role:

- ``:step:`config`` renders a link using the step's title.
- ``:step:`the config step <config>`` renders a link with custom label text.
