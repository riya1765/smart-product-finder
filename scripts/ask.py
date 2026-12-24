"""Ask from the terminal.

    python -m scripts.ask "cotton bedsheet under 1000"
"""
import sys

from spf.engine import answer

if __name__ == "__main__":
    response = answer(" ".join(sys.argv[1:]))
    print(f"Understood: {response.understood.model_dump(exclude_none=True)}")
    print(response.message or "")
    for r in response.results:
        print(f"- {r.product.name} (₹{r.product.price:,.0f}): {r.reason}")
