"""A bounded single-vintage credit market with endogenous posted prices."""
from collections import Counter, deque
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product

from lab.draws import CHANNELS, DrawAddress, bounded, draw_batch
from lab.quotes import Offer, Product, Segment, Segmenter
from lab.state import Stamp

from .model import (MAX_PROFILES, MAX_SWEEPS, Attempt, Clearing, Decision, FundingIntent, Lender,
                    Need, Portfolio, Post, ReportingRule, Solution, Sweep, exact, require,
                    segment_key)
from .valuation import quote_value, report_choice


@dataclass(frozen=True, slots=True)
class Market:
    when: Stamp
    segmenter: Segmenter
    product: Product
    needs: tuple[Need, ...]
    lenders: tuple[Lender, ...]
    study: int = 1
    world: int = 0
    reporting: ReportingRule = ReportingRule()

    def __post_init__(self):
        require(isinstance(self.when, Stamp) and isinstance(self.segmenter, Segmenter)
                and self.segmenter.frozen_at <= self.when and isinstance(self.product, Product)
                and isinstance(self.reporting, ReportingRule), "invalid market date, product or reporting rule")
        bounded("study", self.study, 64)
        bounded("world", self.world, 64)
        require(type(self.needs) is tuple and all(isinstance(need, Need) and need.application.quoted_at == self.when
                and len(need.forecast.available_ticks) >= self.product.expiry_quarters for need in self.needs),
                "needs must have this vintage and a complete private forecast")
        require(len({need.application.need_id for need in self.needs}) == len(self.needs)
                and len({(need.actor_id, need.slot) for need in self.needs}) == len(self.needs),
                "duplicate need identity or lottery address")
        require(type(self.lenders) is tuple and all(isinstance(lender, Lender) for lender in self.lenders),
                "invalid lender records")
        require(len({lender.lender_id for lender in self.lenders}) == len(self.lenders)
                and len({lender.funding_account for lender in self.lenders}) == len(self.lenders),
                "duplicate lender or named funding account")
        require(len({lender.funding.unit for lender in self.lenders}) <= 1, "market needs a common settlement unit")
        for lender in self.lenders:
            require(lender.funding.horizon >= self.product.expiry_quarters, "funding horizon precedes expiry")
            require(all(tape.available_at <= self.when for tape in lender.training), "training is from the future")
            scenarios = tuple(case for tape in lender.training for case in tape.scenarios)
            require(all(len(case.basket_price_ticks) == lender.funding.horizon + 1
                        and len(case.borrower.available_ticks) >= self.product.expiry_quarters
                        for case in scenarios), "incomplete market training tape")
            require(len({case.basket_price_ticks for case in scenarios}) <= 1,
                    "portfolio valuation needs a common dated basket path within each lender")

    def clear(self, posts: tuple[Post, ...], *, hurdle_baskets_per_tick=Fraction(0)) -> Clearing:
        """Clear a fixed profile and recheck funding against its accepted pool."""
        return _Run(self, hurdle_baskets_per_tick).clear(posts, describe=True)

    def solve(self, *, start="low", hurdle_baskets_per_tick=Fraction(0), max_sweeps=MAX_SWEEPS) -> Solution:
        """Find a discrete posted-price fixed point, with bounded rotating sweeps."""
        return _Run(self, hurdle_baskets_per_tick).solve(start, max_sweeps)


