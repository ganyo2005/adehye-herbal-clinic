"""
Loads SAMPLE categories and products so you can try the website straight away.

    python manage.py seed_demo            # add sample data (safe to run twice)
    python manage.py seed_demo --remove   # delete the sample products again

Sample product images are drawn automatically. Replace them – and the products –
with the clinic's real products through Django Admin before going live.
No testimonials or contact details are created: those must be real.
"""
import math
import random
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from core.models import SiteSettings
from products.models import Category, Product

SAMPLE_MARK = "[Sample product – replace with the clinic's real product information.]"

CATEGORIES = [
    ("Herbal Creams", "Moisturising creams and skin-care made with botanical ingredients."),
    ("Body Oils & Balms", "Nourishing oils and balms for massage and dry skin."),
    ("Herbal Soaps", "Gentle cleansing bars made with traditional ingredients."),
    ("Wellness Teas", "Caffeine-free herbal infusions for everyday enjoyment."),
]

PRODUCTS = [
    # name, category, short, price, stock, featured, colours (bg, product, label), shape
    ("Shea & Moringa Body Cream", "Herbal Creams", "A rich, everyday moisturiser with shea butter and moringa.", "85.00", 40, True, ("#e7eedf", "#f4efe3", "#1e4535"), "jar"),
    ("Neem Gentle Face Cream", "Herbal Creams", "Light face cream with neem and aloe for daily care.", "120.00", 25, True, ("#dfe8da", "#ffffff", "#2c5c47"), "jar"),
    ("Cocoa Butter Skin Balm", "Body Oils & Balms", "Soothing cocoa butter balm for dry elbows, knees and heels.", "65.00", 30, True, ("#efe3d0", "#7a4e2d", "#f4efe3"), "tin"),
    ("Lemongrass Massage Oil", "Body Oils & Balms", "Warming massage oil with lemongrass and coconut oil.", "95.00", 3, True, ("#eef2dc", "#c9a54c", "#1e4535"), "bottle"),
    ("African Black Soap Bar", "Herbal Soaps", "Traditional black soap for a gentle, thorough cleanse.", "35.00", 60, False, ("#e4e0d6", "#3b3a33", "#c9a54c"), "bar"),
    ("Turmeric & Honey Soap", "Herbal Soaps", "Creamy cleansing bar with turmeric and natural honey.", "40.00", 0, False, ("#f5ead2", "#e0a43a", "#1e4535"), "bar"),
    ("Hibiscus Herbal Tea", "Wellness Teas", "A tangy, caffeine-free sobolo-style infusion. 30 tea bags.", "50.00", 50, True, ("#f3e1e1", "#8e2b3a", "#f7f2e8"), "box"),
    ("Lemongrass & Ginger Tea", "Wellness Teas", "Refreshing caffeine-free infusion of lemongrass and ginger.", "45.00", 35, False, ("#e9efdc", "#5d7a3a", "#f7f2e8"), "box"),
]

