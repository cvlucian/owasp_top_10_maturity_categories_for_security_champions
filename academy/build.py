"""Build a self-contained practice page or its public, hosted counterpart."""
import argparse
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from core import ROOT, load, canonical, need

BRAND = ROOT / 'web/brand'
ICONS = {'favicon.ico':'image/x-icon', 'favicon.svg':'image/svg+xml',
         'apple-touch-icon.png':'image/png'}
PUBLIC_ASSETS = (*ICONS, 'SCA-avatar.png')


def brand_html(html, hosted):
    """Use the same approved vector header everywhere, including a disconnected reader."""
    for name, mime in {**ICONS, 'SCA-Header-primary.svg':'image/svg+xml', 'SCA-Owl-reverse.svg':'image/svg+xml'}.items():
        ref = '/brand/' + name
        need(ref in html, 'Missing artwork reference ' + name)
        if hosted and name in ICONS:
            url = './' + name
        else:
            url = 'data:' + mime + ';base64,' + b64encode((BRAND / name).read_bytes()).decode('ascii')
        html = html.replace(ref, url)
    if hosted:
        preview = """<meta property="og:type" content="website">
<meta property="og:title" content="Security Champions Academy">
<meta property="og:description" content="Security is everyone’s responsibility. We are all in that chair. Make a decision in five minutes, run a team exercise or test your agent.">
<meta property="og:image" content="https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/SCA-avatar.png">
<meta property="og:image:width" content="1024">
<meta property="og:image:height" content="1024">
<meta property="og:image:alt" content="The Guardian Owl of Security Champions Academy">
<meta name="twitter:card" content="summary">"""
        html = html.replace('</head>',preview + '</head>')
    return html


def fingerprint(text):
    return "'sha256-" + b64encode(sha256(text.encode('utf-8')).digest()).decode('ascii') + "'"


def embedded_style():
    """Carry artwork and type with the reader. Keep its CSP free of remote font requests."""
    web = ROOT / 'web'
    style = (web / 'app.css').read_text(encoding='utf-8')
    for path in sorted((web / 'art').iterdir()):
        if path.suffix == '.txt':
            licence = path.read_text(encoding='utf8')
            need('*/' not in licence)
            style += '\n/* ' + licence + ' */\n'
            continue
        mime = {'.webp': 'image/webp', '.woff2': 'font/woff2'}[path.suffix]
        ref = 'art/' + path.name
        need(ref in style, 'Missing stylesheet reference to ' + ref)
        style = style.replace(ref, 'data:' + mime + ';base64,' + b64encode(path.read_bytes()).decode('ascii'))
    return style


def render(profile=None, hosted=False):
    need(not (hosted and profile), 'The hosted edition cannot use a company profile')
    data = load(profile)
    html = (ROOT / 'web/index.html').read_text(encoding='utf-8')
    html = brand_html(html, hosted)
    style = embedded_style()
    script = '\n'.join((ROOT / 'web' / name).read_text(encoding='utf-8')
                       for name in ('organisation.js','stage.js','training.js','native.js','theatre.js','app.js'))
    html = html.replace('<script src="/organisation.js"></script>', '')
    html = html.replace('<script src="/stage.js"></script>', '')
    html = html.replace('<script src="/training.js"></script>', '')
    html = html.replace('<script src="/theatre.js"></script>', '')
    if profile:
        html = html.replace('<html lang="en-GB">','<html lang="en-GB" data-edition="customer">')
    need('</script' not in script.lower() and '</style' not in style.lower())
    js = 'window.ACADEMY=' + canonical(data).replace('<', r'\u003c') + ';\n' + script
    # Static hosts may redirect .html paths to extensionless pages. Give the
    # browser the exact standalone release, independent of the current lesson.
    if hosted:
        reader = b64encode(render().encode('utf-8')).decode('ascii')
        prefs = (ROOT / 'web/device.js').read_text(encoding='utf-8')
        js = "window.ACADEMY_FILE='" + reader + "';\n" + prefs + '\n' + js
    policy = ("default-src 'none'; connect-src 'none'; script-src " + fingerprint(js)
              + "; style-src " + fingerprint(style)
              + "; img-src data:; font-src data:; form-action 'none'; base-uri 'none'; object-src 'none'")
    if hosted:
        policy = policy.replace('img-src data:', "img-src 'self' data:")
        policy = policy.replace("connect-src 'none'", "connect-src https://api.github.com/gists/")
    html = html.replace('<script src="/native.js"></script>', '')
    # Keep the policy ahead of all icon references.
    html = html.replace('<title>', '<meta http-equiv="Content-Security-Policy" content="' + policy + '"><title>', 1)
    html = html.replace('<link rel="stylesheet" href="/app.css">','<style>' + style + '</style>')
    html = html.replace('<script src="/app.js"></script>', '<script>' + js + '</script>')
    if hosted:
        html = html.replace('<html lang="en-GB">','<html lang="en-GB" data-edition="web">',1)
        html = html.replace('The package includes a printable handbook.',
                            '<a href="./Security_Champions_Academy_Handbook.pdf">Open the printable handbook.</a>')
    need('window.ACADEMY=' in html and 'src="/app' not in html)
    return html


def build(out, profile=None, hosted=False):
    Path(out).write_bytes(render(profile, hosted).encode('utf-8'))
    if hosted:
        for name in PUBLIC_ASSETS:
            (Path(out).parent / name).write_bytes((BRAND / name).read_bytes())


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group()
    group.add_argument('--profile', help='An organisation overlay. Keep the result private.')
    group.add_argument('--hosted', action='store_true', help='Public edition with relative downloads and section links.')
    p.add_argument('--out', default='Security_Champions_Academy.html')
    args = p.parse_args()
    build(args.out, args.profile, args.hosted)
    print('Built', args.out)
