# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_intro.py
# Description: Intro splash (D-055): projection, SVG contents (15 hubs,
#              22 corridors, 14 MST glow paths, every point inside the
#              viewBox), CSS timeline + reduced motion, no <script>, no
#              blank lines; AppTest: first run shows the overlay, the
#              rerun does not, ?intro=off never does, Replay brings it back.
# Group members: Feevol Into
# ==============================================================
"""Tests for the intro splash (ui/intro.py).

IntroBuilderTests checks the pure builders on the real network: the
projection, the SVG contents (15 hubs, 22 corridors, 14 MST glow paths,
every point inside the viewBox), the CSS timeline and reduced-motion
rule, and that the HTML has no <script> and no blank lines.
IntroAppTests runs streamlit_app.py under AppTest: the first run shows
the overlay, a rerun does not, ?intro=off never does, and Replay intro
brings it back. Skipped without Streamlit (use .venv/bin/python).
"""

import importlib.util
import os
import re
import unittest

HAS_STREAMLIT = (importlib.util.find_spec("streamlit") is not None
                 and importlib.util.find_spec("streamlit_folium") is not None)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
APP_FILE = os.path.join(PROJECT_ROOT, "streamlit_app.py")
TIMEOUT_SECONDS = 60
OVERLAY_MARKER = 'class="pv-intro"'


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
def svg_points(svg):
    """Every (x, y) in circle centres and path data."""
    points = [(float(x), float(y))
              for x, y in re.findall(r'cx="([-\d.]+)" cy="([-\d.]+)"', svg)]
    for data in re.findall(r' d="([^"]+)"', svg):
        for x, y in re.findall(r"([-\d.]+) ([-\d.]+)", data):
            points.append((float(x), float(y)))
    return points


def html_bodies(app):
    """Bodies of st.html elements and markdown in an AppTest run."""
    bodies = [str(element.value) for element in app.markdown]
    for node in app.get("html"):
        proto = getattr(node, "proto", None)
        bodies.append(str(getattr(proto, "body", "")))
    return "\n".join(bodies)


