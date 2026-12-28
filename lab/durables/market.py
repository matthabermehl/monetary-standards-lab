"""Quarterly clearing of parts, title, cash and actual laundry service."""

from dataclasses import replace
from fractions import Fraction
from math import expm1

from .model import Delivery, Event, Machine, Market, Payment, Plan, Quarter, positive, whole


def _indexed(rows, key):
    index = {}
    for row in rows:
        item = key(row)
        if item in index:
            raise ValueError("duplicate resource, machine or plan")
        index[item] = row
    return index


def _opening_machine(machine, period, plan, study, world):
    if machine.retired_at is not None:
        return machine, None
    exposure = 0
    if plan:
        if plan.exposure_cycles is not None:
            exposure = plan.exposure_cycles
        elif plan.action in ("keep", "buy", "upgrade", "repair") or (
                plan.action == "retire" and plan.serial != machine.serial):
            exposure = min(plan.requested_cycles, machine.capacity_cycles)
    parts = machine.components
    cause = None
    if machine.user is not None and machine.failed_part is None:
        parts = tuple(sorted(parts, key=lambda part: part.name))
        rates = tuple(part.hazard(exposure) for part in parts)
        total = sum(rates)
        if total:
            from lab.draws import CHANNELS, DrawAddress, draw

            address = DrawAddress(study, world, machine.serial, 0, period,
                                  CHANNELS["durable_failure"], 0)
            # Beyond 40 the probability rounds to unity in binary64.
            if draw(address)[1] < -expm1(-float(min(total, 40))):
                threshold = Fraction(draw(replace(address, slot=1))[1]) * total
                running = Fraction(0)
                for part, rate in zip(parts, rates):
                    running += rate
                    if threshold < running:
                        cause = part.name
                        break
    aged = tuple(replace(part, age=part.age + 1, failed=part.failed or part.name == cause)
                 for part in machine.components)
    commissioned = machine.commissioned or machine.user is not None or machine.cycles > 0
    return replace(machine, components=aged, commissioned=commissioned), cause


