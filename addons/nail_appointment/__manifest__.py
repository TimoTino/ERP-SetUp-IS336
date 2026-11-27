{
    "name": "Nail Salon Appointments (BP-07)",
    "summary": "Salon booking on Odoo Calendar: services, technician, opening hours, "
               "double-booking checks, check-in, cancel and no-show (IS336 project)",
    "version": "19.0.1.0.0",
    "category": "Productivity/Calendar",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["calendar", "hr", "resource", "point_of_sale"],
    "data": [
        "views/product_views.xml",
        "views/appointment_views.xml",
        "data/cron.xml",
    ],
    "installable": True,
    "application": False,
}
