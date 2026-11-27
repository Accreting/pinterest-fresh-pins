"""
projects/p2/generate_fresh_pins.py - P2: AI Pinterest Pins 批量防重渲染与排期导出 CLI
严格 <= 300 行，无前端 UI、无登录鉴权、无支付接口。
输入文章/商品 URL，提取高清大图与卖点，通过 6 套高审美竖图模板与扰动机制批量生成防判重 1000x1500 Pin 图与排期 CSV。
"""
import argparse, asyncio, datetime, html, os, random, re, sys
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path: sys.path.insert(0, str(ROOT_DIR))

from shared_infra.browser import get_browser_context
from shared_infra.packager import create_zip_archive, save_csv, save_markdown_report

PALETTES = [
    {"bg": "#FDFBF7", "card": "#FFFFFF", "primary": "#C85A32", "text": "#2C221E", "sub": "#766A65", "accent": "#E89D75"},
    {"bg": "#F4F7F4", "card": "#FFFFFF", "primary": "#2D5A3F", "text": "#1E2B21", "sub": "#5F7264", "accent": "#A3C9A8"},
    {"bg": "#1C1917", "card": "#292524", "primary": "#F59E0B", "text": "#FAFAF9", "sub": "#D6D3D1", "accent": "#FBBF24"},
    {"bg": "#FFFBEB", "card": "#FFFFFF", "primary": "#B45309", "text": "#451A03", "sub": "#78350F", "accent": "#FDE68A"},
    {"bg": "#F8FAFC", "card": "#FFFFFF", "primary": "#1E3A8A", "text": "#0F172A", "sub": "#475569", "accent": "#60A5FA"},
    {"bg": "#FFF1F2", "card": "#FFFFFF", "primary": "#9F1239", "text": "#4C0519", "sub": "#881337", "accent": "#FDA4AF"},
]
FONTS = [
    {"title": "'Playfair Display', Georgia, serif", "body": "'Plus Jakarta Sans', system-ui, sans-serif"},
    {"title": "'Montserrat', 'Helvetica Neue', sans-serif", "body": "'Merriweather', Georgia, serif"},
    {"title": "'Cinzel', 'Times New Roman', serif", "body": "'Inter', system-ui, sans-serif"},
]
BADGES = ["MUST TRY", "PIN FOR LATER", "SAVE THIS", "EASY GUIDE", "TOP SELLER", "BEST PICK", "QUICK & SIMPLE", "STEP-BY-STEP"]

def slug_to_title(url: str) -> str:
    parts = [p for p in urlparse(url).path.strip("/").split("/") if p and not p.isdigit()]
    if not parts: return "Curated Collection"
    raw = parts[-1].replace("-", " ").replace("_", " ").strip()
    return re.sub(r"\s+", " ", raw).title()

