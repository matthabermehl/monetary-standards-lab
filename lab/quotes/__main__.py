"""Print the synthetic one-year quote and its independent scenario recheck."""
from . import diagnostic_grid, one_year_example, price_menu, recheck_quote


def main():
    application, segmenter, product, funding, training, validation = one_year_example()
    result = price_menu(application, segmenter, product, funding, training, diagnostic_grid())
    recheck = recheck_quote(result, validation)
    ceiling = price_menu(application, segmenter, product, funding, training, diagnostic_grid(high_bps=1200))
    print(f"{len(result.rows)} prices tested. First offer {result.offer.coupon_bps} basis points.")
    print(f"Training marginal value {result.selected.marginal_baskets} baskets.")
    print(f"Recheck at {recheck.row.coupon_bps} basis points gives {recheck.row.marginal_baskets} baskets.")
    print(f"Training minus recheck {recheck.optimism_baskets} baskets.")
    print(f"1200-basis-point ceiling gives {ceiling.reason}.")


if __name__ == "__main__":
    main()
