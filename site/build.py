"""Build trang HTML cho tài liệu tích hợp từ các file Markdown trong docs/.

Chạy trong Docker (xem Dockerfile cùng thư mục):  python build.py <thư mục md> <thư mục output>
Biến môi trường DOCS_DEMO_LINKS=0: ẩn các link localhost của môi trường demo (dùng khi publish lên GitHub Pages).
"""
import html
import os
import re
import shutil
import sys
from pathlib import Path

import markdown
from markdown.extensions.toc import slugify_unicode
from pygments.formatters import HtmlFormatter

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "..")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "out")
HERE = Path(__file__).parent

DOCS = [
    ("TICH_HOP_PMQLNS", "Tích hợp PMQLNS", "Hợp đồng dữ liệu, sự kiện, outbox + RabbitMQ / HTTP, API đối soát", "🏢"),
    ("TICH_HOP_UNG_DUNG_SSO", "Tích hợp SSO cho ứng dụng", "OIDC, claims, quy tắc bắt buộc, REST / SCIM provisioning", "🔐"),
]

DEMO_LINKS = [
    ("HRM", "http://localhost:5100"), ("IMS", "http://localhost:5200"),
    ("HIS", "http://localhost:5101"), ("LIS", "http://localhost:5102"),
    ("Keycloak", "http://localhost:8180/admin"),
]


def fix_links(md_text: str) -> str:
    """X.md -> X.html; link tới mã nguồn (../...) -> hiển thị dạng đường dẫn vì site không chứa code."""
    md_text = re.sub(r"\]\(([A-Z_]+)\.md(#[^)]*)?\)", lambda m: f"]({m.group(1)}.html{m.group(2) or ''})", md_text)
    md_text = re.sub(r"\[([^\]]+)\]\(\.\./([^)]+)\)", lambda m: f"`{m.group(2)}`" if m.group(1).startswith("src") or "/" in m.group(1) else f"{m.group(1)} (`{m.group(2)}`)", md_text)
    return md_text


def render(md_text: str):
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "codehilite", "toc", "attr_list", "sane_lists", "md_in_html"],
        extension_configs={
            "codehilite": {"guess_lang": False, "css_class": "codehilite"},
            "toc": {"slugify": slugify_unicode, "toc_depth": "2-3", "permalink": "#", "permalink_title": "Liên kết tới mục này"},
        },
    )
    body = md.convert(fix_links(md_text))
    # Bảng rộng => bọc để cuộn ngang trên màn hình nhỏ
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    # Đánh dấu ô ✔ cho dễ nhìn
    body = body.replace("<td>✔</td>", '<td class="req">✔</td>').replace('<td style="text-align: center;">✔</td>', '<td class="req" style="text-align:center">✔</td>')
    return body, md.toc_tokens


def toc_html(tokens) -> str:
    items = []
    for t in tokens:  # h1 là tiêu đề trang => lấy con của nó
        for h2 in (t["children"] if t["level"] == 1 else [t]):
            sub = "".join(f'<li><a href="#{c["id"]}">{c["name"]}</a></li>' for c in h2["children"])
            items.append(f'<li><a href="#{h2["id"]}">{h2["name"]}</a>{f"<ul>{sub}</ul>" if sub else ""}</li>')
    return f"<ul>{''.join(items)}</ul>"


def nav_html(active: str) -> str:
    links = [f'<a class="nav-item{" active" if active == "index" else ""}" href="index.html"><span>🏠</span>Tổng quan</a>']
    for slug, title, _, icon in DOCS:
        links.append(f'<a class="nav-item{" active" if active == slug else ""}" href="{slug}.html"><span>{icon}</span>{title}</a>')
    if os.environ.get("DOCS_DEMO_LINKS", "1") == "0":
        return "".join(links)
    demo = "".join(f'<a class="demo-link" href="{u}" target="_blank" rel="noopener">{n}<small>{u.replace("http://", "")}</small></a>' for n, u in DEMO_LINKS)
    return f'{"".join(links)}<div class="nav-label">Môi trường demo</div>{demo}'


