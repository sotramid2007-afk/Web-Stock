"""
VoltStock Seed Script
Populates the database with realistic Electronics Retail & Tech Accessories inventory:
- 2 users (Admin & Staff)
- 6 categories
- 5 suppliers
- 15 sample stock items (In Stock, Low Stock, and Out of Stock) with local SVG thumbnails
- 30 days of realistic stock movement history (Stock In, Stock Out, Adjustments)

Usage:
    python seed.py          # Seeds only if database is empty
    python seed.py --reset  # Drops and recreates all tables with fresh sample data
"""

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import Category, Item, StockMovement, Supplier, User
from app.security import hash_password

IMAGES_DIR = Path(__file__).resolve().parent / "app" / "static" / "images"


def _make_product_svg(bg_from: str, bg_to: str, accent: str, glyph_svg: str, tag: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg_from}"/>
      <stop offset="100%" stop-color="{bg_to}"/>
    </linearGradient>
  </defs>
  <rect width="120" height="120" rx="22" fill="url(#g)"/>
  <circle cx="96" cy="24" r="28" fill="{accent}" fill-opacity="0.16"/>
  <g stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" fill="none">
    {glyph_svg}
  </g>
  <text x="60" y="106" text-anchor="middle" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="1.2" fill="#ffffff" fill-opacity="0.88">{tag}</text>