async def extract_page_data(url: str, custom_title: str = "", custom_img: str = "") -> dict:
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    fallback_title = custom_title or slug_to_title(url)
    data = {"url": url, "domain": domain, "title": fallback_title, "desc": "", "images": [], "bullets": []}
    
    if custom_img:
        data["images"].append(custom_img)

    try:
        async with get_browser_context(viewport={"width": 1280, "height": 900}) as page:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            if resp and resp.status == 200:
                try: await page.wait_for_load_state("networkidle", timeout=5000)
                except Exception: pass
                scraped = await page.evaluate("""() => {
                    const ogTitle = document.querySelector('meta[property="og:title"]')?.content;
                    const h1 = document.querySelector('h1')?.innerText?.trim();
                    const docTitle = document.title || '';
                    const title = (ogTitle || h1 || docTitle).split(/[|\\-–—]/)[0].trim();
                    const desc = document.querySelector('meta[name="description"]')?.content ||
                                 document.querySelector('meta[property="og:description"]')?.content || '';
                    const imgs = Array.from(document.querySelectorAll('img')).map(i => {
                        const src = i.currentSrc || i.src || i.getAttribute('data-src') || '';
                        const r = i.getBoundingClientRect();
                        return { src, width: r.width || i.naturalWidth || 0, height: r.height || i.naturalHeight || 0 };
                    }).filter(i => i.src && !i.src.startsWith('data:') && !i.src.endsWith('.svg') && i.width > 220 && i.height > 180);
                    const ogImg = document.querySelector('meta[property="og:image"]')?.content;
                    const seen = new Set(); const sortedImgs = [];
                    if (ogImg) { seen.add(ogImg); sortedImgs.push(ogImg); }
                    imgs.sort((a,b) => (b.width * b.height) - (a.width * a.height)).forEach(i => {
                        if (!seen.has(i.src)) { seen.add(i.src); sortedImgs.push(i.src); }
                    });
                    const bullets = [];
                    document.querySelectorAll('h2, h3, li, p strong').forEach(el => {
                        const t = el.innerText?.trim();
                        if (t && t.length >= 10 && t.length <= 80 && !bullets.includes(t) && !t.includes('Cookie') && !t.includes('Subscribe')) {
                            bullets.push(t);
                        }
                    });
                    return { title, desc, images: sortedImgs.slice(0, 8), bullets: bullets.slice(0, 10) };
                }""")
                if scraped.get("title") and len(scraped["title"]) > 3 and scraped["title"].lower() not in (domain, "etsy.com", "access denied", "403 forbidden"):
                    if not custom_title: data["title"] = scraped["title"]
                if scraped.get("desc"): data["desc"] = scraped["desc"]
                if scraped.get("images"): data["images"].extend(scraped["images"])
                if scraped.get("bullets"): data["bullets"].extend(scraped["bullets"])
    except Exception as e:
        print(f"[!] Headless scrape warning: {e}, using URL structured extraction.")

    if not data["images"]:
        if "etsy" in domain or "craft" in domain or "leather" in fallback_title.lower():
            data["images"] = [
                "https://images.unsplash.com/photo-1544816155-12df9643f363?w=1200",
                "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=1200",
                "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=1200"
            ]
        else:
            data["images"] = [
                "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=1200",
                "https://images.unsplash.com/photo-1499636136210-6f4ee915583e?w=1200"
            ]
    if not data["bullets"]:
        if "etsy" in domain or "product" in url:
            data["bullets"] = [
                "Handcrafted with premium materials & meticulous artisan detail",
                "Custom personalization available for a truly unique gift",
                "5-star rated bestseller with fast dispatch & tracked shipping"
            ]
        else:
            data["bullets"] = [
                "Tested foolproof steps with high success rate guaranteed",
                "Simple, accessible ingredients and clear instructions",
                "Make-ahead and time-saving preparation tips included"
            ]
    return data