def page(title: str, active: str, content: str, toc: str = "") -> str:
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    return (tpl.replace("{{title}}", html.escape(title))
               .replace("{{nav}}", nav_html(active))
               .replace("{{content}}", content)
               .replace("{{toc}}", f'<div class="toc-title">Trên trang này</div>{toc}' if toc else "")
               .replace("{{toc_class}}", "" if toc else " no-toc"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "style.css", OUT / "style.css")
    shutil.copy(HERE / "app.js", OUT / "app.js")
    (OUT / "pygments.css").write_text(
        HtmlFormatter(style="default").get_style_defs(".codehilite")
        + "\n@media (prefers-color-scheme: dark){"
        + HtmlFormatter(style="github-dark").get_style_defs("html:not(.light) .codehilite") + "}\n"
        + HtmlFormatter(style="github-dark").get_style_defs("html.dark .codehilite"),
        encoding="utf-8")

    for slug, title, _, _ in DOCS:
        body, tokens = render((SRC / f"{slug}.md").read_text(encoding="utf-8"))
        (OUT / f"{slug}.html").write_text(page(title, slug, f'<article class="doc">{body}</article>', toc_html(tokens)), encoding="utf-8")
        print("built", slug)

    cards = "".join(
        f'<a class="card" href="{slug}.html"><div class="card-icon">{icon}</div><h3>{title}</h3><p>{desc}</p><span class="card-cta">Đọc tài liệu →</span></a>'
        for slug, title, desc, icon in DOCS)
    index = f"""
    <section class="hero">
      <div class="eyebrow">Tài liệu tích hợp · v1.0</div>
      <h1>Đồng bộ nhân sự &amp; Đăng nhập một lần</h1>
      <p class="lead">PMQLNS là nguồn dữ liệu gốc. Identity Management Service điều phối tài khoản tới SSO (Keycloak)
      và các ứng dụng. Ứng dụng đăng nhập bằng OpenID Connect.</p>
    </section>
    <div class="flow">
      <div class="flow-node hrm"><b>PMQLNS</b><small>Master data</small></div><div class="flow-arrow">→</div>
      <div class="flow-node mq"><b>RabbitMQ / HTTP</b><small>Sự kiện</small></div><div class="flow-arrow">→</div>
      <div class="flow-node ims"><b>IMS (.NET)</b><small>Queue · Retry · Mapping</small></div><div class="flow-arrow">→</div>
      <div class="flow-col">
        <div class="flow-node kc"><b>Keycloak SSO</b><small>Admin REST API</small></div>
        <div class="flow-node app"><b>HIS · LIS · …</b><small>REST / SCIM 2.0</small></div>
      </div>
    </div>
    <div class="cards">{cards}</div>
    <section class="doc">
      <h2>Dữ liệu được đồng bộ</h2>
      <div class="table-wrap"><table>
        <thead><tr><th>PMQLNS</th><th>Claim trên SSO</th><th>Ý nghĩa</th></tr></thead>
        <tbody>
          <tr><td><code>code</code></td><td><code>hr_code</code></td><td>Mã nhân viên. Khoá liên kết giữa các hệ thống.</td></tr>
          <tr><td><code>username</code></td><td><code>preferred_username</code></td><td>Tên đăng nhập SSO</td></tr>
          <tr><td><code>firstName</code> / <code>lastName</code></td><td><code>given_name</code> / <code>family_name</code></td><td>Họ tên</td></tr>
          <tr><td><code>email</code> / <code>phone</code></td><td><code>email</code> / <code>phone_number</code></td><td>Liên hệ</td></tr>
          <tr><td><code>departmentCode</code> / <code>departmentName</code></td><td><code>department_code</code> / <code>department_name</code></td><td>Phòng ban</td></tr>
          <tr><td><code>titleCode</code> / <code>titleName</code></td><td><code>title_code</code> / <code>title_name</code></td><td>Chức danh</td></tr>
          <tr><td><code>allowedApps</code></td><td><code>allowed_apps</code></td><td>Mã các ứng dụng được phép truy cập</td></tr>
          <tr><td><code>status</code></td><td><em>bật / khoá tài khoản</em></td><td><code>Active</code> hoặc <code>Terminated</code></td></tr>
        </tbody>
      </table></div>
    </section>"""
    (OUT / "index.html").write_text(page("Tổng quan", "index", index), encoding="utf-8")
    print("built index")


if __name__ == "__main__":
    main()
