"""Small file-level retrieval check. Never reads user data or calls an LLM."""

from backend.search import ROOT, Index, build

questions = [
    ("Where are payments declined?", "src/services/payment.ts"),
    ("How does checkout work?", "src/api/checkout.ts"),
    ("What rejects empty carts?", "src/services/cart.ts"),
    ("Where is the stock for each notebook stored?", "src/db/products.ts"),
    ("How are prices formatted?", "src/utils/currency.ts"),
    ("Which test covers failed payments?", "tests/checkout.test.ts"),
    ("Which file defines Receipt?", "src/types/store.ts"),
    ("Where is a confirmed order saved?", "src/db/orders.ts"),
    ("Which function lists available products?", "src/api/catalog.ts"),
    ("What commands run the tests?", "package.json"),
    ("What are the compiler options?", "tsconfig.json"),
    ("How do I look up an order by ID?", "src/db/orders.ts"),
]
if __name__ == "__main__":
    files = {
        p.relative_to(ROOT / "sample").as_posix(): p.read_text(encoding="utf8")
        for p in (ROOT / "sample").rglob("*")
        if p.is_file() and "node_modules" not in p.parts and "lock" not in p.name
    }
    index = Index(build(files))
    hits = first = 0
    for q, target in questions:
        candidates = [c["path"] for c in index.search(q, 3)]
        hits += target in candidates
        first += candidates[:1] == [target]
        print(
            "HIT " if target in candidates else "MISS",
            q,
            "| expected",
            target,
            "| retrieved",
            ", ".join(candidates),
        )
    print(f"Top 1: {first}/{len(questions)} | Top 3: {hits}/{len(questions)}")
