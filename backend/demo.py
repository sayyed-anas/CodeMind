"""Guided example threads, referenced against actual bundled source lines."""

from functools import lru_cache
from .search import ROOT, build
from . import store


@lru_cache(1)
def template():
    files = {
        p.relative_to(ROOT / "sample").as_posix(): p.read_text(encoding="utf8")
        for p in (ROOT / "sample").rglob("*")
        if p.is_file() and "node_modules" not in p.parts and "lock" not in p.name
    }
    data = build(files)
    return files, data


def initialize(owner, db):
    files, data = template()
    revision = store.save(
        owner,
        dict(
            id="demo",
            name="orbit-store",
            branch="main",
            kind="Example",
            count=len(files),
        ),
        data,
        db=db,
    )

    def source(symbol):
        c = next(c for c in data["chunks"] if c["symbol"] == symbol)
        return {k: v for k, v in c.items() if k != "v"}

    def seed(num, title, question, answer, names, flow=None):
        turn = dict(
            question=question,
            answer=answer,
            sources=[source(x) for x in names],
            mode="Example",
            flow=flow,
            revision=revision,
        )
        store.write_chat(
            owner,
            "demo",
            dict(id="example" + str(num), title=title, turns=[turn]),
            num,
            db=db,
        )

    seed(
        1,
        "Product catalog",
        "Where do product prices come from?",
        "The **products** map in `products.ts` stores prices as integer cents. The catalog filters out items with no stock. The display helper divides cents by 100 and formats the result as USD.",
        ["products", "catalog", "formatPrice"],
    )
    seed(
        2,
        "Payment handling",
        "What happens if a payment fails?",
        "The payment simulator throws `Payment declined` for every token except `demo-approved`. Because checkout awaits the payment before calling `saveOrder`, a declined payment never reaches the order store.",
        ["processPayment", "checkout", "saveOrder"],
    )
    seed(
        3,
        "Checkout flow",
        "How does the checkout flow work?",
        "Checkout runs in **four steps**, from receiving the cart to saving a confirmed order. The payment service uses a simulated payment token.",
        ["checkout", "validateCart", "processPayment", "saveOrder"],
        [
            [
                "Checkout API",
                "Receive the request",
                "The checkout function accepts cart items and a payment token.",
            ],
            [
                "Cart validation",
                "Validate the cart",
                "Check stock and quantities, then calculate the total in cents.",
            ],
            [
                "Payment",
                "Process payment",
                "The payment simulator returns a receipt or stops checkout if the token is declined.",
            ],
            [
                "Order storage",
                "Save the order",
                "Store the confirmed order in memory using the receipt ID.",
            ],
        ],
    )
