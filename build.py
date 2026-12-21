"""Generate and validate the travel archive with no WordPress dependency."""

import argparse
import json
import shutil
from collections import defaultdict
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import escape

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / 'content'
OUT = ROOT / 'dist'
FINAL_ORIGIN = 'https://2g3j.jeudiel.com'
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def load(file):
    return json.loads(file.read_text())


def date_es(value):
    date = datetime.fromisoformat(value)
    return f'{date.day} de {MONTHS[date.month - 1]} de {date.year}'


def read_content(kind):
    for path in (CONTENT / kind).glob('*.json'):
        entry = load(path)
        entry['body'] = path.with_suffix('.html').read_text()
        yield entry


def build(origin):
    prefix = urlsplit(origin).path.rstrip('/')
    production = origin == FINAL_ORIGIN
    posts = sorted(read_content('posts'), key=lambda post: post['date'], reverse=True)
    pages = list(read_content('pages'))
    terms = load(CONTENT / 'terms.json')
    categories = {term['id']: term for term in terms['categories']}
    tags = {term['id']: term for term in terms['tags']}

    def local(value):
        if value.startswith('/') and not value.startswith('//'):
            return prefix + value
        return value

    def rich(raw):
        soup = BeautifulSoup(raw, 'html.parser')
        for node in soup.select('[href], [src]'):
            for attr in ('src', 'href'):
                if node.has_attr(attr):
                    node[attr] = local(node[attr])
        return Markup(str(soup))

    env = Environment(loader=FileSystemLoader(ROOT / 'templates'), autoescape=select_autoescape(['html']))
    env.globals.update(local=local, production=production, categories=categories, tags=tags)
    env.filters.update(rich=rich, date_es=date_es)

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / 'static', OUT)
    (OUT / '.nojekyll').touch()
    routes = set()

    def file_for(path):
        decoded = unquote(path)
        if not decoded.startswith('/') or '..' in Path(decoded).parts:
            raise ValueError(f'Invalid path {path!r}')
        target = OUT / decoded.lstrip('/')
        return target / 'index.html' if path.endswith('/') else target

    def write(path, content):
        target = file_for(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def render(path, template, title, *, index=True, **context):
        if file_for(path).exists():
            raise ValueError(f'Duplicate path {path!r}')
        write(path, env.get_template(template).render(title=title, canonical=origin + path, index=index, **context))
        if index:
            routes.add(path)

    render('/', 'home.html', '2 gaijin 3n Japón', featured=posts[0], posts=posts[1:], total=len(posts))
    render('/page/2/', 'listing.html', 'Primeras entradas', posts=posts[10:])
    for entry in posts + pages:
        render(entry['path'], 'entry.html', entry['title'], entry=entry, image=entry.get('image'), description=entry['excerpt'])

    groups = defaultdict(list)
    names = {}
    for post in posts:
        for identifier in post['categories']:
            term = categories[identifier]
            groups[term['path']].append(post)
            names[term['path']] = term['name']
        for identifier in post['tags']:
            term = tags[identifier]
            groups[term['path']].append(post)
            names[term['path']] = term['name']
        author = post['author']
        groups[author['path']].append(post)
        names[author['path']] = author['name']
        date = datetime.fromisoformat(post['date'])
        for archive, title in ((f'/{date.year}/', str(date.year)), (f'/{date.year}/{date.month:02}/', f'{MONTHS[date.month - 1].capitalize()} de {date.year}')):
            groups[archive].append(post)
            names[archive] = title
    for path, group in groups.items():
        render(path, 'listing.html', names[path], posts=group)
    gallery_path = '/bwg_gallery/evangelion-artwork-selection/'
    gallery_body = (CONTENT / 'evangelion.html').read_text()
    render(gallery_path, 'gallery.html', 'Evangelion Artwork Selection', gallery=gallery_body)
    render('/404.html', '404.html', 'Página no encontrada', index=False)

    feed = []
    for post in posts:
        date = format_datetime(datetime.fromisoformat(post['date']))
        link = escape(origin + post['path'])
        feed.append(f'<item><title>{escape(post["title"])}</title><link>{link}</link><guid>{link}</guid><pubDate>{date}</pubDate><description>{escape(post["excerpt"])}</description></item>')
    write('/feed/index.xml', f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>2 gaijin 3n Japón</title><link>{escape(origin)}/</link><description>Historia de un año en Japón</description>{"".join(feed)}</channel></rss>')
    render('/feed/', 'feed.html', 'RSS del diario', index=False)
    sitemap = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{escape(origin + path)}</loc></url>' for path in sorted(routes)) + '</urlset>'
    write('/sitemap.xml', sitemap)
    write('/wp-sitemap.xml', sitemap)
    write('/robots.txt', f'User-agent: *\n{"Allow: /" if production else "Disallow: /"}\nSitemap: {origin}/sitemap.xml\n')
    write('/build-info.json', json.dumps({'url': origin, 'production': production, 'posts': len(posts), 'pages': len(pages), 'comments': sum(len(entry['comments']) for entry in posts + pages), 'gallery_photos': len(BeautifulSoup(gallery_body, 'html.parser').select('img')), 'routes': len(routes)}, indent=2) + '\n')

    for page in OUT.rglob('*.html'):
        soup = BeautifulSoup(page.read_text(), 'html.parser')
        assert len(soup.select('h1')) == 1, page
        for tag in soup.select('[href], [src]'):
            for attr in ('href', 'src'):
                value = tag.get(attr, '')
                if value.startswith('/') and not value.startswith('//'):
                    if prefix and not value.startswith(prefix + '/'):
                        raise ValueError(f'{page}: invalid base path {value}')
                    target = file_for(urlsplit(value[len(prefix):]).path)
                    if not target.is_file():
                        raise ValueError(f'{page}: missing {value}')
    print(f'{len(posts)} articles, {len(routes)} routes and all local links checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    build(parser.parse_args().url.rstrip('/'))