def build_template_html(tmpl_id: int, data: dict, pal: dict, fnt: dict, badge: str, img_url: str, idx: int) -> str:
    t = html.escape(data["title"])
    dom = html.escape(data["domain"])
    bullets = data.get("bullets", [])
    b1 = html.escape(bullets[0] if len(bullets) > 0 else "Simple, tested ingredients for guaranteed success")
    b2 = html.escape(bullets[1] if len(bullets) > 1 else "Quick prep time with easy step-by-step instructions")
    b3 = html.escape(bullets[2] if len(bullets) > 2 else "Make-ahead & freezer-friendly tips included")
    base_css = f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ width: 1000px; height: 1500px; overflow: hidden; background: {pal['bg']}; color: {pal['text']};
            font-family: {fnt['body']}; position: relative; }}
    .badge {{ display: inline-block; background: {pal['primary']}; color: #FFFFFF; font-weight: 800;
              font-size: 20px; letter-spacing: 2px; text-transform: uppercase; padding: 10px 24px; border-radius: 999px; }}
    .domain {{ font-size: 22px; font-weight: 700; letter-spacing: 1.5px; opacity: 0.85; text-transform: uppercase; }}
    """
    if tmpl_id == 0:  # 0. Hero Editorial Magazine
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        .hero {{ position: absolute; inset: 0; background: url('{img_url}') center/cover no-repeat; }}
        .overlay {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0.3) 0%, rgba(0,0,0,0.1) 40%, rgba(0,0,0,0.85) 80%, rgba(0,0,0,0.95) 100%); }}
        .content {{ position: absolute; bottom: 80px; left: 70px; right: 70px; color: #FFFFFF; }}
        h1 {{ font-family: {fnt['title']}; font-size: 64px; line-height: 1.15; margin: 24px 0 20px; text-shadow: 0 4px 16px rgba(0,0,0,0.4); }}
        .sub {{ font-size: 28px; line-height: 1.4; opacity: 0.92; margin-bottom: 28px; max-width: 800px; }}
        </style></head><body><div class="hero"></div><div class="overlay"></div><div class="content">
        <span class="badge">{badge}</span><h1>{t}</h1><p class="sub">{b1}</p><div class="domain">{dom}</div></div></body></html>"""
    elif tmpl_id == 1:  # 1. Floating Minimal Card
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        .bg-img {{ position: absolute; inset: 0; background: url('{img_url}') center/cover no-repeat; filter: brightness(0.92); }}
        .card {{ position: absolute; bottom: 80px; left: 60px; right: 60px; background: {pal['card']};
                 padding: 56px 50px; border-radius: 32px; box-shadow: 0 30px 60px rgba(0,0,0,0.22); }}
        h1 {{ font-family: {fnt['title']}; font-size: 58px; line-height: 1.18; color: {pal['text']}; margin: 20px 0 16px; }}
        .desc {{ font-size: 26px; line-height: 1.45; color: {pal['sub']}; margin-bottom: 28px; }}
        .foot {{ display: flex; justify-content: space-between; align-items: center; border-top: 2px solid {pal['bg']}; padding-top: 24px; }}
        </style></head><body><div class="bg-img"></div><div class="card"><span class="badge">{badge}</span>
        <h1>{t}</h1><p class="desc">{b1}</p><div class="foot"><span class="domain" style="color:{pal['primary']}">{dom}</span>
        <span style="font-size:22px; font-weight:700; color:{pal['sub']}">PIN FOR LATER &rarr;</span></div></div></body></html>"""
    elif tmpl_id == 2:  # 2. Checklist / Listicle
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        .top-img {{ width: 1000px; height: 680px; background: url('{img_url}') center/cover no-repeat; }}
        .bottom-card {{ padding: 50px 70px; background: {pal['card']}; height: 820px; }}
        h1 {{ font-family: {fnt['title']}; font-size: 52px; line-height: 1.2; color: {pal['text']}; margin: 18px 0 28px; }}
        .item {{ display: flex; align-items: flex-start; gap: 20px; margin-bottom: 24px; }}
        .icon {{ width: 44px; height: 44px; border-radius: 50%; background: {pal['primary']}; color: #FFF;
                 display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 800; flex-shrink: 0; }}
        .item-text {{ font-size: 26px; line-height: 1.35; color: {pal['text']}; font-weight: 600; padding-top: 4px; }}
        .domain-bar {{ margin-top: 40px; padding-top: 20px; border-top: 2px dashed {pal['sub']}40; display:flex; justify-content:space-between; }}
        </style></head><body><div class="top-img"></div><div class="bottom-card"><span class="badge">{badge}</span>
        <h1>{t}</h1><div class="item"><div class="icon">&check;</div><div class="item-text">{b1}</div></div>
        <div class="item"><div class="icon">&check;</div><div class="item-text">{b2}</div></div>
        <div class="item"><div class="icon">&check;</div><div class="item-text">{b3}</div></div>
        <div class="domain-bar"><span class="domain" style="color:{pal['primary']}">{dom}</span>
        <span style="font-size:22px;font-weight:700;color:{pal['primary']}">VIEW DETAILS &rarr;</span></div></div></body></html>"""
    elif tmpl_id == 3:  # 3. Split Color Contrast
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        body {{ display: flex; flex-direction: column; }}
        .split-top {{ height: 750px; background: url('{img_url}') center/cover no-repeat; position: relative; }}
        .split-bottom {{ height: 750px; background: {pal['primary']}; color: #FFFFFF; padding: 70px; display: flex; flex-direction: column; justify-content: space-between; }}
        .split-badge {{ background: #FFFFFF; color: {pal['primary']}; }}
        h1 {{ font-family: {fnt['title']}; font-size: 62px; line-height: 1.15; font-weight: 800; }}
        .quote {{ font-size: 30px; line-height: 1.4; opacity: 0.95; font-style: italic; border-left: 5px solid {pal['accent']}; padding-left: 20px; }}
        </style></head><body><div class="split-top"></div><div class="split-bottom">
        <div><span class="badge split-badge">{badge}</span><h1 style="margin-top:28px;">{t}</h1></div>
        <div class="quote">&ldquo;{b1}&rdquo;</div><div class="domain">{dom}</div></div></body></html>"""
    elif tmpl_id == 4:  # 4. Step-by-Step / Highlight Framework
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        .hero {{ height: 600px; background: url('{img_url}') center/cover no-repeat; position: relative; }}
        .steps-box {{ height: 900px; padding: 50px 70px; background: {pal['bg']}; display: flex; flex-direction: column; justify-content: space-between; }}
        h1 {{ font-family: {fnt['title']}; font-size: 48px; line-height: 1.2; color: {pal['text']}; margin: 16px 0 24px; }}
        .step-row {{ background: {pal['card']}; padding: 24px 30px; border-radius: 20px; box-shadow: 0 10px 25px rgba(0,0,0,0.06); display: flex; align-items: center; gap: 24px; }}
        .step-num {{ font-size: 28px; font-weight: 900; color: {pal['primary']}; min-width: 45px; }}
        .step-txt {{ font-size: 24px; font-weight: 600; color: {pal['text']}; line-height: 1.35; }}
        </style></head><body><div class="hero"></div><div class="steps-box"><div><span class="badge">{badge}</span>
        <h1>{t}</h1><div style="display:flex; flex-direction:column; gap:16px;">
        <div class="step-row"><span class="step-num">01</span><span class="step-txt">{b1}</span></div>
        <div class="step-row"><span class="step-num">02</span><span class="step-txt">{b2}</span></div>
        <div class="step-row"><span class="step-num">03</span><span class="step-txt">{b3}</span></div></div></div>
        <div style="display:flex; justify-content:space-between; align-items:center; border-top:2px solid {pal['sub']}30; padding-top:20px;">
        <span class="domain" style="color:{pal['primary']}">{dom}</span><span style="font-size:22px; font-weight:700;">TAP TO VIEW &rarr;</span></div>
        </div></body></html>"""
    else:  # 5. Review / Frosted Highlight
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{base_css}
        .hero {{ position: absolute; inset: 0; background: url('{img_url}') center/cover no-repeat; }}
        .center-card {{ position: absolute; top: 50%; left: 70px; right: 70px; transform: translateY(-50%);
                      background: rgba(255, 255, 255, 0.94); backdrop-filter: blur(12px); padding: 70px 50px;
                      border-radius: 36px; text-align: center; box-shadow: 0 40px 80px rgba(0,0,0,0.25); }}
        .stars {{ color: #F59E0B; font-size: 42px; letter-spacing: 6px; margin-bottom: 20px; }}
        h1 {{ font-family: {fnt['title']}; font-size: 56px; line-height: 1.2; color: {pal['text']}; margin-bottom: 24px; }}
        .quote {{ font-size: 28px; line-height: 1.45; color: {pal['sub']}; margin-bottom: 36px; }}
        .btn {{ display: inline-block; background: {pal['primary']}; color: #FFF; font-size: 24px; font-weight: 800;
                padding: 18px 48px; border-radius: 999px; text-transform: uppercase; letter-spacing: 2px; }}
        </style></head><body><div class="hero"></div><div class="center-card"><div class="stars">&starf;&starf;&starf;&starf;&starf;</div>
        <span class="badge" style="margin-bottom:20px;">{badge}</span><h1>{t}</h1><p class="quote">&ldquo;{b1}&rdquo;</p>
        <div class="btn">VIEW ON {dom.upper()}</div><div class="domain" style="margin-top:32px; color:{pal['text']};">{dom}</div></div></body></html>"""

def generate_seo_metadata(title: str, bullets: list, domain: str, count: int, is_product: bool = False) -> list:
    kw = re.sub(r"[^a-zA-Z0-9]", "", title.split()[0].lower()) if title else "craft"
    if is_product or "etsy" in domain or "craft" in domain:
        hooks = [
            ("The Ultimate {t} You Need to See", "Looking for the best {t}? Discover authentic artisan craftsmanship and unique design. Save this pin for gift ideas and wishlist inspiration! #handmade #etsyfinds #{kw}"),
            ("Handcrafted {t} (Artisan Quality & Custom Details)", "Upgrade your style with this handcrafted {t}. Made with premium materials and built to last. Tap through for full details! #shopsmall #{kw} #handmadegift"),
            ("Why Everyone Loves This {t}", "This viral {t} is getting 5-star customer reviews! Perfect for thoughtful gift-giving and everyday style. Click to view on {dom}! #{kw} #musthave #trending"),
            ("Custom {t} - Handcrafted Details", "Discover the thoughtful details behind this {t}. Custom personalization available. Save this pin to your favorites! #{kw} #styleguide #artisan"),
            ("The Perfect Gift: {t} Guide", "Searching for a meaningful gift? This handcrafted {t} is a proven favorite. Tap to see personalization options! #giftguide #{kw} #shopsmall"),
            ("Top Rated {t} with 5-Star Reviews", "Customer approved and beautifully made. Add this {t} to your wishlist or shop directly on {dom}. #{kw} #bestseller #handmade"),
        ]
        board_name = f"{title.split()[0].capitalize()} Style & Gift Ideas"
    else:
        hooks = [
            ("The Ultimate {t} You Need to Try", "Looking for the best {t}? Here is our complete tested guide with foolproof tips for perfection! Save this pin for your next kitchen inspiration. #easyrecipes #homemade #{kw}"),
            ("Easy {t} (Foolproof & Delicious)", "Stop overcomplicating {t}. This simple method guarantees amazing flavor and texture every single time. Tap through to get the full recipe breakdown! #cookinghacks #{kw} #foodie"),
            ("How to Make {t} in 3 Simple Steps", "Master {t} with this step-by-step breakdown. Perfect for beginners and busy weeknights. Save to your Pinterest recipe board today! #mealprep #{kw} #dinnerideas"),
            ("The Secret to Crispy, Perfect {t}", "Never end up with dry or soggy results again! Discover the key technique that elevates your {t}. Tap to read all our expert kitchen secrets. #{kw} #recipes #delicious"),
            ("Why Everyone is Obsessed with This {t}", "This viral {t} is sweeping Pinterest for a reason! Quick prep, wholesome ingredients, and crowd-pleasing taste. Click to grab the free recipe! #{kw} #viralrecipe #tasty"),
            ("Quick & Wholesome {t} Guide", "Healthy, flavorful, and incredibly simple. Save this {t} guide for healthy meal planning throughout the week! #{kw} #healthyfood #cleaneating"),
        ]
        board_name = f"{title.split()[0].capitalize()} Ideas & Inspiration"
    items = []
    base_time = datetime.datetime.now() + datetime.timedelta(days=1)
    for i in range(count):
        hook_t, hook_d = hooks[i % len(hooks)]
        t_val = hook_t.format(t=title, kw=kw, dom=domain)
        d_val = hook_d.format(t=title, kw=kw, dom=domain)
        slot = (base_time + datetime.timedelta(days=i, hours=(i*3) % 8)).strftime("%Y-%m-%d %H:00")
        items.append({
            "Pin #": f"PIN_{i+1:02d}", "Image File": f"pin_{i+1:02d}.png",
            "Title": t_val[:100], "Description": d_val[:500],
            "Alt Text": f"{title} vertical pin graphic featuring product and design highlights from {domain}",
            "Suggested Board": board_name, "Scheduled Time Slot": slot,
        })
    return items

async def generate_pins(url: str, count: int = 10, outdir: str = "outbox/p2/samples", custom_title: str = "", custom_img: str = "") -> str:
    print(f"[*] Extracting page data from: {url}")
    data = await extract_page_data(url, custom_title=custom_title, custom_img=custom_img)
    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", urlparse(url).path.strip("/").split("/")[-1] or "pin_batch")
    sample_dir = Path(outdir) / slug
    sample_dir.mkdir(parents=True, exist_ok=True)
    is_product = "etsy" in data["domain"] or "listing" in url or "product" in url
    seo_items = generate_seo_metadata(data["title"], data.get("bullets", []), data["domain"], count, is_product=is_product)
    print(f"[*] Rendering {count} high-aesthetic vertical pins (1000x1500px) for '{data['title']}'...")
    async with get_browser_context(viewport={"width": 1000, "height": 1500}, device_scale_factor=1.5) as page:
        for i in range(count):
            tmpl_id = i % 6
            pal, fnt = PALETTES[i % len(PALETTES)], FONTS[i % len(FONTS)]
            badge = BADGES[i % len(BADGES)]
            img_url = data["images"][i % len(data["images"])]
            html_content = build_template_html(tmpl_id, data, pal, fnt, badge, img_url, i)
            await page.set_content(html_content, wait_until="load")
            await asyncio.sleep(0.3)
            png_path = sample_dir / f"pin_{i+1:02d}.png"
            await page.screenshot(path=str(png_path), full_page=False)
            seo_items[i]["Destination Link"] = url
            print(f"    -> [Template {tmpl_id}] Rendered: {png_path.name}")
    csv_path = sample_dir / "pins_schedule.csv"
    save_csv(seo_items, csv_path)
    readme = f"# Pinterest Fresh Pins Batch: {data['title']}\n\n- Source: {url}\n- Generated Pins: {count}\n- Formats: 1000x1500px PNG (2:3 Aspect Ratio)\n- Templates: 6 Distinct Layouts with Color & Font Perturbation\n- Ready for Bulk Upload via Pinterest / Tailwind / Canva.\n"
    save_markdown_report(readme, sample_dir / "README.md")
    zip_path = Path(outdir) / f"{slug}_fresh_pins.zip"
    create_zip_archive(sample_dir, zip_path)
    print(f"[+] Successfully generated sample batch:\n    Dir: {sample_dir}\n    ZIP: {zip_path}")
    return str(zip_path)

def main():
    parser = argparse.ArgumentParser(description="P2: AI Pinterest Fresh Pins Generator CLI")
    parser.add_argument("url", help="Target blog or product URL")
    parser.add_argument("--count", type=int, default=10, help="Number of pins to generate (default: 10)")
    parser.add_argument("--outdir", default="outbox/p2/samples", help="Output directory")
    parser.add_argument("--title", default="", help="Custom title override")
    parser.add_argument("--image", default="", help="Custom hero image URL override")
    args = parser.parse_args()
    asyncio.run(generate_pins(args.url, args.count, args.outdir, args.title, args.image))

if __name__ == "__main__":
    main()