class _Run:
    def __init__(self, market, hurdle):
        require(exact(hurdle), "lender hurdle per tick must be nonnegative and exact")
        self.market = market
        self.hurdle = Fraction(hurdle)
        self.lenders = {row.lender_id: row for row in sorted(market.lenders, key=lambda lender: lender.lender_id)}
        self.training = {owner: {tape.segment: tape for tape in lender.training}
                         for owner, lender in self.lenders.items()}
        self.needs = {need.application.need_id: need for need in
                      sorted(market.needs, key=lambda row: (row.actor_id, row.slot))}
        rank_keys = tuple((need_id, owner) for need_id in self.needs for owner in self.lenders)
        addresses = tuple(DrawAddress(market.study, market.world, self.needs[need_id].actor_id, owner,
                                      market.when.period.quarter, CHANNELS["credit_lottery"],
                                      self.needs[need_id].slot) for need_id, owner in rank_keys)
        self.ranks = dict(zip(rank_keys, (raw for raw, _ in draw_batch(addresses))))
        self.segments = {need.application.need_id: market.segmenter.classify(need.application)
                         for need in market.needs}
        self.fee_baskets = {}
        for owner, lender in self.lenders.items():
            sample = next((case for tape in lender.training for case in tape.scenarios), None)
            if sample is not None:
                funding = lender.funding
                denominator = sample.basket_price_ticks[-1] * (1 + funding.quarterly_discount) ** funding.horizon
                self.fee_baskets[owner] = Fraction(funding.fixed_cost_ticks - funding.custody_fee_ticks) / denominator
        self.values = {}
        self.reports = {}

    @staticmethod
    def ordered(posts):
        return tuple(sorted(posts, key=lambda row: (row.lender_id, segment_key(row.segment))))

    def _validate_posts(self, posts):
        require(type(posts) is tuple and all(isinstance(post, Post) and isinstance(post.segment, Segment)
                and type(post.lender_id) is int and post.lender_id in self.lenders
                and post.segment in self.training[post.lender_id]
                and type(post.coupon_bps) is int and post.coupon_bps in self.lenders[post.lender_id].coupon_grid
                for post in posts), "post outside lender's admitted cells or declared coupon grid")
        require(len({(post.lender_id, post.segment) for post in posts}) == len(posts), "duplicate posted cell")
        return self.ordered(posts)

    def _report(self, need, coupon):
        key = (need.actor_id, need.slot, coupon)
        if key not in self.reports:
            self.reports[key], _ = report_choice(need.application, self.market.product, coupon, need.forecast,
                                                 self.market.reporting)
        return self.reports[key]

    def _price(self, need, lender, segment, coupon):
        application = replace(need.application, need_id="market-valuation")
        key = (lender.lender_id, application, coupon)
        if key not in self.values:
            self.values[key] = quote_value(application, self.market.segmenter, self.market.product, lender,
                                           self.training[lender.lender_id][segment], coupon,
                                           self.market.reporting, self.hurdle)
        return self.values[key]

    def _capacity_reason(self, lender, application, balance, exposure):
        cash = application.principal_ticks + lender.funding.loan_cost_ticks
        if cash > balance:
            return "insufficient_capacity"
        if application.principal_ticks + exposure.get(application.geography, 0) > lender.regional_limit_ticks:
            return "exposure_limit"
        if lender.commitment_ticks is not None and application.principal_ticks + sum(exposure.values()) > (
                lender.commitment_ticks):
            return "exposure_limit"
        return None

    def _diagnose_unposted(self, need, segment):
        """Explain the absence of a posted offer without recording phantom attempts."""
        admitted = tuple(lender for owner, lender in self.lenders.items() if segment in self.training[owner])
        if not self.lenders:
            return "no_lenders"
        if not admitted:
            return "underwriting_rejected"
        application = need.application
        reasons = set()
        for lender in admitted:
            for coupon in lender.coupon_grid:
                if self._report(need, coupon).surplus_ticks <= 0:
                    reasons.add("borrower_declines")
                    continue
                marginal, _ = self._price(need, lender, segment, coupon)
                if marginal is None or marginal < self.hurdle * application.principal_ticks:
                    reasons.add("no_viable_price")
                    continue
                capacity = self._capacity_reason(lender, application,
                                                 lender.funding.subscription_ticks - lender.funding.fixed_cost_ticks,
                                                 dict(lender.existing_exposure))
                if capacity:
                    reasons.add(capacity)
                elif marginal - self.fee_baskets[lender.lender_id] <= lender.funding.liquid_premium_baskets:
                    reasons.add("investor_prefers_alternative")
                else:
                    return "no_posted_offer"
        return next(reason for reason in ("investor_prefers_alternative", "insufficient_capacity", "exposure_limit",
                                          "no_viable_price", "borrower_declines") if reason in reasons)

    @staticmethod
    def _opening_capacity(lender):
        cash = lender.funding.subscription_ticks - lender.funding.fixed_cost_ticks
        return cash, Counter(dict(lender.existing_exposure))

    def _lottery_key(self, bid):
        return (self.ranks[bid.offer.need_id, bid.lender_id], bid.actor_id, bid.slot)

    def _recheck(self, held, options, attempts):
        """Reconsider released capacity without protecting a lower-ranked loan."""
        assigned = {bid.offer.need_id: bid for bids in held.values() for bid in bids}
        positions = {need_id: {bid.lender_id: index for index, bid in enumerate(rows)}
                     for need_id, rows in options.items()}
        queues = {owner: [] for owner in self.lenders}
        for rows in options.values():
            for bid in rows:
                queues[bid.lender_id].append(bid)
        for queue in queues.values():
            queue.sort(key=self._lottery_key)
        seen = set()
        for _ in range(MAX_SWEEPS):
            signature = tuple(assigned[need_id].lender_id if need_id in assigned else None
                              for need_id in self.needs)
            if signature in seen:
                return "allocation_cycle"
            seen.add(signature)
            changed = False
            for owner, lender in self.lenders.items():
                cash, exposure = self._opening_capacity(lender)
                previous = held[owner]
                current = []
                for bid in queues[owner]:
                    need_id = bid.offer.need_id
                    incumbent = assigned.get(need_id)
                    if incumbent is not None and positions[need_id][incumbent.lender_id] < positions[need_id][owner]:
                        continue
                    application = self.needs[need_id].application
                    reason = self._capacity_reason(lender, application, cash, exposure)
                    if reason:
                        attempt = Attempt(owner, bid.offer.coupon_bps, self.ranks[need_id, owner], reason)
                        if attempt not in attempts[need_id]:
                            attempts[need_id].append(attempt)
                        continue
                    current.append(bid)
                    cash -= application.principal_ticks + bid.loan_cost_reserve_ticks
                    exposure[application.geography] += application.principal_ticks
                if previous == current:
                    continue
                changed = True
                for bid in previous:
                    del assigned[bid.offer.need_id]
                for bid in current:
                    need_id = bid.offer.need_id
                    incumbent = assigned.get(need_id)
                    if incumbent is not None:
                        held[incumbent.lender_id].remove(incumbent)
                    assigned[need_id] = bid
                held[owner] = current
            if not changed:
                return "matched"
        return "allocation_limit"

    def _allocate(self, profile, withheld, describe):
        options_by_need, attempts = {}, {}
        for need_id, need in self.needs.items():
            application = need.application
            segment = self.segments[need_id]
            options = []
            attempts[need_id] = []
            bids = sorted((-self._report(need, coupon).surplus_ticks, coupon, owner)
                          for owner, coupon in profile.get(segment, ()))
            for neg_surplus, coupon, owner in bids:
                lender = self.lenders[owner]
                rank = self.ranks[need_id, owner]
                if neg_surplus >= 0:
                    reason = "borrower_declines"
                else:
                    marginal, take_up = self._price(need, lender, segment, coupon)
                    if marginal is None or marginal < self.hurdle * application.principal_ticks:
                        reason = "no_viable_price"
                    elif owner in withheld:
                        reason = "investor_prefers_alternative"
                    else:
                        offer = Offer(need_id, self.market.when, self.market.when.period, segment,
                                      application.principal_ticks, lender.funding.unit, self.market.product, coupon,
                                      application.reference_earnings_ticks, self.training[owner][segment].family)
                        options.append(FundingIntent(need.actor_id, need.slot, owner, lender.funding_account, offer,
                                                     lender.funding.loan_cost_ticks, marginal, take_up,
                                                     self._report(need, coupon)))
                        continue
                attempts[need_id].append(Attempt(owner, coupon, rank, reason))
            options_by_need[need_id] = tuple(options)

        preferences = {need_id: deque(bids) for need_id, bids in options_by_need.items()}
        held = {owner: [] for owner in self.lenders}
        pending = tuple(self.needs)
        while pending:
            arrivals = {}
            for need_id in pending:
                if preferences[need_id]:
                    bid = preferences[need_id].popleft()
                    arrivals.setdefault(bid.lender_id, []).append(bid)
            rejected = []
            for owner, bids in arrivals.items():
                lender = self.lenders[owner]
                cash, region = self._opening_capacity(lender)
                queue = sorted((*held[owner], *bids), key=self._lottery_key)
                held[owner] = []
                for bid in queue:
                    need_id = bid.offer.need_id
                    application = self.needs[need_id].application
                    reason = self._capacity_reason(lender, application, cash, region)
                    if reason:
                        attempts[need_id].append(Attempt(owner, bid.offer.coupon_bps, self.ranks[need_id, owner],
                                                         reason))
                        rejected.append(need_id)
                    else:
                        cash -= application.principal_ticks + bid.loan_cost_reserve_ticks
                        region[application.geography] += application.principal_ticks
                        held[owner].append(bid)
            pending = tuple(rejected)

        status = self._recheck(held, options_by_need, attempts)
        assigned = ({bid.offer.need_id: bid for bids in held.values() for bid in bids}
                    if status == "matched" else {})
        intents, decisions = [], []
        for need_id, need in self.needs.items():
            bid = assigned.get(need_id)
            record = attempts[need_id]
            if status != "matched":
                reason = "unresolved_allocation"
            elif bid is not None:
                intents.append(bid)
                reason = "allocated"
                record.append(Attempt(bid.lender_id, bid.offer.coupon_bps, self.ranks[need_id, bid.lender_id], reason))
            elif record:
                reason = next((attempt.reason for attempt in record if attempt.reason in
                               ("insufficient_capacity", "exposure_limit", "investor_prefers_alternative")),
                              record[0].reason)
            elif describe:
                reason = self._diagnose_unposted(need, self.segments[need_id])
            else:
                reason = "unposted"
            decisions.append(Decision(need.actor_id, need.slot, need_id, reason, tuple(record)))
        return status, tuple(intents), tuple(decisions)

    def _portfolios(self, intents, declined):
        by_owner = {owner: [] for owner in self.lenders}
        for intent in intents:
            by_owner[intent.lender_id].append(intent)
        portfolios = []
        for owner, lender in self.lenders.items():
            rows = by_owner[owner]
            new_exposure = Counter()
            for row in rows:
                new_exposure[row.offer.segment.geography] += row.offer.principal_ticks
            marginal = sum((row.expected_marginal_baskets for row in rows), Fraction(0))
            fixed = lender.funding.fixed_cost_ticks if rows else 0
            costs = sum(row.loan_cost_reserve_ticks for row in rows)
            participant = (marginal - self.fee_baskets[owner] - lender.funding.liquid_premium_baskets
                           if rows else declined.get(owner))
            portfolios.append(Portfolio(owner, lender.funding_account, lender.funding.subscription_ticks,
                                        sum(new_exposure.values()) + fixed + costs, fixed,
                                        tuple(sorted(new_exposure.items())), marginal, participant))
        return tuple(portfolios)

    def clear(self, posts, *, describe=False):
        posts = self._validate_posts(posts)
        profile = {}
        for post in posts:
            profile.setdefault(post.segment, []).append((post.lender_id, post.coupon_bps))
        declined = {}
        # A rejected portfolio is closed for this auction. Applicants can try its rivals.
        while True:
            status, intents, decisions = self._allocate(profile, declined, describe)
            portfolios = self._portfolios(intents, declined)
            if status != "matched":
                return Clearing(posts, intents, decisions, portfolios, status)
            rejected = {row.lender_id: row.participant_baskets for row in portfolios
                        if row.cash_reserved_ticks and row.participant_baskets <= 0}
            if not rejected:
                outcome = "cleared" if intents else "no_lending" if decisions else "no_applicants"
                return Clearing(posts, intents, decisions, portfolios, outcome)
            declined.update(rejected)

    @staticmethod
    def _accepted(clearing):
        return {(intent.lender_id, intent.offer.segment) for intent in clearing.intents}

    def solve(self, start, max_sweeps):
        require(start in ("low", "high"), "start must be low or high")
        require(type(max_sweeps) is int and 1 <= max_sweeps <= MAX_SWEEPS, "sweep limit must be within 1–100")
        owners = tuple(self.lenders)
        ordered_cells = dict.fromkeys(self.segments[need_id] for need_id in self.needs)
        cells = {owner: tuple(cell for cell in ordered_cells if cell in self.training[owner]) for owner in owners}
        for owner, segments in cells.items():
            require((len(self.lenders[owner].coupon_grid) + 1) ** len(segments) <= MAX_PROFILES,
                    "declared grid exceeds 4096 profiles per lender")
        posts = self.ordered(tuple(Post(owner, segment, self.lenders[owner].coupon_grid[0 if start == "low" else -1])
                                   for owner, segments in cells.items() for segment in segments))
        opening = self.clear(posts, describe=True)
        if opening.status in ("allocation_cycle", "allocation_limit"):
            return Solution(opening.status, (Sweep(0, (), opening),))
        seen = {(0, posts, opening.intents): 0}
        sweeps = []
        for number in range(1, max_sweeps + 1):
            offset = (number - 1) % max(1, len(owners))
            order = owners[offset:] + owners[:offset]
            changed = False
            for owner in order:
                rivals = tuple(post for post in posts if post.lender_id != owner)
                segments = cells[owner]
                actions = (*self.lenders[owner].coupon_grid, None)
                for coupons in product(actions, repeat=len(segments)):
                    own = tuple(Post(owner, segment, coupon) for segment, coupon in zip(segments, coupons)
                                if coupon is not None)
                    trial = self.clear(rivals + own)
                    if trial.status in ("allocation_cycle", "allocation_limit"):
                        return Solution(trial.status, (*sweeps, Sweep(number, order, trial)))
                    if {(owner, post.segment) for post in own} <= self._accepted(trial):
                        changed |= trial.posts != posts
                        posts = trial.posts
                        break
            final = self.clear(posts, describe=True)
            sweeps.append(Sweep(number, order, final))
            if not changed and final.intents == opening.intents:
                return Solution("converged", tuple(sweeps))
            next_offset = number % max(1, len(owners))
            signature = (next_offset, posts, final.intents)
            if signature in seen:
                return Solution("cycle", tuple(sweeps), number - seen[signature])
            seen[signature] = number
            opening = final
        return Solution("sweep_limit", tuple(sweeps))
