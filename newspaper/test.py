import os, re, urllib.request
from pathlib import Path

folder = Path(__file__).parent
html = (folder / "page.html").read_text(encoding="utf-8")
url = re.findall(r'xhighres="([^"]+)"', html)[1]  # page 2, CHAMPION

req = urllib.request.Request(url, headers={
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://epaper.eenadu.net/"})
out = folder / "test.jpg"
out.write_bytes(urllib.request.urlopen(req).read())
print(url)
os.startfile(out)