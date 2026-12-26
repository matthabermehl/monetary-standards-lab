"""Print the synthetic arm and control summary."""

from . import credit_fixture, replay, replay_all


def main():
    arms = replay_all()
    arms["cap_40"] = replay("cap", cap_extension=False)
    arms["share_no_rebound"] = replay("share", rebound=False)

    print("arm\tapproval\tshortfall\tcollections_ticks\trecovery_ticks\tpool_cost_ticks\t"
          "unsold_face_ticks\tnet_baskets\tnet_baskets_discounted")
    for name, arm in arms.items():
        print(name, arm.funded_approval_rate, arm.hardship.mean_shortfall,
              sum(row.collections_ticks for row in arm.fund_quarters),
              sum(row.recoveries_ticks for row in arm.fund_quarters),
              sum(row.costs_ticks for row in arm.fund_quarters),
              sum(row.face for row in arm.terminal.claims),
              arm.valuation.unit_real, f"{float(arm.valuation.discounted):.4f}", sep="\t")

    print("\ncredit_pilot_arm\tclosure_quarter\tcollected_ticks\tloss_ticks")
    for row in credit_fixture():
        print(row.design, row.closure_quarter, row.collected_ticks, row.loss_ticks, sep="\t")


if __name__ == "__main__":
    main()