DESCRIPTION = """{short}

How to use:
Follow the directions on the label. For skin products, apply a small amount to clean skin and do a patch test first.

Ingredients:
Listed on the product label.

Precautions:
For external use only unless stated otherwise. Keep out of reach of children. Stop use if irritation occurs and consult a healthcare professional.

{mark}"""


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(size):
    for name in ("georgiab.ttf", "Georgia Bold.ttf", "DejaVuSerif-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def draw_leaf(draw, cx, cy, length, angle, colour):
    pts = []
    for i in range(0, 181, 12):
        t = math.radians(i)
        x = length * (i / 180)
        y = math.sin(t) * length * 0.28
        pts.append((x, y))
    pts += [(x, -y) for x, y in reversed(pts)]
    a = math.radians(angle)
    rot = [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    draw.polygon(rot, fill=colour)


def product_image(name, colours, shape, size=900):
    bg, body, label = (hex_rgb(c) for c in colours)
    img = Image.new("RGB", (size, size), bg)
    d = ImageDraw.Draw(img)
    # soft vignette
    for r in range(size, 0, -6):
        shade = tuple(max(0, c - int(18 * (1 - r / size))) for c in bg)
        d.ellipse([size / 2 - r, size / 2 - r, size / 2 + r, size / 2 + r], fill=shade)
    rnd = random.Random(name)
    for _ in range(7):
        draw_leaf(d, rnd.randint(40, size - 40), rnd.randint(40, size - 40), rnd.randint(110, 200),
                  rnd.randint(0, 360), (141, 165, 138))

    # shadow layer
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse([size * .25, size * .78, size * .75, size * .86], fill=(18, 48, 31, 90))
    img.paste(shadow.filter(ImageFilter.GaussianBlur(18)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)

    gold = hex_rgb("#c9a54c")
    if shape == "jar":
        d.rounded_rectangle([size * .28, size * .40, size * .72, size * .80], 40, fill=body, outline=(0, 0, 0, 0))
        d.rounded_rectangle([size * .26, size * .30, size * .74, size * .42], 24, fill=gold)
        box = [size * .31, size * .50, size * .69, size * .70]
    elif shape == "tin":
        d.ellipse([size * .22, size * .62, size * .78, size * .80], fill=body)
        d.rectangle([size * .22, size * .50, size * .78, size * .71], fill=body)
        d.ellipse([size * .22, size * .40, size * .78, size * .58], fill=gold)
        box = [size * .30, size * .55, size * .70, size * .70]
    elif shape == "bottle":
        d.rounded_rectangle([size * .42, size * .14, size * .58, size * .30], 12, fill=hex_rgb("#1e4535"))
        d.rounded_rectangle([size * .45, size * .26, size * .55, size * .36], 8, fill=body)
        d.rounded_rectangle([size * .32, size * .34, size * .68, size * .82], 60, fill=body)
        box = [size * .35, size * .50, size * .65, size * .70]
    elif shape == "bar":
        d.rounded_rectangle([size * .20, size * .50, size * .80, size * .78], 50, fill=body)
        d.rounded_rectangle([size * .25, size * .40, size * .75, size * .55], 30, fill=tuple(min(255, c + 25) for c in body))
        box = [size * .28, size * .56, size * .72, size * .72]
    else:  # box
        d.polygon([(size * .30, size * .28), (size * .62, size * .22), (size * .74, size * .30), (size * .42, size * .36)], fill=gold)
        d.polygon([(size * .30, size * .28), (size * .42, size * .36), (size * .42, size * .84), (size * .30, size * .76)],
                  fill=tuple(max(0, c - 35) for c in body))
        d.polygon([(size * .42, size * .36), (size * .74, size * .30), (size * .74, size * .78), (size * .42, size * .84)], fill=body)
        box = [size * .45, size * .45, size * .71, size * .70]

    # label – sized to fit the wrapped product name
    words = name.split()
    lines, line = [], ""
    for w in words:
        test = (line + " " + w).strip()
        if len(test) > 14 and line:
            lines.append(line)
            line = w
        else:
            line = test
    lines.append(line)
    lines = lines[:3]
    needed = size * (.075 + .042 * len(lines))
    centre_y = (box[1] + box[3]) / 2
    box = [box[0] - size * .02, centre_y - needed / 2, box[2] + size * .02, centre_y + needed / 2]
    d.rounded_rectangle(box, 14, fill=label)
    if label == gold:
        gold = body
    text_colour = body if sum(label) < 380 else hex_rgb("#1e4535")
    if text_colour == label:
        text_colour = (255, 255, 255)
    f_small = font(int(size * .022))
    f_main = font(int(size * .036))
    cx = (box[0] + box[2]) / 2
    d.text((cx, box[1] + size * .035), "ADEHYE", font=f_small, fill=gold, anchor="mm")
    y = box[1] + size * .075
    for ln in lines:
        d.text((cx, y), ln, font=f_main, fill=text_colour, anchor="mm")
        y += size * .042

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=86, optimize=True)
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Add sample categories and products for trying out the website."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete the sample products created by this command.")

    def handle(self, *args, **opts):
        if opts["remove"]:
            qs = Product.objects.filter(description__contains=SAMPLE_MARK)
            n = qs.count()
            for p in qs:
                if p.order_items.exists():
                    p.is_active = False  # keep order history intact
                    p.save()
                else:
                    p.delete()
            self.stdout.write(self.style.SUCCESS(f"Removed or hid {n} sample product(s)."))
            return

        SiteSettings.load()
        cats = {}
        for i, (name, desc) in enumerate(CATEGORIES):
            cats[name], _ = Category.objects.get_or_create(name=name, defaults={"description": desc, "sort_order": i})

        created = 0
        for name, cat, short, price, stock, featured, colours, shape in PRODUCTS:
            if Product.objects.filter(name=name).exists():
                continue
            p = Product(
                name=name, category=cats[cat], short_description=short,
                description=DESCRIPTION.format(short=short, mark=SAMPLE_MARK),
                price=Decimal(price), stock=stock, is_featured=featured, is_active=True,
            )
            p.image.save(f"{p.name.lower().replace(' ', '-').replace('&', 'and')}.jpg",
                         product_image(name, colours, shape), save=False)
            p.save()
            created += 1

        self.stdout.write(self.style.SUCCESS(
            f"Sample data ready: {len(cats)} categories, {created} new product(s). "
            "Replace them with real products in Django Admin before launch."
        ))
