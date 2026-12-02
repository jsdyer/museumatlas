"""Exercise the built directory at its GitHub Pages subpath and phone width."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / 'browser-checks'
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / 'dist', Path(temporary) / 'museumatlas')
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/museumatlas/'
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(viewport={'width': 1280, 'height': 1000})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(url)
                expect(page.locator('#status')).to_have_text(re.compile(r'\d[\d,]+ matches · showing \d+'))
                expect(page.locator('#results h3').first).to_contain_text('Pier 21')
                page.get_by_role('button', name='Show more museums').click()
                expect(page.locator('#status')).to_contain_text('showing 18')
                page.get_by_role('combobox', name='Province or territory').select_option('NU')
                expect(page.locator('#status')).to_have_text('7 matches')
                page.get_by_role('combobox', name='Online access').select_option('reviewed')
                expect(page.locator('#status')).to_have_text('1 match')
                expect(page).to_have_url(re.compile(r'region=NU.*access=reviewed'))
                page.get_by_role('link', name='Nunatta Sunakkutaangit Museum', exact=True).click()
                expect(page.get_by_role('heading', level=1)).to_contain_text('online highlights')
                expect(page.get_by_role('link', name='Browse online')).to_have_attribute('href',
                    'https://www.nunattasunakkutaangit.ca/exhibitions')
                page.get_by_role('link', name='See other museums in Nunavut').click()
                expect(page.get_by_role('heading', level=1)).to_have_text('Museums and online collections in Nunavut')
                page.get_by_role('link', name='Search all 7 institutions in Nunavut').click()
                expect(page.get_by_role('combobox', name='Province or territory')).to_have_value('NU')
                expect(page.locator('#status')).to_have_text('7 matches')
                page.get_by_role('button', name='Clear filters').click()
                page.get_by_role('searchbox').fill('Montreal McCord')
                page.get_by_role('button', name='Search', exact=True).click()
                expect(page.locator('#status')).to_have_text('1 match')
                expect(page.locator('#results h3')).to_have_text('McCord Stewart Museum')
                page.goto(url)
                expect(page.get_by_role('button', name='Clear filters')).to_be_visible()
                page.screenshot(path=str(screenshots / 'desktop.png'))
                for width in (390, 320):
                    page.set_viewport_size({'width': width, 'height': 844})
                    assert page.get_by_role('searchbox').bounding_box()['y'] < 844
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.screenshot(path=str(screenshots / 'mobile.png'))
                page.get_by_role('link', name='Browse by subject', exact=True).click()
                page.get_by_role('link', name='Fine arts', exact=True).click()
                expect(page.get_by_role('table')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.get_by_role('link', name='Saskatchewan', exact=True).click()
                expect(page.locator('#discipline')).to_have_value('D')
                expect(page.locator('#region')).to_have_value('SK')
                expect(page.locator('#results')).to_contain_text('Remai Modern')
                page.get_by_role('button', name='Clear filters').click()
                page.get_by_role('searchbox').fill('Maud Lewis')
                page.get_by_role('button', name='Search', exact=True).click()
                expect(page.locator('#results')).to_contain_text('Art Gallery of Nova Scotia')
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
    print('Browser checks passed: search, pagination, territory filters, collection links and phone layout')


if __name__ == '__main__':
    main()
