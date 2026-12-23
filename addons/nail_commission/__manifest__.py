{
    "name": "Nail Commission",
    "summary": "Commission per POS service line, commission periods approved and paid by the owner (BP-05)",
    "version": "19.0.2.0.0",
    "category": "Point of Sale",
    "author": "IS336 group",
    "license": "LGPL-3",
    "depends": ["product", "point_of_sale", "nail_pos"],
    "data": [
        "security/ir.model.access.csv",
        "views/product_views.xml",
        "views/commission_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
