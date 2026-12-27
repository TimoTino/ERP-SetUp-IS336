{
    "name": "Nail Salon Website Chatbot",
    "summary": "AI chat box on the salon website, answering only from the salon's public data (IS336 project)",
    "version": "19.0.1.2.0",
    "category": "Website",
    "author": "IS336 group - UIT",
    "license": "LGPL-3",
    "depends": ["nail_portal", "nail_membership"],
    "data": [
        "security/ir.model.access.csv",
        "data/faq.xml",
        "views/chat_views.xml",
        "views/website_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "nail_chatbot/static/src/chat.scss",
            "nail_chatbot/static/src/chat.js",
        ],
    },
    "installable": True,
}
