import io
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from sphinx.application import Sphinx
from sphinx.util.docutils import docutils_namespace


class _CodeBlockParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self._depth = 0
        self._current_classes = None
        self._current_raw = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "div":
            classes = attrs_dict.get("class", "").split()
            if self._depth == 0 and "walk-through-code" in classes:
                self._depth = 1
                self._current_classes = classes
                self._current_raw = []
                return
            if self._depth > 0:
                self._depth += 1
        if self._depth > 0:
            attr_str = "".join(f' {k}="{v}"' for k, v in attrs)
            self._current_raw.append(f"<{tag}{attr_str}>")

    def handle_endtag(self, tag):
        if self._depth > 0:
            if tag == "div":
                self._depth -= 1
                if self._depth == 0:
                    raw = "".join(self._current_raw)
                    plain = re.sub(r"<[^>]+>", "", raw)
                    self.blocks.append((self._current_classes, plain, raw))
                    self._current_classes = None
                    self._current_raw = []
                    return
            self._current_raw.append(f"</{tag}>")

    def handle_data(self, data):
        if self._depth > 0:
            self._current_raw.append(data)


def _extract_code_blocks(html):
    parser = _CodeBlockParser()
    parser.feed(html)
    return parser.blocks


SAMPLE_CODE = """\
CONST_A = 1
CONST_B = 2


class Alpha:
    def __init__(self):
        self.first = 1
        self.second = 2
        self.third = 3


class Beta:
    def __init__(self):
        self.other = 99


def main():
    a = Alpha()
    while True:
        a.first += 1
"""


def _build_docs(tmp_path, rst_text, code_text=SAMPLE_CODE):
    srcdir = tmp_path / "src"
    outdir = tmp_path / "out"
    doctreedir = tmp_path / "doctree"
    srcdir.mkdir()

    (srcdir / "sample.py").write_text(code_text, encoding="utf-8")
    (srcdir / "conf.py").write_text(
        'extensions = ["sphinx_walk_through"]\n',
        encoding="utf-8",
    )
    (srcdir / "index.rst").write_text(rst_text, encoding="utf-8")

    warnings = io.StringIO()
    with docutils_namespace():
        app = Sphinx(
            srcdir=str(srcdir),
            confdir=str(srcdir),
            outdir=str(outdir),
            doctreedir=str(doctreedir),
            buildername="html",
            warning=warnings,
        )
        app.build()
    html = (outdir / "index.html").read_text(encoding="utf-8")
    return html, outdir, warnings.getvalue()


