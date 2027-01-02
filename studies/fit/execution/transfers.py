"""Audit selected Toronto 2017 plan revisions. All amounts are nominal CAD thousands."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HASH = {
    103726: "1244deab0b60c7552d393d9f2bde6caf9f6be49bced7a5623b473277bd1c9564",
    106556: "181ab975e674c3e16647255d539d368770457104bdbb1864739721a1f5ae52e6",
    109281: "6fe364c0202bfc36ea99777bfe010f238d519411767b788bd40dc8ab5fbb12a5",
    116721: "eddc7b22468a997681848e6aa3442281dfa4c37a1fa22b82712d9c7db09aff2f",
    116722: "23a2195e1b885eb891149f127cb19d35ae2513beafa5d8c7e88f643c369af30c",
}
DATES = {106556: ("2017-09-05", "2017-10-04"), 109281: ("2017-11-27", "2017-12-08")}
# PDF, net change in annual gross, rows (page, SAP, label, prior, revised, debt change)
GROUPS = {
    "funding substitution": (106556, -96, [
        (31, "CAC111-09", "Windfields", 150, 54, -96),
        (31, "CAC109-01", "Guild", 200, 200, 96)]),
    "station": (106556, 0, [
        (33, "CAM070-01", "Dispatch console", 550, 200, -350),
        (33, "CAM071-01", "Station 2 preparation", 600, 400, -200),
        (34, "CAM060-01", "NW station", 3233, 3783, 550)]),
    "deferral": (106556, -24106, [
        (34, "CCA193-01", "St Lawrence Market North", 27390, 3284, 0)]),
    "heritage": (109281, 0, [
        (30, "CAC111-04", "Gibson House", 99, 24, -75),
        (30, "CAC113-01", "Large artifact care", 88, 38, -50),
        (30, "CAC111-09", "Windfields", 54, 179, 125)]),
    "bridge": (109281, 0, [
        (37, "CEX137-01", "Hotel X bridge", 1709, 0, -1709),
        (38, "CEX129-24", "Accessible paths and roads", 400, 440, 40),
        (38, "CEX129-25", "Lighting", 0, 90, 90),
        (38, "CEX126-40", "Building automation", 100, 190, 90),
        (38, "CEX130-11-03", "Chillers", 1075, 1525, 450),
        (39, "CEX130-13", "Fans", 0, 165, 165),
        (39, "CEX132-05", "Generator", 0, 94, 94),
        (39, "CEX135-06", "Exhibit hall roof", 2050, 2380, 330),
        (39, "CEX135-07", "Air handler", 100, 550, 450)]),
}
# Annual project matches by name and revised annual budget. September YTD predates
# both Council meetings. The annual figures must never enter the availability replay.
OUTCOMES = {
    "CAM060-01": (6, 2813, 3283), "CAM071-01": (6, 124, 340),
    "CCA193-01": (9, 1899, 2657), "CEX130-11-03": (14, 1234, 1296),
    "CEX135-06": (13, 1, 1354),
}
# Annual projections from major project pages, matched without using the final plan.
PROJECTIONS = {
    "2017-05-11": (103726, [(6, "CAM060-01", 3233, 516, 2045),
                             (9, "CCA193-01", 27390, 317, 8348),
                             (14, "CEX137-01", 1708, 0, 1708)]),
    "2017-09-05": (106556, [(13, "CAM060-01", 3233, 1886, 2845),
                             (18, "CCA193-01", 27390, 1449, 3000),
                             (23, "CEX137-01", 1708, 548, 1708)]),
    "2017-11-27": (109281, [(15, "CAM060-01", 3233, 2813, 3200),
                             (15, "CAM071-01", 400, 124, 280),
                             (18, "CCA193-01", 3284, 1899, 3000),
                             (22, "CEX130-11-03", 1075, 1234, 1525),
                             (22, "CEX135-06", 2050, 1, 2380)]),
}


def visible(cutoff, proposal, approval):
    return "approved" if cutoff >= approval else "proposed" if cutoff >= proposal else "unseen"


def check_group(changes, net):
    if sum(g for g, d in changes) != net or sum(d for g, d in changes) != 0:
        raise ValueError("gross or debt imbalance")


def compare(before, after, interim, actual):
    """Portion of the added budget reached at close and growth in that portion since Q3."""
    if actual is None:
        return None, None
    reached = min(after, max(actual, before)) - before
    return reached, max(0, reached - max(0, interim - before))


def verify(folder):
    pages = {}
    for number, digest in HASH.items():
        path = folder / f"to{number}.pdf"
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"source changed {path}")
        content = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode()
        pages[number] = [" ".join(page.split()) for page in content.split("\f")]

    def require(number, page, phrase):
        if phrase not in pages[number][page - 1]:
            raise ValueError((number, page, phrase))

    for number, net, rows in GROUPS.values():
        check_group([(b-a, d) for _, _, _, a, b, d in rows], net)
        for page, sap, _, a, b, debt in rows:
            require(number, page, sap)
            block = pages[number][page-1].split(sap + " ", 1)[1].split("Adjusted 10-Yr Budget & Plan", 1)
            if len(block) != 2:
                raise ValueError(sap)
            approval, change = block[0].split("As Approved by Council")[-1].split("Adjustment", 1)
            def amount(value):
                return f"({-value/1000:.3f})" if value < 0 else f"{value/1000:.3f}"

            # Column 1 is total cost. Column 2 is 2017 gross unless blank.
            # Guild changes debt only. The market adjustment leaves total cost blank.
            change_tokens = [n for n in change.split() if n != "-"]
            if sap == "CAC109-01":
                expected = [amount(debt)]
            elif sap == "CCA193-01":
                expected = [amount(b-a), amount(a-b)]
            else:
                expected = [amount(b-a), amount(b-a), amount(debt)]
                if sap == "CEX137-01":
                    expected += [amount(a), amount(a)]
            if (approval.split()[1] != amount(a) or block[1].split()[1] != amount(b)
                    or change_tokens != expected):
                raise ValueError((sap, approval, change_tokens, expected))
            if sap in OUTCOMES:
                p, interim, actual = OUTCOMES[sap]
                require(116722, p, f"{b:,} {actual:,}")
                if not any(r[1] == sap and r[3] == interim for r in PROJECTIONS["2017-11-27"][1]):
                    raise ValueError(sap)
    for number, rows in PROJECTIONS.values():
        for page, _, plan, ytd, estimate in rows:
            require(number, page, f"{plan:,} {ytd:,} {estimate:,}")
    require(116721, 2, "Exhibition Place 7,206,939 5,799,533 1,407,406")
    for page in (13, 18, 22, 23):
        require(106556, page, "2016 Cash Flow")
    require(106556, 13, "April 18, 2017")
    require(106556, 22, "CEX - 135")
    require(106556, 23, "CEX - 130")
    require(103726, 6, "3,233 516 2,045 11,455 8,673")
    require(106556, 13, "3,233 1,886 2,845 11,455 10,043")
    require(103726, 14, "1,708 0 1,708 1,920 212")
    require(106556, 23, "1,708 548 1,708 1,920 760")
    require(106556, 34, "36.669")
    require(109281, 37, "2019 arising from heritage considerations")


def replay(day):
    issues = [date for date in PROJECTIONS if date <= day]
    observations = PROJECTIONS[max(issues)][1] if issues else []
    changes = {}
    for name, (number, _, rows) in GROUPS.items():
        stage = visible(day, *DATES[number])
        if stage != "unseen":
            changes[name] = dict(stage=stage, rows=rows)
    snapshot = dict(observations=observations, changes=changes)
    if issues and PROJECTIONS[max(issues)][0] == 106556:
        snapshot["observation_caveat"] = (
            "Appendix 3 says 2016 Cash Flow. All observations, including bridge spend of 548, "
            "assume a stale heading. Appendix 4 adjustments are separately dated 2017.")
    return snapshot


def audit(folder):
    verify(folder)
    recipients = {}
    for _, _, rows in GROUPS.values():
        for _, sap, name, a, b, _ in rows:
            if b > a:
                _, interim, actual = OUTCOMES.get(sap, (None, None, None))
                reached, later = compare(a, b, interim, actual)
                recipients[name] = dict(prior=a, revised=b, increase=b-a, actual=actual, reached=reached,
                                        increase_since_september=later)
    cuts = ["2017-03-31", "2017-06-30", "2017-09-30", "2017-10-04", "2017-11-27", "2017-12-08"]
    covered = [r for r in recipients.values() if r["actual"] is not None]
    return dict(prior_absolute_error=sum(abs(r["actual"]-r["prior"]) for r in covered),
                revised_absolute_error=sum(abs(r["actual"]-r["revised"]) for r in covered),
                net_vs_prior=sum(r["actual"]-r["prior"] for r in covered),
                sources=HASH, decisions=DATES, snapshots={day: replay(day) for day in cuts},
                outcomes=OUTCOMES, recipients=recipients,
                approved_increase=sum(r["increase"] for r in recipients.values()),
                covered_increase=sum(r["increase"] for r in recipients.values() if r["actual"] is not None),
                reached=sum(r["reached"] for r in recipients.values() if r["actual"] is not None),
                increase_since_september=sum(r["increase_since_september"] for r in recipients.values()
                                             if r["actual"] is not None))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    result = audit(folder)
    (folder / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print({k: v for k, v in result.items() if isinstance(v, int)})
