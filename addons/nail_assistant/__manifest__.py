{
    "name": "Nail Salon Assistant",
    "summary": "Supply demand forecast with draft RFQs, automation rules and owner analysis views",
    "version": "19.0.1.2.0",
    "category": "Inventory/Purchase",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["base_automation", "mrp", "point_of_sale", "purchase_stock", "stock", "mail", "nail_commission"],
    "data": [
        "security/ir.model.access.csv",
        "views/forecast_views.xml",
        "views/analysis_views.xml",
        "data/automation.xml",
    ],
    "installable": True,
}