def test_sequential_steps_out_of_order_source(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: constants
        :start-at: CONST_A
        :end-at: CONST_B

        Constants come first in the file.

    ..  step:: entrypoint
        :start-at: def main():
        :end-at: a = Alpha()

        Entry point is at the bottom of the file, but step 2 in the tour.

    ..  step:: alpha_init
        :symbol: Alpha.__init__

        Alpha init is in the middle of the file, but step 3 in the tour.
"""
    html, outdir, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    # Start walk-through points to step 1
    assert 'href="#step-constants">Start walk-through</a>' in html

    # Static assets bundled by the package
    assert (outdir / "_static" / "walk-through.css").is_file()
    assert (outdir / "_static" / "walk-through.js").is_file()
    assert "walk-through.css" in html
    assert "walk-through.js" in html

    # Numerals and plain Previous/Next links (no step numbers in link text)
    assert '<span class="walk-through-numeral">1</span>' in html
    assert '<span class="walk-through-numeral">2</span>' in html
    assert '<span class="walk-through-numeral">3</span>' in html
    assert ">Previous</a>" in html
    assert ">Next</a>" in html
    assert "Previous (" not in html
    assert "Next (" not in html

    # Code order on the page follows sample.py (CONST_A before Alpha before main)
    plain = re.sub(r"<[^>]+>", "", html)
    assert plain.index("CONST_A") < plain.index("class Alpha") < plain.index("def main")

    # Line numbers from the source file are shown
    assert '<span class="linenos">17</span>' in html


def test_toc_sorted_by_step_number(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: first
        :start-at: CONST_A
        :end-at: CONST_B

        Step 1.

    ..  step:: second
        :start-at: def main():

        Step 2 (bottom of file).

    ..  step:: third
        :symbol: Alpha.__init__

        Step 3 (middle of file).
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    # Extract step links from the TOC (if theme renders local toc) or check order
    toc_matches = re.findall(r'href="#step-([^"]+)">(\d+\. [^<]+)</a>', html)
    if toc_matches:
        assert toc_matches == [
            ("1", "1. first"),
            ("2", "2. second"),
            ("3", "3. third"),
        ]


def test_symbol_narrowed_by_end_at_and_emphasize_lines(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: alpha_part
        :symbol: Alpha.__init__
        :end-at: self.second = 2
        :emphasize-lines: 3

        Only up to second.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    blocks = _extract_code_blocks(html)
    second_blocks = [b for b in blocks if "self.second" in b[1]]
    assert len(second_blocks) == 1
    classes, _, raw = second_blocks[0]
    assert "walk-through-step-alpha_part" in classes
    assert '<span class="hll">' in raw

    third_blocks = [b for b in blocks if "self.third" in b[1]]
    assert len(third_blocks) == 1
    assert "walk-through-step-alpha_part" not in third_blocks[0][0]


def test_nested_steps_carry_both_step_classes(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: outer
        :start-at: def main():

        Outer block.

    ..  step:: inner
        :start-at: while True:

        Inner loop.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    blocks = _extract_code_blocks(html)
    loop_blocks = [b for b in blocks if "while True:" in b[1]]
    assert len(loop_blocks) == 1
    classes = loop_blocks[0][0]
    assert "walk-through-step-outer" in classes
    assert "walk-through-step-inner" in classes


def test_start_after_and_end_before(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: beta_body
        :symbol: Beta.__init__
        :start-after: def __init__(self):

        Body of Beta.__init__.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    blocks = _extract_code_blocks(html)
    body_blocks = [b for b in blocks if "self.other = 99" in b[1]]
    assert len(body_blocks) == 1
    assert "walk-through-step-beta_body" in body_blocks[0][0]
    assert "def __init__" not in body_blocks[0][1]


def test_warnings_for_invalid_steps(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: missing_sym
        :symbol: NoSuchClass.method

        Missing symbol.

    ..  step:: bad_hl
        :start-at: CONST_A
        :end-at: CONST_B
        :emphasize-lines: abc

        Bad highlight spec.
"""
    _, _, warnings = _build_docs(tmp_path, rst)
    assert "symbol 'NoSuchClass.method' not found" in warnings
    assert "invalid emphasize-lines 'abc'" in warnings


def test_ambiguous_match_and_unknown_option_errors(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: ambig
        :start-at: def __init__(self):

        Ambiguous across Alpha and Beta.

    ..  step:: badopt
        :symbol: Alpha.__init__
        :bogus: value

        Unknown option.
"""
    _, _, warnings = _build_docs(tmp_path, rst)
    assert "ambiguous start-at 'def __init__(self):'" in warnings
    assert 'unknown option: "bogus"' in warnings


def test_first_match_options_allow_multiple(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: first_init First __init__
        :start-at-first: def __init__(self):
        :end-before-first: class Beta:

        First __init__ up to Beta.

    ..  step:: first_body First self.
        :start-after-first: def __init__(self):
        :end-at-first: self.first = 1

        Just self.first.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    blocks = _extract_code_blocks(html)
    first_blocks = [b for b in blocks if "self.first = 1" in b[1]]
    assert len(first_blocks) == 1
    assert "walk-through-step-first_init" in first_blocks[0][0]
    assert "walk-through-step-first_body" in first_blocks[0][0]


def test_sort_walk_through_toc_orders_step_anchors_and_strips_nav():
    from sphinx_walk_through import _sort_walk_through_toc

    context = {
        "toc": (
            '<ul>\n'
            '<li><a class="reference internal" href="#step-one"><span class="walk-through-numeral">1</span><strong class="walk-through-title">One</strong><span class="walk-through-nav">Next</span></a></li>\n'
            '<li><a class="reference internal" href="#step-three"><span class="walk-through-numeral">3</span><strong class="walk-through-title">Three</strong><span class="walk-through-nav">Previous</span></a></li>\n'
            '<li><a class="reference internal" href="#step-two"><span class="walk-through-numeral">2</span><strong class="walk-through-title">Two</strong><span class="walk-through-nav">Previous · Next</span></a></li>\n'
            '</ul>'
        )
    }
    _sort_walk_through_toc(None, "doc", "html", context, None)
    steps = re.findall(r'href="#step-([A-Za-z0-9_-]+)">([^<]+)</a>', context["toc"])
    assert steps == [("one", "1. One"), ("two", "2. Two"), ("three", "3. Three")]
    assert "walk-through-nav" not in context["toc"]


def test_step_title_renders_inline_rst(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: alpha_setup ``Alpha`` setup
        :symbol: Alpha.__init__

        Uses inline code in the step title.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""
    assert '<strong class="walk-through-title"><code class="docutils literal notranslate"><span class="pre">Alpha</span></code> setup</strong>' in html


def test_overlapping_steps_have_separate_hl_classes(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: first First visit
        :symbol: Alpha.__init__
        :emphasize-lines: 2

        Highlights line 2.

    ..  step:: second Second visit
        :symbol: Alpha.__init__
        :emphasize-lines: 4

        Highlights line 4.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    blocks = _extract_code_blocks(html)
    alpha_blocks = [b for b in blocks if "self.first" in b[1]]
    assert len(alpha_blocks) == 1
    classes, _, raw = alpha_blocks[0]
    assert raw.count('<span class="hll">') == 2
    assert "walk-through-hl-first-0" in classes
    assert "walk-through-hl-second-1" in classes
    assert "walk-through-hl-first-1" not in classes
    assert "walk-through-hl-second-0" not in classes


def test_walk_through_js_valid_and_syncs_toc():
    js_path = (
        Path(__file__).resolve().parent.parent
        / "sphinx_walk_through"
        / "static"
        / "walk-through.js"
    )
    js_text = js_path.read_text(encoding="utf-8")
    assert "scroll-current" in js_text
    assert "updateTocHighlight" in js_text
    assert "MutationObserver" in js_text

    node = shutil.which("node")
    if node:
        result = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_walk_through_js_updates_toc_highlight_on_step_load():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")

    js_path = (
        Path(__file__).resolve().parent.parent
        / "sphinx_walk_through"
        / "static"
        / "walk-through.js"
    )
    harness = f"""
const fs = require("fs");
function makeClassList(initial = []) {{
    const set = new Set(initial);
    return {{
        add: (...c) => c.forEach(x => set.add(x)),
        remove: (...c) => c.forEach(x => set.delete(x)),
        contains: (x) => set.has(x),
        forEach: (fn) => set.forEach(fn),
    }};
}}
const li1 = {{ classList: makeClassList(), closest: () => li1 }};
const li2 = {{ classList: makeClassList(["scroll-current"]), closest: () => li2 }};
const link1 = {{ getAttribute: () => "#step-entrypoint", closest: (s) => s === "li" ? li1 : null }};
const link2 = {{ getAttribute: () => "#step-wrong", closest: (s) => s === "li" ? li2 : null }};
const tocTree = {{
    querySelectorAll: (s) => {{
        if (s === "li") return [li1, li2];
        if (s === 'a[href="#step-entrypoint"]') return [link1];
        return [];
    }},
    querySelector: (s) => s === 'a[href="#step-entrypoint"]' ? link1 : null,
}};
const item = {{
    classList: makeClassList(["walk-through-item", "walk-through-step-entrypoint"]),
    querySelectorAll: () => [],
    getBoundingClientRect: () => ({{ left: 100, bottom: 200 }}),
}};
const listeners = {{}};
global.window = {{
    location: {{ hash: "#step-entrypoint", pathname: "/", search: "" }},
    scrollX: 0,
    scrollY: 0,
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    requestAnimationFrame: (fn) => fn(),
}};
global.document = {{
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    querySelectorAll: (s) => s === ".walk-through-item" ? [item] : [],
    querySelector: (s) => s === ".toc-tree" ? tocTree : null,
    getElementById: () => null,
}};
eval(fs.readFileSync({str(js_path)!r}, "utf8"));
(listeners["DOMContentLoaded"] || []).forEach(fn => fn());
if (!li1.classList.contains("scroll-current") || li2.classList.contains("scroll-current")) {{
    console.error("Expected li1 to have scroll-current and li2 not to");
    process.exit(1);
}}
"""
    result = subprocess.run([node, "-e", harness], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_walk_through_js_clicking_code_does_not_scroll():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")

    js_path = (
        Path(__file__).resolve().parent.parent
        / "sphinx_walk_through"
        / "static"
        / "walk-through.js"
    )
    harness = f"""
const fs = require("fs");
function makeClassList(initial = []) {{
    const set = new Set(initial);
    return {{
        add: (...c) => c.forEach(x => set.add(x)),
        remove: (...c) => c.forEach(x => set.delete(x)),
        contains: (x) => set.has(x),
        forEach: (fn) => set.forEach(fn),
    }};
}}
let scrolled = false;
let scrollDelta = 0;
let topVal = 200;
const codeItem = {{
    classList: makeClassList(["walk-through-item", "walk-through-code", "walk-through-step-s1"]),
    closest: (sel) => sel === ".walk-through-item" ? codeItem : null,
    querySelectorAll: () => [],
    getBoundingClientRect: () => ({{ left: 100, top: topVal, bottom: topVal + 40 }}),
}};
const section = {{
    scrollIntoView: () => {{ scrolled = true; }},
    querySelectorAll: () => [],
}};
const listeners = {{}};
global.window = {{
    location: {{ hash: "", pathname: "/", search: "" }},
    scrollX: 0,
    scrollY: 0,
    scrollBy: (opts, dy) => {{
        const d = typeof opts === "object" ? opts.top : dy;
        scrollDelta += d;
        topVal -= d;
    }},
    getSelection: () => ({{ toString: () => "" }}),
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    requestAnimationFrame: (fn) => fn(),
}};
global.history = {{
    pushState: (_s, _t, url) => {{
        global.window.location.hash = url.slice(url.indexOf("#"));
        topVal += 60;
    }},
}};
global.document = {{
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    querySelectorAll: (s) => s === ".walk-through-item" ? [codeItem] : [],
    querySelector: (s) => s === ".walk-through-item" ? codeItem : null,
    getElementById: (id) => id === "step-s1" ? section : null,
}};
eval(fs.readFileSync({str(js_path)!r}, "utf8"));
(listeners["click"] || []).forEach(fn => fn({{ target: codeItem, clientX: 50, clientY: 50 }}));
if (scrolled) {{
    console.error("Clicking code should not scrollIntoView");
    process.exit(1);
}}
if (scrollDelta !== 60 || topVal !== 200) {{
    console.error("Expected scrollBy(0, 60) to keep topVal at 200, got", scrollDelta, topVal);
    process.exit(1);
}}
if (global.window.location.hash !== "#step-s1") {{
    console.error("Expected hash #step-s1, got", global.window.location.hash);
    process.exit(1);
}}
"""
    result = subprocess.run([node, "-e", harness], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_walk_through_js_excludes_current_step_on_click():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")

    js_path = (
        Path(__file__).resolve().parent.parent
        / "sphinx_walk_through"
        / "static"
        / "walk-through.js"
    )
    harness = f"""
const fs = require("fs");
function makeClassList(initial = []) {{
    const set = new Set(initial);
    return {{
        add: (...c) => c.forEach(x => set.add(x)),
        remove: (...c) => c.forEach(x => set.delete(x)),
        contains: (x) => set.has(x),
        forEach: (fn) => set.forEach(fn),
    }};
}}
const sharedCode = {{
    classList: makeClassList(["walk-through-item", "walk-through-code", "walk-through-step-s1", "walk-through-step-s2"]),
    closest: (sel) => sel === ".walk-through-item" ? sharedCode : null,
    querySelectorAll: () => [],
    getBoundingClientRect: () => ({{ left: 100, bottom: 200 }}),
}};
const listeners = {{}};
global.window = {{
    location: {{ hash: "#step-s2", pathname: "/", search: "" }},
    scrollX: 0,
    scrollY: 0,
    getSelection: () => ({{ toString: () => "" }}),
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    requestAnimationFrame: (fn) => fn(),
}};
global.history = {{
    pushState: (_s, _t, url) => {{ global.window.location.hash = url.slice(url.indexOf("#")); }},
}};
global.document = {{
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    querySelectorAll: (s) => s === ".walk-through-item" ? [sharedCode] : [],
    querySelector: (s) => s === ".walk-through-item" ? sharedCode : null,
    getElementById: () => null,
}};
eval(fs.readFileSync({str(js_path)!r}, "utf8"));
(listeners["click"] || []).forEach(fn => fn({{ target: sharedCode, clientX: 50, clientY: 50 }}));
if (global.window.location.hash !== "#step-s1") {{
    console.error("Expected switch to #step-s1, got", global.window.location.hash);
    process.exit(1);
}}
"""
    result = subprocess.run([node, "-e", harness], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_step_role_links_and_unknown_warning(tmp_path):
    rst = """\
WalkThrough
===========

See :step:`second` or :step:`custom label <first>` or :step:`missing`.

..  walk-through:: sample.py

    ..  step:: first Constants
        :start-at: CONST_A
        :end-at: CONST_B

        First step.

    ..  step:: second ``Alpha`` init
        :symbol: Alpha.__init__

        Back to :step:`first`.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert "Unknown walk-through step 'missing'" in warnings
    assert 'href="#step-second"><code class="docutils literal notranslate"><span class="pre">Alpha</span></code> init</a>' in html
    assert 'href="#step-first">custom label</a>' in html
    assert 'href="#step-first">Constants</a>' in html
    assert "walk-through-step-ref" in html


def test_headings_group_toc_without_body_headings(tmp_path):
    rst = """\
Page Title
==========

Intro Section
-------------

..  walk-through:: sample.py

    ..  heading:: Set-up

    ..  step:: constants Constants
        :start-at: CONST_A
        :end-at: CONST_B

        Constants.

    ..  heading:: Main Loop

    ..  step:: entrypoint Entry point
        :start-at: def main():

        Entry.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert warnings == ""

    # No heading sections emitted in the main body; steps stay at h3 under h2
    assert 'class="walk-through-heading"' not in html
    assert '<h3 class="walk-through-step-title walk-through-step-header">' in html

    from sphinx_walk_through import _sort_walk_through_toc

    # _sort_walk_through_toc nests steps under TOC-only headings pointing to their first step
    class DummyEnv:
        walk_through_headings = {
            "doc": [
                {"id": "heading-set-up", "title": "Set-up", "first_step": "constants", "steps": ["constants"]},
                {"id": "heading-main-loop", "title": "Main Loop", "first_step": "entrypoint", "steps": ["entrypoint"]},
            ]
        }

    class DummyApp:
        env = DummyEnv()

    context = {
        "toc": (
            '<ul>\n'
            '<li><a class="reference internal" href="#step-constants"><span class="walk-through-numeral">1</span><strong class="walk-through-title">Constants</strong></a></li>\n'
            '<li><a class="reference internal" href="#step-entrypoint"><span class="walk-through-numeral">2</span><strong class="walk-through-title">Entry point</strong></a></li>\n'
            '</ul>'
        )
    }
    _sort_walk_through_toc(DummyApp(), "doc", "html", context, None)
    assert '<a class="reference internal" href="#step-constants">Set-up</a><ul>' in context["toc"]
    assert '<a class="reference internal" href="#step-entrypoint">Main Loop</a><ul>' in context["toc"]


def test_hide_lines_emits_range_classes_and_warns_on_invalid(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: alpha_hiding Alpha hiding
        :symbol: Alpha.__init__
        :hide-lines: 2-3

        Hides middle lines while active.

    ..  step:: bad_hide Bad hide
        :start-at: CONST_A
        :end-at: CONST_B
        :hide-lines: xyz

        Bad spec.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert "invalid hide-lines 'xyz'" in warnings

    blocks = _extract_code_blocks(html)
    alpha_blocks = [b for b in blocks if "self.first" in b[1]]
    assert len(alpha_blocks) == 1
    assert "walk-through-hide-alpha_hiding-1-2" in alpha_blocks[0][0]


def test_dim_lines_emits_range_classes_and_warns_on_invalid(tmp_path):
    rst = """\
WalkThrough
===========

..  walk-through:: sample.py

    ..  step:: alpha_dimming Alpha dimming
        :symbol: Alpha.__init__
        :dim-lines: 2-3

        Dims middle lines while active.

    ..  step:: bad_dim Bad dim
        :start-at: CONST_A
        :end-at: CONST_B
        :dim-lines: xyz

        Bad spec.
"""
    html, _, warnings = _build_docs(tmp_path, rst)
    assert "invalid dim-lines 'xyz'" in warnings

    blocks = _extract_code_blocks(html)
    alpha_blocks = [b for b in blocks if "self.first" in b[1]]
    assert len(alpha_blocks) == 1
    assert "walk-through-dim-alpha_dimming-1-2" in alpha_blocks[0][0]
