import time

from odoo import http
from odoo.http import request
from odoo.addons.nail_portal.controllers.main import _service_products, _web_discounts

PER_MINUTE = 8


class NailChat(http.Controller):

    @http.route("/nail-chat", type="jsonrpc", auth="public", website=True, methods=["POST"])
    def chat(self, message="", history=None):
        now = time.time()
        recent = [t for t in request.session.get("nail_chat", []) if now - t < 60]
        if len(recent) >= PER_MINUTE:
            return {"answer": "Bạn hỏi hơi nhanh, đợi một phút rồi hỏi tiếp nhé."}
        request.session["nail_chat"] = recent + [now]
        services = _service_products()
        return {"answer": request.env["nail.chatbot"]._reply(
            str(message), history, services, _web_discounts(services))}
