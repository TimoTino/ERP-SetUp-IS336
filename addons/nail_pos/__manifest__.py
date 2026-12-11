{
    "name": "Nail Salon POS",
    "summary": "BP-01 technician per POS order line, POS order prepared at appointment check-in (BP-07 -> BP-01), "
               "BP-08.b customer service history with technician",
    "version": "19.0.1.1.0",
    "category": "Point of Sale",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_hr", "pos_mrp", "nail_appointment", "nail_salon_checks"],
    "data": [
        "security/ir.model.access.csv",
        "wizard/checkin_supply_wizard_views.xml",
        "views/pos_order_views.xml",
        "views/calendar_event_views.xml",
        "views/res_partner_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "nail_pos/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
