(function () {
    var STEP_HASH_RE = /^#step-([A-Za-z0-9_-]+)$/;

    function getItemSteps(el) {
        var steps = [];
        el.classList.forEach(function (cls) {
            var m = cls.match(/^walk-through-step-([A-Za-z0-9_-]+)$/);
            if (m) {
                steps.push(m[1]);
            }
        });
        return steps;
    }

    function closeChooser() {
        var existing = document.querySelector(".walk-through-chooser");
        if (existing) {
            existing.remove();
        }
    }

    function showChooser(steps, clientX, clientY, anchorEl) {
        closeChooser();

        var menu = document.createElement("div");
        menu.className = "walk-through-chooser";
        menu.setAttribute("role", "menu");

        steps.forEach(function (stepId) {
            var link = document.createElement("a");
            link.className = "walk-through-chooser-item";
            link.setAttribute("role", "menuitem");
            link.href = "#step-" + stepId;

            var section = document.getElementById("step-" + stepId);
            var numeral = document.createElement("span");
            numeral.className = "walk-through-numeral";
            var srcNum = section ? section.querySelector(".walk-through-numeral") : null;
            numeral.textContent = srcNum ? srcNum.textContent : stepId;
            link.appendChild(numeral);

            var title = document.createElement("span");
            title.className = "walk-through-chooser-title";
            var srcTitle = section ? section.querySelector(".walk-through-title") : null;
            if (srcTitle) {
                title.innerHTML = srcTitle.innerHTML;
            } else {
                title.textContent = "Step " + stepId;
            }
            link.appendChild(title);

            link.addEventListener("click", function (ev) {
                ev.preventDefault();
                closeChooser();
                activateStepWithoutScroll(stepId, anchorEl);
            });

            menu.appendChild(link);
        });

        menu.style.visibility = "hidden";
        menu.style.left = "0px";
        menu.style.top = "0px";
        document.body.appendChild(menu);

        var rect = menu.getBoundingClientRect();
        var firstItem = menu.querySelector(".walk-through-chooser-item");
        var firstTitle = firstItem ? firstItem.querySelector(".walk-through-chooser-title") : null;
        var itemRect = firstItem ? firstItem.getBoundingClientRect() : null;
        var titleRect = firstTitle ? firstTitle.getBoundingClientRect() : null;
        var offsetX = titleRect ? (titleRect.left - rect.left) + 12 : 42;
        var offsetY = itemRect ? (itemRect.top - rect.top) + itemRect.height * 0.65 : 22;

        var targetX = clientX - offsetX;
        var targetY = clientY - offsetY;
        var maxX = window.innerWidth - rect.width - 8;
        var maxY = window.innerHeight - rect.height - 8;
        menu.style.left = Math.max(8, Math.min(targetX, maxX)) + "px";
        menu.style.top = Math.max(8, Math.min(targetY, maxY)) + "px";
        menu.style.visibility = "";
    }

    function removeConnector() {
        var existing = document.querySelector(".walk-through-connector");
        if (existing) {
            existing.remove();
        }
        document.querySelectorAll(".walk-through-floating-link").forEach(function (el) {
            el.remove();
        });
        document.querySelectorAll(".walk-through-item.has-next-link").forEach(function (el) {
            el.classList.remove("has-next-link");
        });
        document.querySelectorAll(".walk-through-step.has-prev-link").forEach(function (el) {
            el.classList.remove("has-prev-link");
        });
    }

    function drawConnector() {
        removeConnector();

        var match = window.location.hash.match(STEP_HASH_RE);
        if (!match) {
            return;
        }

        var stepName = match[1];
        var section = document.getElementById("step-" + stepName);
        if (!section) {
            return;
        }

        var navLinks = section.querySelectorAll(".walk-through-nav a");
        var prevLink = Array.prototype.find.call(navLinks, function (a) {
            return a.textContent.trim() === "Previous";
        });
        var nextLink = Array.prototype.find.call(navLinks, function (a) {
            return a.textContent.trim() === "Next";
        });

        function findTargetNumeral(link) {
            if (!link) {
                return null;
            }
            var href = link.getAttribute("href");
            if (!href || href.charAt(0) !== "#") {
                return null;
            }
            var target = document.getElementById(href.slice(1));
            return target ? target.querySelector(".walk-through-numeral") : null;
        }

        var prevNumeral = findTargetNumeral(prevLink);
        var nextNumeral = findTargetNumeral(nextLink);
        var currNumeral = typeof section.querySelector === "function"
            ? section.querySelector(".walk-through-numeral")
            : null;
        if (!prevNumeral && !nextNumeral) {
            return;
        }

        var activeItems = document.querySelectorAll(".walk-through-item.is-active-step");
        if (!activeItems.length) {
            return;
        }
        var lastActive = activeItems[activeItems.length - 1];
        if (prevLink && currNumeral) {
            section.classList.add("has-prev-link");
        }
        if (nextLink) {
            lastActive.classList.add("has-next-link");
        }

        var lastRect = lastActive.getBoundingClientRect();
        var sx = window.scrollX;
        var sy = window.scrollY;

        var svgNS = "http://www.w3.org/2000/svg";
        var svg = document.createElementNS(svgNS, "svg");
        svg.setAttribute("class", "walk-through-connector");
        svg.setAttribute("aria-hidden", "true");
        svg.style.width = document.documentElement.scrollWidth + "px";
        svg.style.height = document.documentElement.scrollHeight + "px";

        var defs = document.createElementNS(svgNS, "defs");
        var marker = document.createElementNS(svgNS, "marker");
        marker.setAttribute("id", "walk-through-arrowhead");
        marker.setAttribute("markerWidth", "7");
        marker.setAttribute("markerHeight", "7");
        marker.setAttribute("refX", "6");
        marker.setAttribute("refY", "3.5");
        marker.setAttribute("orient", "auto");
        var poly = document.createElementNS(svgNS, "polygon");
        poly.setAttribute("points", "0 0, 7 3.5, 0 7");
        marker.appendChild(poly);
        defs.appendChild(marker);
        svg.appendChild(defs);

        var prevRect = prevNumeral && currNumeral ? prevNumeral.getBoundingClientRect() : null;
        var currRect = currNumeral ? currNumeral.getBoundingClientRect() : null;
        var nextRect = nextNumeral ? nextNumeral.getBoundingClientRect() : null;

        var leftCandidates = [];
        if (prevRect && currRect) {
            leftCandidates.push(prevRect.left + sx, currRect.left + sx);
        }
        if (nextRect) {
            leftCandidates.push(lastRect.left + sx, nextRect.left + sx);
        }
        var baseGutterX = Math.min.apply(null, leftCandidates);
        var nextGutterX = Math.max(12, baseGutterX - 18);
        var prevGutterX = Math.max(4, nextGutterX - 8);

        function roundedPolyline(points, radius) {
            var parts = ["M " + points[0][0] + " " + points[0][1]];
            for (var i = 1; i < points.length - 1; i++) {
                var prev = points[i - 1];
                var curr = points[i];
                var next = points[i + 1];
                var dx1 = curr[0] - prev[0];
                var dy1 = curr[1] - prev[1];
                var len1 = Math.hypot(dx1, dy1);
                var dx2 = next[0] - curr[0];
                var dy2 = next[1] - curr[1];
                var len2 = Math.hypot(dx2, dy2);
                if (!len1 || !len2) {
                    parts.push("L " + curr[0] + " " + curr[1]);
                    continue;
                }
                var r = Math.min(radius, len1 / 2, len2 / 2);
                var enterX = curr[0] - (dx1 / len1) * r;
                var enterY = curr[1] - (dy1 / len1) * r;
                var exitX = curr[0] + (dx2 / len2) * r;
                var exitY = curr[1] + (dy2 / len2) * r;
                parts.push("L " + enterX + " " + enterY);
                parts.push("Q " + curr[0] + " " + curr[1] + " " + exitX + " " + exitY);
            }
            var last = points[points.length - 1];
            parts.push("L " + last[0] + " " + last[1]);
            return parts.join(" ");
        }

        if (prevRect && currRect) {
            var prevStartX = prevRect.left + sx - 4;
            var prevStartY = prevRect.top + sy + prevRect.height / 2;
            var prevEndX = currRect.left + sx - 4;
            var prevEndY = currRect.top + sy + currRect.height / 2;

            var prevPath = document.createElementNS(svgNS, "path");
            prevPath.setAttribute("d", roundedPolyline([
                [prevStartX, prevStartY],
                [prevGutterX, prevStartY],
                [prevGutterX, prevEndY],
                [prevEndX, prevEndY]
            ], 5));
            prevPath.setAttribute("marker-end", "url(#walk-through-arrowhead)");
            svg.appendChild(prevPath);
        }

        if (nextRect) {
            var nextStartX = currRect
                ? currRect.left + sx + currRect.width / 2
                : lastRect.left + sx + 16;
            var nextStartY = lastRect.bottom + sy;
            var nextTurnY = nextStartY + 8;
            var nextEndX = nextRect.left + sx - 4;
            var nextEndY = nextRect.top + sy + nextRect.height / 2;

            var nextPath = document.createElementNS(svgNS, "path");
            nextPath.setAttribute("d", roundedPolyline([
                [nextStartX, nextStartY],
                [nextStartX, nextTurnY],
                [nextGutterX, nextTurnY],
                [nextGutterX, nextEndY],
                [nextEndX, nextEndY]
            ], 5));
            nextPath.setAttribute("marker-end", "url(#walk-through-arrowhead)");
            svg.appendChild(nextPath);
        }

        document.body.appendChild(svg);

        var alignX = currRect ? currRect.left + sx : lastRect.left + sx;
        if (prevLink && currNumeral) {
            var prevNumRect = currRect || currNumeral.getBoundingClientRect();
            var floatingPrev = document.createElement("a");
            floatingPrev.className = "walk-through-floating-link walk-through-floating-prev";
            floatingPrev.href = prevLink.getAttribute("href");
            floatingPrev.textContent = "Previous";
            floatingPrev.style.left = alignX + "px";
            floatingPrev.style.top = (prevNumRect.top + sy - 28) + "px";
            document.body.appendChild(floatingPrev);
        }

        if (nextLink) {
            var floatingNext = document.createElement("a");
            floatingNext.className = "walk-through-floating-link walk-through-floating-next";
            floatingNext.href = nextLink.getAttribute("href");
            floatingNext.textContent = "Next";
            floatingNext.style.left = alignX + "px";
            floatingNext.style.top = (lastRect.bottom + sy + 14) + "px";
            document.body.appendChild(floatingNext);
        }
    }

    var tocObserver = null;

    function ensureCodeLinesWrapped(codeEl) {
        if (codeEl.dataset && codeEl.dataset.linesWrapped) {
            return;
        }
        var pre = typeof codeEl.querySelector === "function" ? codeEl.querySelector("pre") : null;
        if (!pre) {
            return;
        }
        var nodesList = Array.prototype.slice.call(pre.childNodes);
        if (!nodesList.length) {
            return;
        }
        var lines = [];
        var current = [];
        nodesList.forEach(function (node) {
            current.push(node);
            if (node.textContent && node.textContent.slice(-1) === "\n") {
                lines.push(current);
                current = [];
            }
        });
        if (current.length) {
            lines.push(current);
        }
        lines.forEach(function (lineNodes) {
            var span = document.createElement("span");
            span.className = "walk-through-code-line";
            lineNodes.forEach(function (n) {
                span.appendChild(n);
            });
            pre.appendChild(span);
        });
        if (codeEl.dataset) {
            codeEl.dataset.linesWrapped = "1";
        }
    }

    function collectLineRanges(codeEl, kind, stepName) {
        var prefix = "walk-through-" + kind + "-";
        var stepPrefix = stepName ? prefix + stepName + "-" : null;
        var hasAny = false;
        var ranges = [];
        codeEl.classList.forEach(function (cls) {
            if (cls.indexOf(prefix) === 0) {
                hasAny = true;
                if (stepPrefix && cls.indexOf(stepPrefix) === 0) {
                    var parts = cls.slice(stepPrefix.length).split("-");
                    if (parts.length === 2) {
                        ranges.push([parseInt(parts[0], 10), parseInt(parts[1], 10)]);
                    }
                }
            }
        });
        return { hasAny: hasAny, ranges: ranges };
    }

    function applyHiddenLines(codeEl, stepName) {
        var hideInfo = collectLineRanges(codeEl, "hide", stepName);
        var dimInfo = collectLineRanges(codeEl, "dim", stepName);
        if (!hideInfo.hasAny && !dimInfo.hasAny) {
            return;
        }

        ensureCodeLinesWrapped(codeEl);
        codeEl.querySelectorAll(".walk-through-ellipsis").forEach(function (el) {
            el.remove();
        });

        var hiddenSet = {};
        hideInfo.ranges.forEach(function (r) {
            for (var i = r[0]; i <= r[1]; i++) {
                hiddenSet[i] = true;
            }
        });
        var dimSet = {};
        dimInfo.ranges.forEach(function (r) {
            for (var i = r[0]; i <= r[1]; i++) {
                dimSet[i] = true;
            }
        });

        var lineEls = codeEl.querySelectorAll(".walk-through-code-line");
        var inHiddenRun = false;
        lineEls.forEach(function (lineEl, idx) {
            if (dimSet[idx]) {
                lineEl.classList.add("is-dimmed-line");
            } else {
                lineEl.classList.remove("is-dimmed-line");
            }

            if (hiddenSet[idx]) {
                lineEl.classList.add("is-hidden-line");
                if (!inHiddenRun) {
                    var dots = document.createElement("span");
                    dots.className = "walk-through-ellipsis";
                    dots.textContent = "…";
                    lineEl.parentNode.insertBefore(dots, lineEl);
                    inHiddenRun = true;
                }
            } else {
                lineEl.classList.remove("is-hidden-line");
                inHiddenRun = false;
            }
        });
    }

    function updateTocHighlight(stepName) {
        var tocTree = document.querySelector(".toc-tree");
        if (!tocTree) {
            return;
        }
        var tocLinks = tocTree.querySelectorAll("li");
        if (!tocLinks.length) {
            return;
        }
        if (tocObserver) {
            tocObserver.disconnect();
        }
        tocLinks.forEach(function (li) {
            li.classList.remove("scroll-current");
        });
        if (stepName) {
            var activeLinks = tocTree.querySelectorAll('a[href="#step-' + stepName + '"]');
            var activeLink = activeLinks.length ? activeLinks[activeLinks.length - 1] : null;
            if (activeLink) {
                var activeLi = activeLink.closest("li");
                if (activeLi) {
                    activeLi.classList.add("scroll-current");
                }
            }
            if (!tocObserver && typeof MutationObserver !== "undefined") {
                tocObserver = new MutationObserver(function () {
                    var match = window.location.hash.match(STEP_HASH_RE);
                    if (match) {
                        updateTocHighlight(match[1]);
                    }
                });
            }
            if (tocObserver) {
                tocObserver.observe(tocTree, {
                    attributes: true,
                    attributeFilter: ["class"],
                    subtree: true,
                });
            }
        }
    }

    function activateStepWithoutScroll(stepName, anchorEl) {
        var targetEl =
            (anchorEl && typeof anchorEl.querySelector === "function" && anchorEl.querySelector(".linenos")) ||
            anchorEl;
        var beforeTop = targetEl ? targetEl.getBoundingClientRect().top : null;
        history.pushState(null, "", "#step-" + stepName);
        updateWalkThroughStep(true);
        if (targetEl && beforeTop !== null && typeof window.scrollBy === "function") {
            var afterTop = targetEl.getBoundingClientRect().top;
            var delta = afterTop - beforeTop;
            if (delta !== 0) {
                window.scrollBy({ top: delta, left: 0, behavior: "instant" });
            }
        }
    }

    function updateWalkThroughStep(skipScroll) {
        var match = window.location.hash.match(STEP_HASH_RE);
        var items = document.querySelectorAll(".walk-through-item");
        if (!items.length) {
            removeConnector();
            return;
        }

        if (!match) {
            items.forEach(function (el) {
                el.classList.remove("is-dimmed", "is-active-step");
                el.querySelectorAll(".hll").forEach(function (hll) {
                    hll.classList.remove("is-hl-active");
                });
                if (el.classList.contains("walk-through-code")) {
                    applyHiddenLines(el, null);
                }
            });
            removeConnector();
            updateTocHighlight(null);
            return;
        }

        var stepName = match[1];
        var stepClass = "walk-through-step-" + stepName;
        var hlPrefix = "walk-through-hl-" + stepName + "-";
        items.forEach(function (el) {
            if (el.classList.contains(stepClass)) {
                el.classList.add("is-active-step");
                el.classList.remove("is-dimmed");
                if (el.classList.contains("walk-through-code")) {
                    var activeHls = {};
                    el.classList.forEach(function (cls) {
                        if (cls.indexOf(hlPrefix) === 0) {
                            activeHls[cls.slice(hlPrefix.length)] = true;
                        }
                    });
                    el.querySelectorAll(".hll").forEach(function (hll, idx) {
                        if (activeHls[String(idx)]) {
                            hll.classList.add("is-hl-active");
                        } else {
                            hll.classList.remove("is-hl-active");
                        }
                    });
                    applyHiddenLines(el, stepName);
                }
            } else {
                el.classList.remove("is-active-step");
                el.classList.add("is-dimmed");
                el.querySelectorAll(".hll").forEach(function (hll) {
                    hll.classList.remove("is-hl-active");
                });
                if (el.classList.contains("walk-through-code")) {
                    applyHiddenLines(el, null);
                }
            }
        });

        updateTocHighlight(stepName);

        if (!skipScroll) {
            var target = document.getElementById("step-" + stepName);
            if (target) {
                target.scrollIntoView({ block: "start" });
            }
        }

        window.requestAnimationFrame(function () {
            drawConnector();
            updateTocHighlight(stepName);
        });
    }

    function exitWalkThrough() {
        if (window.location.hash.match(STEP_HASH_RE)) {
            try {
                history.pushState(null, "", window.location.pathname + window.location.search);
            } catch (e) {
                window.location.hash = "";
            }
        }
        updateWalkThroughStep();
    }

    document.addEventListener("click", function (event) {
        if (!document.querySelector(".walk-through-item")) {
            return;
        }
        if (event.target.closest(".walk-through-chooser")) {
            return;
        }
        closeChooser();

        if (event.target.closest("a, button, input, select, textarea")) {
            return;
        }
        var selection = window.getSelection();
        if (selection && selection.toString().length > 0) {
            return;
        }

        var item = event.target.closest(".walk-through-item");
        if (item) {
            var steps = getItemSteps(item);
            var currentMatch = window.location.hash.match(STEP_HASH_RE);
            var currentStep = currentMatch ? currentMatch[1] : null;
            var targetSteps = currentStep
                ? steps.filter(function (s) {
                      return s !== currentStep;
                  })
                : steps;

            if (steps.length > 0) {
                if (targetSteps.length === 0) {
                    return;
                }
                if (targetSteps.length === 1) {
                    if (item.classList.contains("walk-through-code")) {
                        activateStepWithoutScroll(targetSteps[0], item);
                    } else {
                        window.location.hash = "#step-" + targetSteps[0];
                    }
                    return;
                }
                showChooser(targetSteps, event.clientX, event.clientY, item);
                return;
            }
        }

        exitWalkThrough();
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            closeChooser();
        }
    });

    document.addEventListener("DOMContentLoaded", updateWalkThroughStep);
    window.addEventListener("hashchange", function () {
        closeChooser();
        updateWalkThroughStep();
    });
    window.addEventListener("popstate", function () {
        closeChooser();
        updateWalkThroughStep();
    });
    window.addEventListener("resize", drawConnector);
})();
