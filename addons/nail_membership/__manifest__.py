{
    "name": "Nail Salon Membership",
    "summary": "VIP / VIP+ cards: eligible after enough visits, upgraded by the owner after a phone call, "
               "service discount at the counter (IS336 project)",
    "version": "19.0.1.0.0",
    "category": "Point of Sale",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["nail_pos"],
    "data": ["views/res_partner_views.xml"],
    "assets": {"point_of_sale._assets_pos": ["nail_membership/static/src/**/*"]},
    "installable": True,
    "application": False,
}