# --------------------------------------------------------------
# SECTION: Pure builder tests
# --------------------------------------------------------------
@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class IntroBuilderTests(unittest.TestCase):
    """The pure SVG/CSS/HTML builders of ui/intro.py."""

    @classmethod
    def setUpClass(cls):
        from src.data_loader import load_outline
        from src.network import build_network
        from ui import intro
        cls.intro = intro
        cls.network = build_network(DATA_DIR)
        cls.rings = load_outline(os.path.join(DATA_DIR, "mindanao_outline.json"))
        cls.svg = intro.build_intro_svg(cls.network, cls.rings)
        cls.html = intro.intro_html(cls.network, cls.rings)

    def test_project_corners_and_centre(self):
        bbox = (5.0, 122.0, 10.0, 127.0)
        x0, y0 = self.intro.project(10.0, 122.0, bbox, 1000, 800, 40)
        x1, y1 = self.intro.project(5.0, 127.0, bbox, 1000, 800, 40)
        self.assertAlmostEqual(y0, 40.0, places=6)       # height is the tight axis
        self.assertAlmostEqual(y1, 760.0, places=6)
        self.assertAlmostEqual((x0 + x1) / 2, 500.0, places=6)
        self.assertLess(x1 - x0, 720.0)                  # x squeezed by cos(mid-lat)

    def test_fifteen_hub_circles(self):
        self.assertEqual(self.svg.count("<circle"), 15)
        self.assertEqual(self.svg.count('class="pv-i-hub"'), len(self.network.nodes))

    def test_twenty_two_corridor_paths(self):
        self.assertEqual(self.svg.count('class="pv-i-corridor"'), 22)

    def test_fourteen_mst_glow_paths(self):
        self.assertEqual(self.svg.count('class="pv-i-mst"'), 14)

    def test_outline_rings_drawn(self):
        self.assertEqual(self.svg.count('class="pv-i-outline"'), len(self.rings))
        self.assertGreater(len(self.rings), 0)

    def test_corridors_at_most_forty_points(self):
        for data in re.findall(r'class="pv-i-corridor" pathLength="1" d="([^"]+)"', self.svg):
            self.assertLessEqual(data.count(" L") + 1, 40)

    def test_all_points_inside_viewbox(self):
        self.assertIn('viewBox="0 0 1000 800"', self.svg)
        points = svg_points(self.svg)
        self.assertGreater(len(points), 100)
        for x, y in points:
            self.assertTrue(0 <= x <= 1000 and 0 <= y <= 800, (x, y))

    def test_hubs_pop_suppliers_first_with_stagger(self):
        delays = [float(d) for d in
                  re.findall(r'class="pv-i-hub"[^>]*animation-delay:([\d.]+)s', self.svg)]
        self.assertEqual(delays, sorted(delays))
        self.assertAlmostEqual(delays[0], 1.3)
        first_fill = re.search(r'class="pv-i-hub"[^>]*fill="(#[0-9A-F]+)"', self.svg).group(1)
        self.assertEqual(first_fill, "#7FB08F")         # a supplier

    def test_corridor_delays_in_window(self):
        delays = [float(d) for d in
                  re.findall(r'class="pv-i-corridor"[^>]*animation-delay:([\d.]+)s', self.svg)]
        self.assertEqual(len(delays), 22)
        self.assertGreaterEqual(min(delays), 2.2)
        self.assertLessEqual(max(delays) + self.intro.CORRIDOR_DRAW, 3.8 + 1e-9)

    def test_empty_outline_skips_outline_step(self):
        svg = self.intro.build_intro_svg(self.network, [])
        self.assertNotIn('class="pv-i-outline"', svg)
        self.assertEqual(svg.count("<circle"), 15)

    def test_css_has_reduced_motion_and_fadeout(self):
        css = self.intro.intro_css()
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)
        self.assertIn("@keyframes pv-i-fadeout", css)
        self.assertIn("visibility: hidden", css)
        self.assertIn("pointer-events: none", css)
        self.assertIn("#pv-skip:checked ~ .pv-intro", css)

    def test_no_script_no_blank_lines_small(self):
        self.assertNotIn("<script", self.html.lower())
        self.assertNotIn("<iframe", self.html.lower())
        for line in self.html.splitlines():
            self.assertTrue(line.strip(), "blank line in intro HTML")
        self.assertLess(len(self.svg.encode("utf-8")), 150 * 1024)

    def test_wordmark_and_subtitle(self):
        self.assertIn("ProVision", self.html)
        self.assertIn('<span class="pv-i-ver">2.0</span>', self.html)
        self.assertIn("Mindanao Construction Supply Network Mapping System", self.html)


# --------------------------------------------------------------
# SECTION: AppTest (session flag, ?intro=off, Replay)
# --------------------------------------------------------------
@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class IntroAppTests(unittest.TestCase):
    """When the overlay is shown in a real app session, and Replay."""

    def new_app(self):
        """A fresh AppTest session of streamlit_app.py (not run yet)."""
        from streamlit.testing.v1 import AppTest
        return AppTest.from_file(APP_FILE, default_timeout=TIMEOUT_SECONDS)

    def test_first_run_has_overlay_rerun_does_not(self):
        app = self.new_app()
        app.run()
        self.assertFalse(app.exception, app.exception)
        self.assertIn(OVERLAY_MARKER, html_bodies(app))
        self.assertTrue(app.session_state["intro_shown"])
        app.run()
        self.assertFalse(app.exception, app.exception)
        self.assertNotIn(OVERLAY_MARKER, html_bodies(app))

    def test_query_param_off_disables(self):
        app = self.new_app()
        app.query_params["intro"] = "off"
        app.run()
        self.assertFalse(app.exception, app.exception)
        self.assertNotIn(OVERLAY_MARKER, html_bodies(app))

    def test_replay_link_shows_it_again(self):
        app = self.new_app()
        app.run()
        app.run()
        self.assertNotIn(OVERLAY_MARKER, html_bodies(app))
        app.button(key="intro_replay_button").click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertIn(OVERLAY_MARKER, html_bodies(app))


if __name__ == "__main__":
    unittest.main()
