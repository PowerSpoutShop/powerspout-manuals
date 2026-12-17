"""Parse the PowerSpout document index page into a CSV inventory."""
import csv, html, re, sys
from html.parser import HTMLParser
from urllib.parse import urlparse, parse_qs, unquote

src, out = sys.argv[1], sys.argv[2]
text = open(src, encoding='utf-8').read()
# main page body only
m = re.search(r'<div class="[^"]*rte[^"]*"[^>]*>(.*)', text, re.S)
body = m.group(1) if m else text


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.section = 'New Release'
        self.in_h = False
        self.h_text = ''
        self.link = None
        self.link_text = ''
        self.rows = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('h1', 'h2', 'h3', 'h4'):
            self.in_h, self.h_text = True, ''
        if tag == 'a' and a.get('href'):
            self.link, self.link_text = a['href'], ''

    def handle_endtag(self, tag):
        if tag in ('h1', 'h2', 'h3', 'h4') and self.in_h:
            self.in_h = False
            t = ' '.join(self.h_text.split())
            if t:
                self.section = t
        if tag == 'a' and self.link:
            t = ' '.join(self.link_text.split())
            if t:
                self.rows.append((self.section, t, self.link))
            self.link = None

    def handle_data(self, d):
        if self.in_h:
            self.h_text += d
        if self.link:
            self.link_text += d


p = P()
p.feed(body)


def real(u):
    u = html.unescape(u)
    if 'google.com/url' in u:
        q = parse_qs(urlparse(u).query).get('q')
        if q:
            u = unquote(q[0])
    return u


def kind_and_id(u):
    host = urlparse(u).netloc
    m = re.search(r'/d/([\w-]{20,})', u) or re.search(r'[?&]id=([\w-]{20,})', u)
    if 'youtu' in host:
        return 'video', ''
    if 'drive.google.com' in host and '/folders/' in u:
        return 'drive-folder', re.search(r'/folders/([\w-]+)', u).group(1)
    if 'docs.google.com' in host:
        return 'google-doc/slides', m.group(1) if m else ''
    if 'drive.google.com' in host:
        return 'drive-file', m.group(1) if m else ''
    if host.endswith('powerspout.com') or u.startswith('/') or u.startswith('#'):
        return 'site', ''
    return 'external', ''


seen = set()
with open(out, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['section', 'title', 'kind', 'drive_id', 'url', 'duplicate_of_earlier'])
    n = 0
    for sec, title, u in p.rows:
        u = real(u)
        k, fid = kind_and_id(u)
        if k == 'site':
            continue
        dup = 'yes' if (fid and fid in seen) else ''
        if fid:
            seen.add(fid)
        w.writerow([sec, title, k, fid, u, dup])
        n += 1
print(n, 'links written')
