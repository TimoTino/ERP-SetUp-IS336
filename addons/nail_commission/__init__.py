from . import models


def post_init_hook(env):
    env["pos.order.line"]._nail_backfill_commission()
