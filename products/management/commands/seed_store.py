from decimal import Decimal
from io import BytesIO
from pathlib import Path
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFilter
from products.models import Category, Product, ProductImage


def _create_studio_image(size, bg_top, bg_bottom, shape, primary, accent):
    width, height = size
    img = Image.new('RGB', (width, height), bg_top)
    draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / max(1, height - 1)
        r = int(bg_top[0] * (1 - t) + bg_bottom[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bottom[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bottom[2] * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    pedestal_y = int(height * 0.74)
    draw.rectangle([0, pedestal_y, width, height], fill=(bg_bottom[0] - 8, bg_bottom[1] - 8, bg_bottom[2] - 8))
    draw.line([(0, pedestal_y), (width, pedestal_y)], fill=(220, 220, 220), width=2)

    shadow_layer = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    cx = width // 2
    sdraw.ellipse(
        [cx - int(width * 0.24), pedestal_y - 12, cx + int(width * 0.24), pedestal_y + 18],
        fill=(23, 23, 23, 45),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=12))
    img = Image.alpha_composite(img.convert('RGBA'), shadow_layer).convert('RGB')
    draw = ImageDraw.Draw(img)

    if shape == 'vase':
        draw.rounded_rectangle([cx - 72, int(height * 0.36), cx + 72, pedestal_y], radius=44, fill=primary)
        draw.rectangle([cx - 30, int(height * 0.24), cx + 30, int(height * 0.40)], fill=primary)
        draw.ellipse([cx - 34, int(height * 0.22), cx + 34, int(height * 0.27)], fill=accent)
    elif shape == 'lamp':
        draw.rectangle([cx - 8, int(height * 0.40), cx + 8, pedestal_y - 10], fill=accent)
        draw.rounded_rectangle([cx - 56, pedestal_y - 22, cx + 56, pedestal_y], radius=8, fill=accent)
        draw.polygon(
            [
                (cx - 105, int(height * 0.42)),
                (cx + 105, int(height * 0.42)),
                (cx + 70, int(height * 0.20)),
                (cx - 70, int(height * 0.20)),
            ],
            fill=primary,
        )
    elif shape == 'textile':
        draw.rounded_rectangle([cx - 130, int(height * 0.32), cx + 130, pedestal_y - 4], radius=16, fill=primary)
        for offset in range(-90, 100, 30):
            draw.line([(cx + offset, int(height * 0.34)), (cx + offset, pedestal_y - 8)], fill=accent, width=4)
    elif shape == 'bag':
        draw.arc([cx - 56, int(height * 0.20), cx + 56, int(height * 0.42)], 180, 360, fill=accent, width=10)
        draw.rounded_rectangle([cx - 115, int(height * 0.32), cx + 115, pedestal_y], radius=22, fill=primary)
        draw.line([(cx - 115, int(height * 0.44)), (cx + 115, int(height * 0.44))], fill=accent, width=4)
    elif shape == 'headphones':
        draw.arc([cx - 95, int(height * 0.22), cx + 95, int(height * 0.56)], 180, 360, fill=primary, width=16)
        draw.rounded_rectangle([cx - 112, int(height * 0.40), cx - 70, int(height * 0.62)], radius=18, fill=accent)
        draw.rounded_rectangle([cx + 70, int(height * 0.40), cx + 112, int(height * 0.62)], radius=18, fill=accent)
    elif shape == 'watch':
        draw.rounded_rectangle([cx - 30, int(height * 0.20), cx + 30, pedestal_y], radius=14, fill=accent)
        draw.rounded_rectangle([cx - 58, int(height * 0.36), cx + 58, int(height * 0.60)], radius=24, fill=primary)
        draw.ellipse([cx - 34, int(height * 0.41), cx + 34, int(height * 0.55)], fill=(240, 240, 240))
    else:
        draw.rounded_rectangle([cx - 135, int(height * 0.34), cx - 10, pedestal_y], radius=36, fill=primary)
        draw.rounded_rectangle([cx + 15, int(height * 0.46), cx + 135, pedestal_y], radius=18, fill=accent)
        draw.ellipse([cx - 25, int(height * 0.25), cx + 45, int(height * 0.35)], fill=(201, 169, 110))

    buf = BytesIO()
    img.save(buf, format='PNG', optimize=True)
    return buf.getvalue()


class Command(BaseCommand):
    help = 'Seed Aura Store categories, sample products, and studio images.'

    def handle(self, *args, **options):
        static_images_dir = Path(settings.BASE_DIR) / 'static' / 'images'
        static_images_dir.mkdir(parents=True, exist_ok=True)

        (static_images_dir / 'hero-editorial.png').write_bytes(
            _create_studio_image((1080, 810), (247, 247, 247), (233, 233, 233), 'editorial', (38, 38, 38), (201, 169, 110))
        )
        (static_images_dir / 'placeholder-product.png').write_bytes(
            _create_studio_image((800, 900), (247, 247, 247), (235, 235, 235), 'editorial', (115, 115, 115), (201, 169, 110))
        )

        categories_data = [
            {
                'name': 'Electronics & Audio',
                'description': 'Precision wireless headphones, tactile keyboards, and minimalist smart wearables.',
                'shape': 'headphones',
                'primary': (32, 32, 32),
                'accent': (201, 169, 110),
            },
            {
                'name': 'Home & Living',
                'description': 'Sculptural ceramics, warm desk lighting, and woven everyday textiles.',
                'shape': 'vase',
                'primary': (186, 176, 162),
                'accent': (120, 110, 98),
            },
            {
                'name': 'Lighting',
                'description': 'Architectural table lamps and ambient fixtures for calm workspaces.',
                'shape': 'lamp',
                'primary': (236, 228, 214),
                'accent': (176, 142, 86),
            },
            {
                'name': 'Bags & Accessories',
                'description': 'Full-grain leather totes, weekend carryalls, and travel organizers.',
                'shape': 'bag',
                'primary': (86, 62, 44),
                'accent': (38, 28, 22),
            },
        ]

        categories = {}
        for info in categories_data:
            cat, _ = Category.objects.update_or_create(
                name=info['name'],
                defaults={'description': info['description']},
            )
            if not cat.image:
                raw = _create_studio_image((800, 600), (247, 247, 247), (234, 234, 234), info['shape'], info['primary'], info['accent'])
                cat.image.save(f'{cat.slug}.png', ContentFile(raw), save=True)
            categories[cat.name] = cat

        products_data = [
            {
                'category': 'Electronics & Audio',
                'name': 'Aura Studio Wireless Headphones',
                'description': 'Active noise-canceling over-ear headphones featuring 40-hour battery life, plush memory foam earcups, and crisp studio tuning.',
                'price': Decimal('199.00'),
                'discount_price': Decimal('169.00'),
                'stock_quantity': 16,
                'rating': Decimal('4.9'),
                'review_count': 124,
                'sales_count': 180,
                'is_featured': True,
                'shape': 'headphones',
                'primary': (28, 28, 28),
                'accent': (201, 169, 110),
            },
            {
                'category': 'Electronics & Audio',
                'name': 'Horizon Minimalist Smartwatch',
                'description': 'Brushed stainless steel smartwatch with AMOLED sapphire display, fitness & sleep tracking, and 10-day battery.',
                'price': Decimal('240.00'),
                'discount_price': None,
                'stock_quantity': 11,
                'rating': Decimal('4.7'),
                'review_count': 86,
                'sales_count': 95,
                'is_featured': True,
                'shape': 'watch',
                'primary': (40, 40, 40),
                'accent': (115, 115, 115),
            },
            {
                'category': 'Electronics & Audio',
                'name': 'Krono Compact Wireless Speaker',
                'description': 'Room-filling 360-degree acoustic speaker wrapped in acoustic wool fabric with USB-C fast charging.',
                'price': Decimal('145.00'),
                'discount_price': Decimal('119.00'),
                'stock_quantity': 0,
                'rating': Decimal('4.6'),
                'review_count': 42,
                'sales_count': 71,
                'is_featured': False,
                'shape': 'headphones',
                'primary': (70, 70, 70),
                'accent': (201, 169, 110),
            },
            {
                'category': 'Home & Living',
                'name': 'Travertine Ceramic Vase',
                'description': 'Wheel-thrown matte stoneware vase finished in natural travertine mineral glaze for dining tables and shelves.',
                'price': Decimal('78.00'),
                'discount_price': Decimal('64.00'),
                'stock_quantity': 22,
                'rating': Decimal('4.8'),
                'review_count': 63,
                'sales_count': 142,
                'is_featured': True,
                'shape': 'vase',
                'primary': (196, 186, 172),
                'accent': (138, 126, 110),
            },
            {
                'category': 'Home & Living',
                'name': 'Belgian Flax Linen Throw',
                'description': 'Stone-washed 100% European flax linen throw blanket with breathable drape and hand-knotted fringe.',
                'price': Decimal('125.00'),
                'discount_price': None,
                'stock_quantity': 14,
                'rating': Decimal('4.9'),
                'review_count': 98,
                'sales_count': 155,
                'is_featured': False,
                'shape': 'textile',
                'primary': (212, 202, 188),
                'accent': (164, 148, 128),
            },
            {
                'category': 'Home & Living',
                'name': 'Nordic Stoneware Pitcher',
                'description': 'Minimalist glazed ceramic pitcher suitable for table water service or fresh floral arrangements.',
                'price': Decimal('56.00'),
                'discount_price': None,
                'stock_quantity': 19,
                'rating': Decimal('4.5'),
                'review_count': 31,
                'sales_count': 64,
                'is_featured': False,
                'shape': 'vase',
                'primary': (218, 214, 208),
                'accent': (145, 138, 128),
            },
            {
                'category': 'Lighting',
                'name': 'Brushed Brass Atelier Lamp',
                'description': 'Architectural table lamp crafted in solid brushed brass with a warm linen diffuser and weighted base.',
                'price': Decimal('210.00'),
                'discount_price': Decimal('179.00'),
                'stock_quantity': 9,
                'rating': Decimal('5.0'),
                'review_count': 54,
                'sales_count': 110,
                'is_featured': True,
                'shape': 'lamp',
                'primary': (238, 230, 216),
                'accent': (184, 146, 86),
            },
            {
                'category': 'Lighting',
                'name': 'Alabaster Dome Desk Light',
                'description': 'Softly diffused alabaster shade paired with a matte black steel stem for evening reading and focus.',
                'price': Decimal('265.00'),
                'discount_price': None,
                'stock_quantity': 7,
                'rating': Decimal('4.8'),
                'review_count': 29,
                'sales_count': 48,
                'is_featured': False,
                'shape': 'lamp',
                'primary': (244, 240, 232),
                'accent': (34, 34, 34),
            },
            {
                'category': 'Lighting',
                'name': 'Warm Glow Bedside Sconce',
                'description': 'Compact dimmable bedside lamp featuring warm 2700K illumination and a minimalist metal silhouette.',
                'price': Decimal('135.00'),
                'discount_price': Decimal('115.00'),
                'stock_quantity': 15,
                'rating': Decimal('4.6'),
                'review_count': 37,
                'sales_count': 52,
                'is_featured': False,
                'shape': 'lamp',
                'primary': (225, 216, 200),
                'accent': (120, 96, 66),
            },
            {
                'category': 'Bags & Accessories',
                'name': 'Mercer Full-Grain Leather Tote',
                'description': 'Vegetable-tanned leather work tote with a padded 15-inch laptop sleeve and solid brass hardware.',
                'price': Decimal('245.00'),
                'discount_price': None,
                'stock_quantity': 12,
                'rating': Decimal('4.9'),
                'review_count': 77,
                'sales_count': 130,
                'is_featured': False,
                'shape': 'bag',
                'primary': (102, 68, 44),
                'accent': (48, 32, 22),
            },
            {
                'category': 'Bags & Accessories',
                'name': 'Noir Weekender Carryall',
                'description': 'Spacious overnight travel duffle in pebble-grain black leather with reinforced bridle handles.',
                'price': Decimal('320.00'),
                'discount_price': Decimal('279.00'),
                'stock_quantity': 6,
                'rating': Decimal('4.8'),
                'review_count': 41,
                'sales_count': 69,
                'is_featured': False,
                'shape': 'bag',
                'primary': (34, 34, 34),
                'accent': (201, 169, 110),
            },
            {
                'category': 'Bags & Accessories',
                'name': 'Sandstone Tech & Travel Folio',
                'description': 'Slim organizer crafted from smooth calfskin leather with dedicated pockets for passport, cards, and cables.',
                'price': Decimal('95.00'),
                'discount_price': None,
                'stock_quantity': 20,
                'rating': Decimal('4.7'),
                'review_count': 49,
                'sales_count': 88,
                'is_featured': False,
                'shape': 'bag',
                'primary': (174, 148, 118),
                'accent': (96, 78, 58),
            },
        ]

        created_count = 0
        for p in products_data:
            cat = categories[p['category']]
            product, created = Product.objects.update_or_create(
                name=p['name'],
                defaults={
                    'category': cat,
                    'description': p['description'],
                    'price': p['price'],
                    'discount_price': p['discount_price'],
                    'stock_quantity': p['stock_quantity'],
                    'rating': p['rating'],
                    'review_count': p['review_count'],
                    'sales_count': p['sales_count'],
                    'is_featured': p['is_featured'],
                    'is_active': True,
                },
            )
            if not product.image:
                raw = _create_studio_image((800, 900), (247, 247, 247), (232, 232, 232), p['shape'], p['primary'], p['accent'])
                product.image.save(f'{product.slug}.png', ContentFile(raw), save=True)
            if not product.gallery_images.exists():
                alt_raw = _create_studio_image((800, 900), (240, 240, 240), (222, 222, 222), p['shape'], p['accent'], p['primary'])
                gi = ProductImage(product=product, alt_text=f'{product.name} alternate view')
                gi.image.save(f'{product.slug}-alt.png', ContentFile(alt_raw), save=True)
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {len(categories)} categories and {len(products_data)} products ({created_count} newly created).'
            )
        )
