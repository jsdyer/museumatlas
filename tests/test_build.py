import csv
import json
from pathlib import Path
from xml.etree import ElementTree as ET
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        shutil.copyfile(ROOT / "README.md", self.root / "README.md")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_reporting_is_scoped_to_initialized_coolcode_tools(self):
        for owner, slug, enabled in [
            ("jsdyer", "coolcode-tool-template", False),
            ("another-owner", "my-tool", False),
            ("jsdyer", "my-tool", True),
        ]:
            with self.subTest(owner=owner, slug=slug):
                self.edit(id=slug, url=f"/{slug}/", source=f"https://github.com/{owner}/{slug}")
                build(self.root)
                page = (self.root / "dist/index.html").read_text()
                self.assertEqual('/assets/tool-metrics.js' in page, enabled)
                self.assertEqual('data-coolcode-commitments' in page, enabled)
                self.assertEqual('href="/about/#our-commitments"' in page, enabled)
                self.assertEqual(f'https://coolcode.ca/report/?tool={slug}' in page, enabled)
                self.assertNotIn("{{", page)

    def test_regional_pages_are_static_and_sitemap_has_only_built_routes(self):
        build(self.root)
        dist = self.root / "dist"
        status = json.loads((dist / "data/status.json").read_text())
        self.assertEqual(status["regions"], 13)
        self.assertGreaterEqual(status["institutions"], 1800)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        sitemap = ET.parse(dist / "sitemap.xml")
        urls = [node.text for node in sitemap.findall("s:url/s:loc", ns)]
        subject_pages = list((dist / "subjects").glob("*/index.html"))
        self.assertEqual(len(urls), 3 + status["regions"] + status["checked_links"] + len(subject_pages))
        for url in urls:
            route = url.removeprefix("https://coolcode.ca/museumatlas/")
            page = (dist / route / "index.html").read_text()
            self.assertIn(f'rel="canonical" href="{url}"', page)
        region = (dist / "collections/nunavut/index.html").read_text()
        self.assertIn("Nunatta Sunakkutaangit Museum", region)
        self.assertIn("7 institutions", region)
        self.assertIn("../../?region=NU#search-form", region)

    def test_subject_export_and_regional_drilldowns_match_the_survey(self):
        build(self.root)
        dist = self.root / "dist"
        rows = json.loads((dist / "data/survey.json").read_text())["records"]
        with (dist / "data/museum-subjects-by-region.csv").open() as stream:
            exported = list(csv.DictReader(stream))
        from refresh import REGIONS, DISCIPLINES
        from collection_pages import slug
        self.assertEqual(len(exported), len(REGIONS) * len(DISCIPLINES))
        portals = json.loads((self.root / "web/settings.json").read_text())["portals"]
        for subject_code, subject in DISCIPLINES.items():
            page = (dist / "subjects" / slug(subject) / "index.html").read_text()
            for region_code, region in REGIONS.items():
                entry, = [r for r in exported if r["region"] == region and r["subject"] == subject]
                matches = [r for r in rows if r["region"] == region_code and subject_code in r["disciplines"]]
                self.assertEqual(int(entry["surveyed_institutions"]), len(matches))
                self.assertEqual(int(entry["searchable_in_survey"]),
                                 sum(r["surveyType"] in {"A", "C"} for r in matches))
                self.assertEqual(int(entry["reviewed_collection_links"]), sum(r["id"] in portals for r in matches))
                link = f"discipline={subject_code}&amp;region={region_code}#search-form"
                self.assertEqual(link in page, bool(matches))

    def test_a_new_reviewed_link_generates_a_page_outside_the_featured_set(self):
        settings_path = self.root / "web/settings.json"
        settings = json.loads(settings_path.read_text())
        settings["portals"]["MUSE1496"] = {
            "slug": "new-review", "name": "Museum of Natural Sciences", "city": "Saskatoon",
            "type": "guide", "url": "https://example.org/collections/",
            "checked": "2026-11-30", "summary": "Collection notes for researchers.",
        }
        settings_path.write_text(json.dumps(settings))
        build(self.root)
        dist = self.root / "dist"
        self.assertIn("Museum of Natural Sciences collection guide", (dist / "institutions/new-review/index.html").read_text())
        self.assertIn("institutions/new-review/", (dist / "sitemap.xml").read_text())

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_requires_a_source_sentence_and_a_guide_note(self):
        (self.root / "README.md").write_text("# A tool")
        with self.assertRaisesRegex(ValueError, "README note"):
            metadata(self.root)
        self.edit(data_info={"mode": "local", "detail": ""})
        with self.assertRaisesRegex(ValueError, "homepage card"):
            metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
