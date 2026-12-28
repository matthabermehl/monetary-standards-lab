"""Published monthly releases in the bounded development archive."""
from datetime import date


DAILY = "https://www150.statcan.gc.ca/n1/daily-quotidien"
CATALOGUE = "https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2015001"
TABLE5 = "https://www150.statcan.gc.ca/n1/pub/62-001-x/2015001/t040-eng.htm"
SNAPSHOT_DAY = date(2015, 2, 26)
DEVELOPMENT_DAYS = (
    "150226 150320 150417 150522 150619 150717 150821 150918 151023 151120 151218 160122 "
    "160219 160318 160422 160520 160617 160722 160819 160923 161021 161118 161222 170120 "
    "170224 170324 170421 170519 170623 170721 170818 170922 171020 171117 171221 180126 "
    "180223 180323 180420 180518 180622 180720 180817 180921 181019 181123 181219 190118 "
    "190227 190322 190417 190515 190619 190717 190821 190918 191016"
).split()
SNAPSHOT_PDF = "https://publications.gc.ca/collections/collection_2015/statcan/62-001-x/62-001-x2015001-eng.pdf"
SNAPSHOT_REFERER = "https://publications.gc.ca/site/eng/weeklyChecklist/issues/2015/15-09-full.html"
SNAPSHOT_SHA256 = "908511f73eaac85785ee42d33e3c980b69fa70c0e90db2d052c27b029a11b946"


def daily_url(code):
    if code == "151218":
        table = "t001b-eng.htm"
    elif code.startswith("15"):
        table = f"t{code}a001-eng.htm"
    else:
        table = "t001a-eng.htm"
    return f"{DAILY}/{code}/{table}"