</svg>
"""


SVG_CATALOG = {
    "laptop.svg": (
        "#312e81",
        "#4f46e5",
        "#818cf8",
        '<rect x="26" y="28" width="68" height="44" rx="5"/><path d="M18 78h84l-5 8H23z"/>',
        "LAPTOP",
    ),
    "mini-pc.svg": (
        "#1e3a8a",
        "#2563eb",
        "#60a5fa",
        '<rect x="24" y="42" width="72" height="30" rx="7"/><circle cx="82" cy="57" r="3" fill="#fff"/><line x1="34" y1="57" x2="62" y2="57"/>',
        "WORKSTATION",
    ),
    "monitor.svg": (
        "#0f172a",
        "#334155",
        "#38bdf8",
        '<rect x="22" y="24" width="76" height="48" rx="5"/><line x1="60" y1="72" x2="60" y2="85"/><line x1="42" y1="85" x2="78" y2="85"/>',
        "4K DISPLAY",
    ),
    "monitor-arm.svg": (
        "#1e293b",
        "#475569",
        "#94a3b8",
        '<rect x="52" y="22" width="44" height="28" rx="4"/><path d="M52 36H34v44"/><line x1="22" y1="80" x2="54" y2="80"/>',
        "MOUNT",
    ),
    "keyboard.svg": (
        "#3b0764",
        "#7e22ce",
        "#c084fc",
        '<rect x="18" y="38" width="84" height="38" rx="6"/><path d="M28 50h6M42 50h6M56 50h6M70 50h6M84 50h6M32 64h56"/>',
        "MECHANICAL",
    ),
    "mouse.svg": (
        "#4c1d95",
        "#6d28d9",
        "#a78bfa",
        '<rect x="40" y="22" width="40" height="62" rx="20"/><line x1="60" y1="32" x2="60" y2="46"/>',
        "WIRELESS",
    ),
    "headphones.svg": (
        "#701a75",
        "#c026d3",
        "#f0abfc",
        '<path d="M28 62V52a32 32 0 0 1 64 0v10"/><rect x="22" y="58" width="14" height="24" rx="5"/><rect x="84" y="58" width="14" height="24" rx="5"/>',
        "ANC AUDIO",
    ),
    "microphone.svg": (
        "#831843",
        "#db2777",
        "#f472b6",
        '<rect x="46" y="22" width="28" height="40" rx="14"/><path d="M34 52a26 26 0 0 0 52 0"/><line x1="60" y1="78" x2="60" y2="88"/><line x1="46" y1="88" x2="74" y2="88"/>',
        "STUDIO MIC",
    ),
    "router.svg": (
        "#064e3b",
        "#059669",
        "#34d399",
        '<rect x="22" y="56" width="76" height="24" rx="6"/><line x1="36" y1="56" x2="28" y2="28"/><line x1="84" y1="56" x2="92" y2="28"/><circle cx="40" cy="68" r="2.5" fill="#fff"/><circle cx="52" cy="68" r="2.5" fill="#fff"/>',
        "WI-FI 7",
    ),
    "switch.svg": (
        "#134e4a",
        "#0d9488",
        "#2dd4bf",
        '<rect x="18" y="42" width="84" height="32" rx="5"/><rect x="28" y="52" width="10" height="12" rx="1"/><rect x="44" y="52" width="10" height="12" rx="1"/><rect x="60" y="52" width="10" height="12" rx="1"/><rect x="76" y="52" width="16" height="12" rx="1"/>',
        "POE SWITCH",
    ),
    "ssd.svg": (
        "#0c4a6e",
        "#0284c7",
        "#38bdf8",
        '<rect x="24" y="36" width="72" height="38" rx="6"/><line x1="34" y1="48" x2="64" y2="48"/><line x1="34" y1="58" x2="52" y2="58"/><circle cx="82" cy="55" r="4"/>',
        "NVME SSD",
    ),
    "ram.svg": (
        "#164e63",
        "#0891b2",
        "#22d3ee",
        '<rect x="18" y="38" width="84" height="34" rx="4"/><rect x="26" y="46" width="14" height="18" rx="1"/><rect x="46" y="46" width="14" height="18" rx="1"/><rect x="66" y="46" width="14" height="18" rx="1"/><line x1="28" y1="78" x2="92" y2="78"/>',
        "DDR5 RAM",
    ),
    "dock.svg": (
        "#78350f",
        "#d97706",
        "#fbbf24",
        '<rect x="20" y="44" width="80" height="28" rx="6"/><circle cx="34" cy="58" r="3"/><rect x="46" y="54" width="14" height="8" rx="2"/><rect x="68" y="54" width="18" height="8" rx="2"/>',
        "TB4 DOCK",
    ),
    "charger.svg": (
        "#7c2d12",
        "#ea580c",
        "#fb923c",
        '<rect x="34" y="26" width="52" height="58" rx="10"/><path d="M62 38L50 56h12l-4 16 14-18H60z"/>',
        "GAN 140W",
    ),
    "cable.svg": (
        "#7f1d1d",
        "#dc2626",
        "#f87171",
        '<circle cx="60" cy="54" r="24"/><circle cx="60" cy="54" r="12"/><path d="M84 54h12v14"/>',
        "CAT6A SPOOL",
    ),
}


def generate_product_svgs():
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (c1, c2, accent, glyph, tag) in SVG_CATALOG.items():
        svg_path = IMAGES_DIR / filename
        svg_path.write_text(_make_product_svg(c1, c2, accent, glyph, tag), encoding="utf-8")


def seed_database(reset: bool = False, extra_items: int = 0):
    generate_product_svgs()

    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        existing_user = db.execute(select(User).limit(1)).scalar_one_or_none()
        if existing_user and not reset:
            print("Database already contains data. Run with --reset to recreate sample data.")
            return

        # 1. Users
        admin = User(
            username="admin",
            email="admin@voltstock.io",
            password_hash=hash_password("Admin123!"),
            role="admin",
        )
        staff = User(
            username="staff",
            email="staff@voltstock.io",
            password_hash=hash_password("Staff123!"),
            role="staff",
        )
        db.add_all([admin, staff])
        db.flush()

        # 2. Categories
        categories_data = [
            ("Laptops & Workstations", "Business ultrabooks, mobile workstations, and compact desktop systems."),
            ("Displays & Monitors", "4K UHD monitors, studio reference displays, and ergonomic mounts."),
            ("Audio & Peripherals", "Mechanical keyboards, ergonomic mice, ANC headsets, and studio microphones."),
            ("Networking & Cloud", "Enterprise Wi-Fi 7 routers, managed PoE+ switches, and fiber gear."),
            ("Storage & Memory", "PCIe Gen4/Gen5 NVMe SSDs, NAS drives, and DDR5 memory kits."),
            ("Power & Accessories", "Thunderbolt docks, GaN fast chargers, bulk cabling, and power adapters."),
        ]
        categories = {}
        for name, desc in categories_data:
            cat = Category(name=name, description=desc)
            db.add(cat)
            db.flush()
            categories[name] = cat

        # 3. Suppliers
        suppliers_data = [
            (
                "Apex Silicon Distribution",
                "Marcus Vance",
                "+1 (408) 555-0192",
                "orders@apexsilicon.io",
                "2450 Innovation Way, San Jose, CA 95134",
            ),
            (
                "NovaDisplay Technologies",
                "Elena Rostova",
                "+1 (206) 555-0148",
                "supply@novadisplay.com",
                "810 Harbor Industrial Pkwy, Seattle, WA 98104",
            ),
            (
                "Nordic Acoustics Supply Co.",
                "Henrik Lindqvist",
                "+1 (512) 555-0174",
                "b2b@nordicacoustics.co",
                "1205 Congress Tech Park, Austin, TX 78701",
            ),
            (
                "Pacific Link Hardware",
                "Mei-Ling Chen",
                "+1 (503) 555-0136",
                "wholesale@pacificlinkhw.com",
                "4900 Columbia Commerce Blvd, Portland, OR 97218",
            ),
            (
                "VoltGrid Components Ltd.",
                "Devon Brooks",
                "+1 (312) 555-0165",
                "dispatch@voltgridcomp.com",
                "775 West Fulton Logistics Dr, Chicago, IL 60661",
            ),
        ]
        suppliers = {}
        for name, contact, phone, email, address in suppliers_data:
            sup = Supplier(
                name=name,
                contact_name=contact,
                phone=phone,
                email=email,
                address=address,
            )
            db.add(sup)
            db.flush()
            suppliers[name] = sup

        # 4. 15 Realistic Sample Stock Items (Electronics Retail & Tech Accessories)
        now = datetime.now(timezone.utc)
        items_data = [
            # In Stock (9 items)
            {
                "sku": "VS-LAP-001",
                "name": 'AeroBook Pro 14" Ultrabook (M-Series, 16GB/512GB)',
                "category": "Laptops & Workstations",
                "supplier": "Apex Silicon Distribution",
                "cost_price": Decimal("980.00"),
                "selling_price": Decimal("1399.00"),
                "quantity": 24,
                "reorder_level": 8,
                "unit": "pcs",
                "image_url": "/static/images/laptop.svg",
            },
            {
                "sku": "VS-WRK-002",
                "name": "CubeCore i9 Compact Mini Workstation (32GB/1TB)",
                "category": "Laptops & Workstations",
                "supplier": "Apex Silicon Distribution",
                "cost_price": Decimal("640.00"),
                "selling_price": Decimal("899.00"),
                "quantity": 18,
                "reorder_level": 6,
                "unit": "pcs",
                "image_url": "/static/images/mini-pc.svg",
            },
            {
                "sku": "VS-DSP-003",
                "name": 'Lumina 27" 4K IPS USB-C Studio Monitor',
                "category": "Displays & Monitors",
                "supplier": "NovaDisplay Technologies",
                "cost_price": Decimal("325.00"),
                "selling_price": Decimal("499.00"),
                "quantity": 31,
                "reorder_level": 10,
                "unit": "pcs",
                "image_url": "/static/images/monitor.svg",
            },
            {
                "sku": "VS-AUD-004",
                "name": "TactilePro 75% Hot-Swap Mechanical Keyboard",
                "category": "Audio & Peripherals",
                "supplier": "Nordic Acoustics Supply Co.",
                "cost_price": Decimal("72.50"),
                "selling_price": Decimal("129.00"),
                "quantity": 46,
                "reorder_level": 15,
                "unit": "pcs",
                "image_url": "/static/images/keyboard.svg",
            },
            {
                "sku": "VS-AUD-005",
                "name": "PrecisionGlide Wireless Ergonomic Mouse",
                "category": "Audio & Peripherals",
                "supplier": "Nordic Acoustics Supply Co.",
                "cost_price": Decimal("38.00"),
                "selling_price": Decimal("79.00"),
                "quantity": 64,
                "reorder_level": 20,
                "unit": "pcs",
                "image_url": "/static/images/mouse.svg",
            },
            {
                "sku": "VS-NET-006",
                "name": "HyperMesh Tri-Band Wi-Fi 7 Pro Router",
                "category": "Networking & Cloud",
                "supplier": "Pacific Link Hardware",
                "cost_price": Decimal("165.00"),
                "selling_price": Decimal("279.00"),
                "quantity": 22,
                "reorder_level": 8,
                "unit": "pcs",
                "image_url": "/static/images/router.svg",
            },
            {
                "sku": "VS-STR-007",
                "name": "VelocityX 2TB PCIe Gen4 NVMe M.2 SSD",
                "category": "Storage & Memory",
                "supplier": "Apex Silicon Distribution",
                "cost_price": Decimal("104.00"),
                "selling_price": Decimal("169.00"),
                "quantity": 52,
                "reorder_level": 15,
                "unit": "pcs",
                "image_url": "/static/images/ssd.svg",
            },
            {
                "sku": "VS-PWR-008",
                "name": "VoltCharge 140W 4-Port GaN USB-C Charger (Case of 10)",
                "category": "Power & Accessories",
                "supplier": "VoltGrid Components Ltd.",
                "cost_price": Decimal("340.00"),
                "selling_price": Decimal("590.00"),
                "quantity": 19,
                "reorder_level": 6,
                "unit": "box",
                "image_url": "/static/images/charger.svg",
            },
            {
                "sku": "VS-DSP-009",
                "name": "ErgoFlex Dual Gas-Spring Monitor Arm Kit",
                "category": "Displays & Monitors",
                "supplier": "NovaDisplay Technologies",
                "cost_price": Decimal("54.00"),
                "selling_price": Decimal("109.00"),
                "quantity": 28,
                "reorder_level": 10,
                "unit": "set",
                "image_url": "/static/images/monitor-arm.svg",
            },
            # Low Stock (4 items: 0 < quantity <= reorder_level)
            {
                "sku": "VS-AUD-010",
                "name": "SilentWave ANC Studio Wireless Headphones",
                "category": "Audio & Peripherals",
                "supplier": "Nordic Acoustics Supply Co.",
                "cost_price": Decimal("145.00"),
                "selling_price": Decimal("269.00"),
                "quantity": 5,
                "reorder_level": 12,
                "unit": "pcs",
                "image_url": "/static/images/headphones.svg",
            },
            {
                "sku": "VS-NET-011",
                "name": "NetCore 24-Port Managed PoE+ Gigabit Switch",
                "category": "Networking & Cloud",
                "supplier": "Pacific Link Hardware",
                "cost_price": Decimal("210.00"),
                "selling_price": Decimal("349.00"),
                "quantity": 4,
                "reorder_level": 8,
                "unit": "pcs",
                "image_url": "/static/images/switch.svg",
            },
            {
                "sku": "VS-STR-012",
                "name": "HyperClock 64GB (2x32GB) DDR5-6000 Memory Kit",
                "category": "Storage & Memory",
                "supplier": "Apex Silicon Distribution",
                "cost_price": Decimal("148.00"),
                "selling_price": Decimal("239.00"),
                "quantity": 6,
                "reorder_level": 10,
                "unit": "box",
                "image_url": "/static/images/ram.svg",
            },
            {
                "sku": "VS-PWR-013",
                "name": "Shielded Cat6A Bulk Copper Ethernet Cable Spool",
                "category": "Power & Accessories",
                "supplier": "VoltGrid Components Ltd.",
                "cost_price": Decimal("68.00"),
                "selling_price": Decimal("118.00"),
                "quantity": 7,
                "reorder_level": 12,
                "unit": "kg",
                "image_url": "/static/images/cable.svg",
            },
            # Out of Stock (2 items: quantity == 0)
            {
                "sku": "VS-PWR-014",
                "name": "OmniHub Thunderbolt 4 12-in-1 Pro Docking Station",
                "category": "Power & Accessories",
                "supplier": "VoltGrid Components Ltd.",
                "cost_price": Decimal("155.00"),
                "selling_price": Decimal("279.00"),
                "quantity": 0,
                "reorder_level": 10,
                "unit": "pcs",
                "image_url": "/static/images/dock.svg",
            },
            {
                "sku": "VS-AUD-015",
                "name": "VoxCast XLR/USB Dynamic Broadcast Microphone",
                "category": "Audio & Peripherals",
                "supplier": "Nordic Acoustics Supply Co.",
                "cost_price": Decimal("112.00"),
                "selling_price": Decimal("199.00"),
                "quantity": 0,
                "reorder_level": 8,
                "unit": "pcs",
                "image_url": "/static/images/microphone.svg",
            },
        ]

        items_by_sku = {}
        for idx, data in enumerate(items_data):
            item = Item(
                sku=data["sku"],
                name=data["name"],
                category_id=categories[data["category"]].id,
                supplier_id=suppliers[data["supplier"]].id,
                cost_price=data["cost_price"],
                selling_price=data["selling_price"],
                quantity=data["quantity"],
                reorder_level=data["reorder_level"],
                unit=data["unit"],
                image_url=data["image_url"],
                updated_at=now - timedelta(hours=idx * 5 + 1),
            )
            db.add(item)
            db.flush()
            items_by_sku[item.sku] = item

        # 5. Realistic 30-Day Stock Movement History
        # (days_ago, sku, user, type, delta, note)
        movements_seed = [
            (28, "VS-LAP-001", admin, "stock_in", 20, "PO #4801 Q4 restock from Apex Silicon"),
            (27, "VS-DSP-003", admin, "stock_in", 25, "PO #4804 display pallet received"),
            (26, "VS-AUD-004", staff, "stock_in", 35, "Initial seasonal keyboard shipment"),
            (25, "VS-AUD-005", staff, "stock_in", 50, "Bulk wireless mouse restock"),
            (24, "VS-STR-007", admin, "stock_in", 40, "NVMe Gen4 promotion stock arrival"),
            (23, "VS-LAP-001", staff, "stock_out", -6, "Corporate order #2041 dispatched to FinTech client"),
            (22, "VS-AUD-010", staff, "stock_out", -8, "Retail store replenishment dispatch"),
            (21, "VS-NET-006", admin, "stock_in", 18, "Wi-Fi 7 launch allocation received"),
            (20, "VS-PWR-014", staff, "stock_out", -7, "B2B office docking station rollout"),
            (19, "VS-DSP-003", staff, "stock_out", -9, "Design agency bulk order #2058"),
            (18, "VS-PWR-008", admin, "stock_in", 15, "GaN 140W charger cases received - PO #4819"),
            (17, "VS-AUD-015", staff, "stock_out", -6, "Podcast studio bundle order fulfilled"),
            (16, "VS-AUD-004", staff, "stock_out", -11, "E-commerce weekend flash sale fulfillment"),
            (15, "VS-STR-012", admin, "stock_in", 12, "DDR5 memory kits received from Apex Silicon"),
            (14, "VS-NET-011", staff, "stock_out", -5, "Branch office network upgrade dispatch"),
            (13, "VS-AUD-005", staff, "stock_out", -14, "Weekly online retail orders"),
            (12, "VS-DSP-009", admin, "stock_in", 20, "Monitor arm restock from NovaDisplay"),
            (11, "VS-PWR-013", staff, "stock_out", -8, "Structured cabling contractor pickup"),
            (10, "VS-STR-007", staff, "adjustment", -2, "Cycle count audit: 2 units damaged in transit"),
            (9, "VS-WRK-002", admin, "stock_in", 14, "Mini workstation shipment PO #4832"),
            (8, "VS-PWR-014", staff, "stock_out", -5, "Final units shipped for Order #2099"),
            (7, "VS-AUD-010", staff, "stock_out", -6, "High-volume holiday pre-order dispatch"),
            (6, "VS-LAP-001", admin, "stock_in", 15, "Express air freight restock PO #4840"),
            (5, "VS-STR-012", staff, "stock_out", -6, "Workstation build orders fulfilled"),
            (4, "VS-AUD-015", staff, "stock_out", -4, "Sold out during creator bundle promo"),
            (3, "VS-DSP-003", staff, "adjustment", 2, "Warehouse bin audit found 2 unopened return units"),
            (3, "VS-NET-006", staff, "stock_out", -5, "Managed IT partner fulfillment"),
            (2, "VS-STR-007", admin, "stock_in", 22, "Restock shipment PO #4851 checked in"),
            (2, "VS-AUD-004", staff, "stock_out", -7, "Retail checkout & online orders"),
            (1, "VS-PWR-008", staff, "stock_out", -4, "Enterprise travel kit dispatch"),
            (1, "VS-NET-011", staff, "adjustment", -1, "QA bench unit moved to RMA warranty"),
            (0, "VS-LAP-001", staff, "stock_out", -3, "Same-day courier delivery #2144"),
            (0, "VS-AUD-005", admin, "stock_in", 20, "Morning receiving dock check-in PO #4862"),
        ]

        for idx, (days_ago, sku, user_obj, mtype, delta, note) in enumerate(movements_seed):
            ts = now - timedelta(days=days_ago, hours=(idx % 8) + 1, minutes=(idx * 13) % 59)
            db.add(
                StockMovement(
                    item_id=items_by_sku[sku].id,
                    user_id=user_obj.id,
                    movement_type=mtype,
                    quantity_change=delta,
                    note=note,
                    created_at=ts,
                )
            )

        # Optional scaling batch (e.g., python seed.py --reset --count 120)
        if extra_items > 0:
            cat_list = list(categories.values())
            sup_list = list(suppliers.values())
            svg_keys = list(SVG_CATALOG.keys())
            unit_choices = ["pcs", "box", "set", "pack", "kg"]
            product_families = [
                "USB-C Hub",
                "NVMe Enclosure",
                "GaN Power Adapter",
                "DisplayPort 2.1 Cable",
                "Mechanical Keycap Set",
                "Wi-Fi 7 Access Point",
                "Managed PoE Injector",
                "DDR5 SO-DIMM Module",
                "Studio Monitor Stand",
                "Bluetooth Presenter",
            ]
            for n in range(1, extra_items + 1):
                cat_obj = cat_list[n % len(cat_list)]
                sup_obj = sup_list[n % len(sup_list)]
                family = product_families[n % len(product_families)]
                cost = Decimal(f"{22 + (n * 7) % 380}.00")
                sell = (cost * Decimal("1.48")).quantize(Decimal("0.01"))
                reorder = 8 + (n % 12)
                if n % 11 == 0:
                    qty = 0
                elif n % 5 == 0:
                    qty = max(1, reorder - 3)
                else:
                    qty = reorder + 10 + (n * 3) % 60
                sku_code = f"VS-BLK-{n + 15:04d}"
                db.add(
                    Item(
                        sku=sku_code,
                        name=f"VoltSeries {family} Gen-{(n % 4) + 1} Model #{n:03d}",
                        category_id=cat_obj.id,
                        supplier_id=sup_obj.id,
                        cost_price=cost,
                        selling_price=sell,
                        quantity=qty,
                        reorder_level=reorder,
                        unit=unit_choices[n % len(unit_choices)],
                        image_url=f"/static/images/{svg_keys[n % len(svg_keys)]}",
                        updated_at=now - timedelta(hours=(n % 96) + 1),
                    )
                )

        db.commit()
        print("Seeded VoltStock database successfully:")
        print("  - Users: admin@voltstock.io (Admin123!) | staff@voltstock.io (Staff123!)")
        print(f"  - Categories: {len(categories)}")
        print(f"  - Suppliers: {len(suppliers)}")
        print(f"  - Items: {len(items_by_sku) + max(0, extra_items)} (with SVG thumbnails)")
        print(f"  - Stock Movements: {len(movements_seed)}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed VoltStock database with realistic electronics inventory.")
    parser.add_argument("--reset", action="store_true", help="Drop existing tables and recreate fresh seed data.")
    parser.add_argument(
        "--count",
        type=int,
        default=15,
        help="Total number of items to seed (default 15; pass e.g. 120 to test 100+ item scaling).",
    )
    args = parser.parse_args()
    seed_database(reset=args.reset, extra_items=max(0, args.count - 15))
