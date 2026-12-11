{
    "name": "Nail Salon Website & Customer Portal",
    "summary": "Public salon website (home, service price list) and a customer portal: "
               "my appointments (BP-07) and my service history (BP-08.b) (IS336 project)",
    "version": "19.0.1.0.0",
    "category": "Website",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["website", "portal", "nail_pos"],
    "data": [
        "views/website_templates.xml",
        "views/portal_templates.xml",
        "views/layout_templates.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "nail_portal/static/src/scss/nail_portal.scss",
        ],
    },
    "installable": True,
    "application": False,
}