def clear_quarter(period: int, machines: tuple[Machine, ...], balances: dict[int, int],
                  plans: tuple[Plan, ...], market: Market = Market(), *, study: int = 1,
                  world: int = 0, kilograms_per_cycle: int = 5) -> Quarter:
    """Clear a supplied single-quarter market without changing any caller state."""
    positive(kilograms_per_cycle=kilograms_per_cycle)
    whole(period=period, study=study, world=world)
    if period >= 2**32 or study >= 2**64 or world >= 2**64:
        raise ValueError("period, study or world exceeds the draw address width")
    for actor, balance in balances.items():
        positive(actor=actor)
        whole(balance=balance)
    opening = _indexed(machines, lambda machine: machine.serial)
    users = _indexed((m for m in machines if m.user is not None), lambda m: m.user)
    requests = _indexed(plans, lambda plan: plan.actor)
    repairs = _indexed(market.repairs, lambda offer: (offer.region, offer.component))
    slots = _indexed(market.technician_slots, lambda slot: slot[0])
    slots = {region: count for region, count in slots.values()}
    sales = _indexed(market.sales, lambda offer: offer.serial)
    access = _indexed(market.access, lambda offer: (offer.region, offer.kind))
    insolvent = _indexed(market.insolvent_warrantors, lambda payer: payer)
    for payer in insolvent:
        positive(payer=payer)
    for region, count in slots.items():
        whole(slots=count)
        if not region:
            raise ValueError("technician capacity requires a region")
    for machine in machines:
        if machine.serial >= 2**64:
            raise ValueError("machine serial exceeds the draw address width")
        if (machine.vintage > period or
                any(date is not None and date >= period
                    for date in (machine.repair_since, machine.retired_at))):
            raise ValueError("machine state is from this quarter or the future")
    for offer in sales.values():
        machine = opening.get(offer.serial)
        if (machine is None or machine.user is not None or machine.retired_at is not None
                or machine.failed_part is not None):
            raise ValueError("sale requires a working, unassigned machine")
    actors = (set(requests) | {m.owner for m in machines} | set(users)
              | {offer.provider for offer in (*repairs.values(), *access.values())})
    actors.update(m.warranty.payer for m in machines if m.warranty is not None
                  and m.warranty.through >= period and m.warranty.payer not in insolvent)
    if actors - balances.keys():
        raise ValueError("missing cash account for an actor")
    for plan in plans:
        incumbent = users.get(plan.actor)
        if incumbent and incumbent.region != plan.region:
            raise ValueError("plan and incumbent must be in the same region")
        if (plan.exposure_cycles or 0) > (incumbent.capacity_cycles if incumbent else 0):
            raise ValueError("assumed exposure exceeds installed capacity")
        if plan.action == "repair" and (incumbent is None or incumbent.serial != plan.serial):
            raise ValueError("repair requires the user's incumbent serial")
        if plan.action == "retire":
            target = opening.get(plan.serial)
            if (target is None or target.owner != plan.actor or target.region != plan.region
                    or target.retired_at is not None or target.user not in (None, plan.actor)):
                raise ValueError("retirement requires the owner of local unassigned or own-use stock")
            if target.serial in sales:
                raise ValueError("cannot list and retire the same machine")

    stock = {}
    installed = {user: machine.serial for user, machine in users.items()}
    wallet = dict(balances)
    spendable = dict(balances)
    payments = []
    events = []
    for serial, machine in sorted(opening.items()):
        stock[serial], cause = _opening_machine(machine, period, requests.get(machine.user),
                                                study, world)
        if cause is not None:
            events.append(Event(serial, "failure", machine.user, component=cause))

    def pay(payer, recipient, ticks, purpose, serial):
        if payer != recipient and ticks:
            spendable[payer] -= ticks
            wallet[payer] -= ticks
            wallet[recipient] += ticks
            payments.append(Payment(payer, recipient, ticks, purpose, serial))

    def repair(plan, machine):
        component = machine.failed_part
        if component is None:
            return "repair_unneeded", None, None
        since = machine.repair_since if machine.repair_since is not None else period
        stock[machine.serial] = replace(machine, repair_since=since)
        key = (plan.region, component)
        offer = repairs.get(key)
        warranty = machine.warranty
        warranty_status = None
        payer = plan.actor
        if warranty is not None:
            if warranty.through < period:
                warranty_status = "expired"
            elif warranty.payer in insolvent:
                warranty_status = "payer_insolvent"
            else:
                payer = warranty.payer
                warranty_status = "eligible"
        if not offer or not offer.parts:
            return "no_parts", warranty_status, period - since
        if (offer.manufacturer_supply and machine.parts_through is not None
                and period > machine.parts_through):
            return "manufacturer_support_expired", warranty_status, period - since
        if offer.ready_at > period:
            return "parts_in_transit", warranty_status, period - since
        if not slots.get(plan.region, 0):
            return "no_technician", warranty_status, period - since
        if payer != offer.provider and offer.price_ticks > spendable[payer]:
            if payer == plan.actor:
                return "unaffordable_repair", warranty_status, period - since
            warranty_status = "payer_unfunded"
            payer = plan.actor
            if payer != offer.provider and offer.price_ticks > spendable[payer]:
                return "unaffordable_repair", warranty_status, period - since
        if warranty_status == "eligible":
            warranty_status = "covered"
        pay(payer, offer.provider, offer.price_ticks, "repair", machine.serial)
        repairs[key] = replace(offer, parts=offer.parts - 1)
        slots[plan.region] -= 1
        parts = tuple(replace(part, age=0, cycles=0, failed=False)
                      if part.name == component else part for part in machine.components)
        stock[machine.serial] = replace(machine, components=parts, repair_since=None)
        events.append(Event(machine.serial, "repaired", plan.actor, component=component))
        return "repaired", warranty_status, period - since

    def acquire(plan, machine):
        if plan.action == "upgrade" and (
                machine is None or machine.owner != plan.actor
                or machine.failed_part is not None):
            return "no_working_owned_incumbent"
        if plan.action == "buy" and machine is not None and machine.failed_part is None:
            return "working_incumbent"
        offer = sales.get(plan.serial)
        if offer is None:
            return "no_sale_offer"
        # Opening validation ties every sale to a serial retained in stock.
        offered = stock[offer.serial]
        if offered.region != plan.region or offered.owner == plan.actor:
            return "no_sale_offer"
        if offer.ready_at > period:
            return "delivery_pending"
        if offer.price_ticks > spendable[plan.actor]:
            return "unaffordable_purchase"
        pay(plan.actor, offered.owner, offer.price_ticks, "purchase", offered.serial)
        if machine is not None:
            stock[machine.serial] = replace(machine, user=None, repair_since=None)
        stock[offered.serial] = replace(offered, owner=plan.actor, user=plan.actor,
                                        commissioned=True)
        installed[plan.actor] = offered.serial
        del sales[offered.serial]
        kind = "resale" if offered.commissioned else "first_sale"
        events.append(Event(offered.serial, kind, plan.actor, offered.owner))
        if machine is not None:
            kind = "elective_upgrade" if plan.action == "upgrade" else "failed_unit_replaced"
            events.append(Event(machine.serial, kind, plan.actor))
        return "upgraded" if plan.action == "upgrade" else "purchased"

    def rent(plan, kind):
        key = (plan.region, kind)
        offer = access.get(key)
        if not offer or not offer.slots:
            return None, "no_access_slot"
        if offer.ready_at > period:
            return None, "access_pending"
        if plan.actor != offer.provider and offer.price_ticks > spendable[plan.actor]:
            return None, "unaffordable_access"
        pay(plan.actor, offer.provider, offer.price_ticks, kind, None)
        access[key] = replace(offer, slots=offer.slots - 1)
        return offer, "delivered"

    def deliver(plan, action_result, warranty, waited):
        machine = stock.get(installed.get(plan.actor))
        requested = plan.requested_cycles
        delivered = energy = minutes = trips = 0
        source = serial = None
        reason = "no_need"
        if requested:
            if plan.action in ("wait", "forgo"):
                reason = {"wait": "waiting", "forgo": "forgone"}[plan.action]
            elif plan.action == "retire" and machine is None:
                reason = "retired"
            elif plan.action not in ("rent", "share") and machine and not machine.failed_part:
                delivered = min(requested, machine.capacity_cycles)
                energy = delivered * machine.energy_wh_per_cycle
                minutes = delivered * machine.minutes_per_cycle
                source, serial = "installed", machine.serial
                parts = tuple(replace(part, cycles=part.cycles + delivered)
                              for part in machine.components)
                stock[serial] = replace(machine, cycles=machine.cycles + delivered, components=parts)
            else:
                reason = "machine_failed" if machine and machine.failed_part else "no_installed_machine"
            kind = plan.action if plan.action in ("rent", "share") else plan.substitute
            if delivered == 0 and kind is not None:
                offer, reason = rent(plan, kind)
                if offer is not None:
                    delivered = min(requested, offer.capacity_cycles)
                    energy = delivered * offer.energy_wh_per_cycle
                    minutes = delivered * offer.minutes_per_cycle
                    trips = offer.trips
                    source = kind
            if delivered:
                reason = "delivered" if delivered == requested else "capacity_limit"
        return Delivery(plan.actor, requested, delivered, kilograms_per_cycle, action_result,
                        source, reason, serial, warranty, waited, energy, minutes, trips)

    decisions = {}
    repair_plans = (plan for plan in plans if plan.action == "repair")
    for plan in sorted(repair_plans, key=lambda p: (
            stock[p.serial].repair_since if stock[p.serial].repair_since is not None else period,
            p.actor)):
        decisions[plan.actor] = repair(plan, stock[plan.serial])
    ordered = sorted(plans, key=lambda plan: plan.actor)
    for plan in ordered:
        machine = stock.get(installed.get(plan.actor))
        if plan.action in ("buy", "upgrade"):
            decisions[plan.actor] = acquire(plan, machine), None, None
        if plan.action == "retire":
            target = stock[plan.serial]
            kind = "failed_retired" if target.failed_part else "working_retired"
            stock[target.serial] = replace(target, user=None, repair_since=None, retired_at=period)
            if installed.get(plan.actor) == target.serial:
                del installed[plan.actor]
            events.append(Event(target.serial, kind, plan.actor))
            decisions[plan.actor] = kind, None, None
    outcomes = tuple(deliver(plan, *decisions.get(plan.actor, (plan.action, None, None)))
                     for plan in ordered)
    remaining = Market(tuple(repairs[key] for key in sorted(repairs)), tuple(sorted(slots.items())),
                       tuple(sales[key] for key in sorted(sales)),
                       tuple(access[key] for key in sorted(access)), tuple(sorted(insolvent)))
    return Quarter(period, tuple(stock[key] for key in sorted(stock)), tuple(sorted(wallet.items())),
                   outcomes, tuple(payments), tuple(events), remaining)
