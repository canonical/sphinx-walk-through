"""Documentation configuration for sphinx-walk-through."""

project = "Sphinx walk-through"
author = "Daniele Procida"

extensions = ["sphinx_walk_through"]

html_theme = "ulwazi"
html_title = f"{project} documentation"

exclude_patterns = ["_build", ".venv", "Thumbs.db", ".DS_Store"]
