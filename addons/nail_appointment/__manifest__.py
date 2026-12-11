{
    "name": "Nail Salon Appointments (BP-07)",
    "summary": "Salon booking on Odoo Calendar: services, technician shifts and time off, opening hours, "
               "double-booking checks, SMS reminder, check-in, cancel and no-show (IS336 project)",
    "version": "19.0.1.1.0",
    "category": "Productivity/Calendar",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["calendar", "calendar_sms", "hr", "hr_holidays", "resource", "point_of_sale"],
    "data": [
        "data/salon_data.xml",
        "views/product_views.xml",
        "views/appointment_views.xml",
        "data/cron.xml",
    ],
    "installable": True,
    "application": False,
}
