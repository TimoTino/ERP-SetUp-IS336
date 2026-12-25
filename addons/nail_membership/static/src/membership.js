import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PosOrder } from "@point_of_sale/app/models/pos_order";

// Same rates as res_partner.py
const DISCOUNT = { vip: 5, vip_plus: 10 };

// Give every service line the customer's member discount (not added to a cheaper promotion).
// A bigger discount typed by hand is kept.
function applyMemberDiscount(order) {
    if (!order || order.finalized) {
        return;
    }
    const rate = DISCOUNT[order.partner_id?.nail_member_tier] || 0;
    for (const line of order.getOrderlines()) {
        if (line.qty <= 0 || !line.product_id?.product_tmpl_id?.nail_is_service) {
            continue;
        }
        const list = line.product_id.lst_price;
        const price = line.price_unit;
        const member =
            rate && price > 0
                ? Math.max(0, Math.round((1 - (list * (1 - rate / 100)) / price) * 10000) / 100)
                : 0;
        const ours = line.getDiscount() === (line.nail_member_discount || 0);
        if (ours || member > line.getDiscount()) {
            line.setDiscount(member);
            line.nail_member_discount = member;
        }
    }
}

patch(PosOrder.prototype, {
    setPartner(partner) {
        super.setPartner(...arguments);
        applyMemberDiscount(this);
    },
});

patch(PosStore.prototype, {
    async addLineToOrder(vals, order) {
        const line = await super.addLineToOrder(...arguments);
        applyMemberDiscount(order);
        return line;
    },
    async pay() {
        applyMemberDiscount(this.getOrder());
        return await super.pay(...arguments);
    },
});
