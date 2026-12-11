{
    "name": "Nail Salon Checks",
    "summary": "BP-08 duplicate customer phone check; BP-01/BP-02 supply check on POS: "
               "block when BOM supplies are short (owner can override), staff confirmation "
               "for services without a BOM",
    "version": "19.0.1.2.0",
    "category": "Point of Sale",
    "author": "IS336 group",
    "license": "LGPL-3",
    "depends": ["contacts", "hr", "point_of_sale", "pos_hr", "pos_mrp", "mail"],
    "data": [],
    "assets": {
        "point_of_sale._assets_pos": [
            "nail_salon_checks/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
