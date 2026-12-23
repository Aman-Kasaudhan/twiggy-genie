import os; os.environ["DB"] = ":memory:"
from types import SimpleNamespace as N
import pytest, app

def test_guardrails_and_confirmation():
    token = app.issue(app.make_user({"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}))
    ctx = N(request_context=N(request=N(headers={"authorization": "Bearer " + token})))
    bad = next(d for d in app.DISH.values() if "peanut" in d["allergens"])
    with pytest.raises(ValueError): app.add_to_cart(ctx, bad["id"])
    with pytest.raises(ValueError): app.place_order(ctx, "made-up")
    good = app.search_restaurants(ctx)["results"][0]
    app.add_to_cart(ctx, good["dish_id"], 50)
    assert app.preview_order(ctx)["confirmation_id"] is None
    cid = app.preview_order(ctx, True)["confirmation_id"]
    app.add_to_cart(ctx, good["dish_id"], 1)
    with pytest.raises(ValueError): app.place_order(ctx, cid)
    cid = app.preview_order(ctx)["confirmation_id"]
    assert app.place_order(ctx, cid)["status"] == "PLACED"
    with pytest.raises(ValueError): app.place_order(ctx, cid)
