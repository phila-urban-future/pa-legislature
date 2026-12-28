"""Subject-area rules for Pennsylvania General Assembly bills.

Four signals, each a small table, none of them trained on anything:
  1. the Consolidated Statutes TITLE a bill amends, keyed on the title NUMBER ("Title 75 (Vehicles)");
  2. a NAMED ACT the bill amends ("known as the Public School Code of 1949");
  3. patterns in the title;
  4. the committee the bill was referred to.

Areas are the ids in shared_areas.csv, the same list phl-council-data uses. `city_property` is not used here: it is
the city's own property and contracts, and procurement RULES belong to govt_ethics.

WEAK titles and acts are catch-alls that cover many subjects (Municipalities Generally, State Government, the
Administrative Code). They get one vote instead of three, so a zoning bill under Title 53 lands in housing, not
government. Every table is checked by tests/test_taxonomy.py: each rule must fire on at least one real bill title
kept in tests/fixtures.
"""
import re

# ---- 1. statute titles, by number. (area, weight). The name is checked, never trusted: see TITLE_NAMES.
STRONG, WEAK = 3, 1
TITLE_AREA = {
    1: ("govt_ethics", WEAK), 2: ("govt_ethics", WEAK), 14: ("govt_ethics", WEAK), 29: ("govt_ethics", WEAK),
    38: ("ceremonial", STRONG), 43: ("labor", STRONG), 73: ("govt_ethics", STRONG), 76: ("business_econ", WEAK), 3: ("env_energy", STRONG), 4: ("business_econ", STRONG),
    5: ("parks_arts", STRONG), 7: ("tax_budget", STRONG), 8: ("govt_ethics", STRONG), 9: ("health_human", WEAK),
    10: ("health_human", STRONG), 11: ("govt_ethics", STRONG), 12: ("business_econ", STRONG),
    13: ("business_econ", STRONG), 15: ("business_econ", STRONG), 16: ("govt_ethics", STRONG),
    17: ("tax_budget", STRONG), 18: ("safety_justice", STRONG), 20: ("safety_justice", WEAK),
    22: ("safety_justice", STRONG), 23: ("health_human", STRONG), 24: ("education", STRONG),
    25: ("govt_ethics", STRONG), 26: ("housing_land", STRONG), 27: ("env_energy", STRONG),
    30: ("env_energy", STRONG), 32: ("env_energy", STRONG), 34: ("env_energy", STRONG),
    35: ("health_human", STRONG), 37: ("parks_arts", STRONG), 40: ("tax_budget", STRONG),
    42: ("safety_justice", STRONG), 44: ("safety_justice", STRONG), 45: ("govt_ethics", WEAK),
    46: ("govt_ethics", STRONG), 48: ("housing_land", STRONG), 50: ("health_human", STRONG),
    51: ("safety_justice", STRONG), 53: ("govt_ethics", WEAK), 54: ("govt_ethics", WEAK),
    57: ("govt_ethics", WEAK), 58: ("env_energy", STRONG), 61: ("safety_justice", STRONG),
    62: ("govt_ethics", STRONG), 63: ("business_econ", STRONG), 64: ("govt_ethics", STRONG),
    65: ("govt_ethics", STRONG), 66: ("env_energy", STRONG), 68: ("housing_land", STRONG),
    67: ("health_human", STRONG), 71: ("govt_ethics", WEAK), 72: ("tax_budget", STRONG), 74: ("transport", STRONG), 75: ("transport", STRONG),
}
# The name the legislature prints after each number, lower-cased, matched loosely (the Title 18 and 42 names
# are spelled several ways in the source). A bill whose parenthetical does not start with the expected words is
# refused, not guessed: a number reused for another title would otherwise be classified silently.
TITLE_NAMES = {
    1: "general", 2: "administrative", 14: "community", 29: "federal", 38: "holiday", 43: "labor", 67: "public welfare",
    73: "township", 76: "weights", 3: "agric", 4: "amusement", 5: "athletic", 7: "bank", 8: "borough", 9: "burial",
    10: "charit", 11: "cities", 12: "commerce", 13: "commercial", 15: "corporation", 16: "counties", 17: "credit",
    18: "crime", 20: "decedent", 22: "detective", 23: "domestic", 24: "education", 25: "election", 26: "eminent",
    27: "environmental", 30: "fish", 32: "forest", 34: "game", 35: "health", 37: "historical", 40: "insurance",
    42: "judiciary", 44: "law and justice", 45: "legal notice", 46: "legislature", 48: "lodging", 50: "mental",
    51: "military", 53: "municipalities", 54: "names", 57: "notaries", 58: "oil", 61: "penal|prison",
    62: "procurement", 63: "profession", 64: "public authorities", 65: "public officer", 66: "public utilities",
    68: "real and personal", 71: "state government", 72: "taxation", 74: "transportation", 75: "vehicles",
}

# Known typos in the legislature's own text: (number, name as printed, lower-cased) -> accepted. The number is trusted
# and the name is the error. One line per bill, with what it is, so nobody adds one without looking.
TITLE_NAME_ERRORS = {
    (35, "municipalities generally"),  # HB 602 (2025): opioid stewardship; Title 35 is Health and Safety, 53 is Municipalities
}

# ---- 2. named acts: (regex over the act's name, area, weight)
ACT_RULES = [
    (r"public school code", "education", STRONG), (r"tax reform code|taxpayer relief|local tax enabling|local economic revitalization tax assistance",
     "tax_budget", STRONG), (r"fiscal code", "tax_budget", WEAK), (r"liquor code|unfair trade practices|state lottery|small games of chance|telemarketer",
     "business_econ", STRONG), (r"administrative code of 1929", "govt_ethics", WEAK),
    (r"election code|right.to.know|public official compensation|\bcounty code|class county code|township code|"
     r"borough code|city code|city home rule", "govt_ethics", STRONG),
    (r"insurance (?:company|department) law|insurance department act|unfair insurance", "tax_budget", STRONG),
    # the Human Services Code is the Public Welfare Code's current name
    (r"public welfare code|human services code|mcare|medical care availability|health care facilities|pharmacy act|"
     r"medical practice act|nursing law|tobacco settlement|human relations act", "health_human", STRONG),
    (r"controlled substance|dog law", "safety_justice", STRONG),
    (r"unemployment compensation|prevailing wage|minimum wage|workers.? compensation", "labor", STRONG),
    (r"construction code|municipalities planning code|landlord and tenant|housing finance agency",
     "housing_land", STRONG),
    (r"oil and gas act|conservation and natural resources|municipal waste|agricultural area security",
     "env_energy", STRONG),
]

# ---- 3. title patterns (regex, area). Two votes each, at most two distinct areas count.
# A short word gets a \b on each side it needs, so it cannot fire inside a longer word: `mental` in governmental,
# `rent` in current, `road` in broad, `rail` in trail, `wage` in sewage, `labor` in laboratory, `traffic` in
# trafficking, `park` in parking, `tenant` in lieutenant, `transit` in transition, `wind` in window.
TITLE_RULES = [
    (r"zoning|dwelling|multi-?family|housing|homeowner|\btenant|landlord|planned residential|"
     r"\brent(?:s|al|als)?\b|eviction|construction code", "housing_land"),
    (r"\bvehicle|\bmotor|highway|\broad(?:s|way|ways)?\b|\bbridge|\btransit\b|speed camera|automated speed|\bparking|"
     r"bicycle|\brail(?:s|road|roads|way|ways)?\b|aviation|\bdriver|\btraffic\b", "transport"),
    (r"\btax|budget|appropriat|revenue|fiscal|\bbonds?\b|\bdebt", "tax_budget"),
    (r"school|student|teacher|college|universit|education", "education"),
    (r"health|hospital|medical|medicaid|nursing|pharmac|\bmental(?:ly)?\b|disabilit|child care|welfare|human services|"
     r"opioid|prescription", "health_human"),
    (r"police|firearm|\bguns?\b|crime|criminal|prison|sentenc|\bcourts?\b|judicial|emergency|fire compan|ambulance|"
     r"victim|veteran|counterdrug|controlled substance|trafficking", "safety_justice"),
    (r"energy|gas well|natural gas|electric|utility|utilities|water|sewer|environment|pollution|climate|waste|"
     r"recycl|solar|\bwind\b|agricultur|\bfarm|\bfish|game commission", "env_energy"),
    (r"\bwages?\b|\blabor\b|employ|worker|pension|retirement|unemployment|collective bargaining", "labor"),
    (r"licens|business|commerce|consumer|insurance|banking|gaming|gambling|liquor|cannabis|marijuana|corporation|"
     r"professional", "business_econ"),
    (r"election|voter|ballot|\bethic|lobby|public official|open records|right.to.know|government|municipalit|"
     r"township|borough|county|constitution|redistrict", "govt_ethics"),
    (r"\bparks?\b|recreation|\barts\b|museum|historic|\bsports?\b|tourism|library", "parks_arts"),
]

# ---- 4. committees: (regex over the committee name, area). One vote each, distinct areas only.
# POOLED committees take bills for procedural or money reasons and say nothing about the subject: ignored.
POOLED = re.compile(r"^(?:appropriations|rules(?: and executive nominations)?|intergovernmental operations)$", re.I)
COMMITTEE_RULES = [
    (r"housing|urban affairs", "housing_land"), (r"local government", "govt_ethics"), (r"transportation", "transport"),
    (r"energy|environmental|game|fisheries|agriculture|communications and technology", "env_energy"),
    (r"health|human services|aging|children|youth", "health_human"), (r"education", "education"),
    (r"judiciary|law and justice|veterans|emergency", "safety_justice"), (r"labor", "labor"),
    (r"banking|insurance|^finance$", "tax_budget"),
    (r"commerce|consumer|professional licensure|liquor|gaming|community, economic|economic", "business_econ"),
    (r"state government|elections", "govt_ethics"), (r"tourism|recreational|arts|cultural", "parks_arts"),
]

# ---- 5. honors: a resolution that only recognizes people, days or groups has no policy content (shared_areas.csv:
# ceremonial). HONOR_VOTES is more than title words (two areas, two votes each) and committees can add together,
# so it decides. At three votes a policy word plus a committee tied it and the tie went to the area listed first:
# an audit found 290 of 5,730 honors landed in a policy area.
HONOR_VOTES = 9
HONOR = re.compile(
    r"^(?:a |an )?(?:concurrent |joint )?resolution (?:recognizing|honoring|congratulating|commending|designating|"
    r"observing|memorializing|paying tribute|expressing (?:sincere )?(?:gratitude|condolences|thanks))"
    r"|\bin honor of\b|\bin memory of\b", re.I)

# ---- 6. words that name WHO is asked to act, not what the bill is about. Removed before the title patterns run.
ACTORS = re.compile(
    r"legislative budget and finance committee|joint state government commission|legislative reference bureau|"
    r"committee on rules|legislative data processing committee|\bauditor general\b|independent fiscal office", re.I)
# a constitutional amendment is about how government works, whatever it amends: one vote for govt_ethics
CONSTITUTION = re.compile(r"amendments? to the constitution", re.I)

# ---- 7. co-sponsorship memos (build_memo_areas.py). A memo is a letter, not an act: it has no committee and seldom
# prints a statute the way a bill does. What it does have is the bill it brings back, a plain title and an opening.
#
# PRIOR_BILL: the votes for the area of the earlier bill a memo says it brings back. More than any words, unless that
# bill's own area was a guess (a score under 3).
PRIOR_BILL, PRIOR_BILL_WEAK = 5, 2
# Laws by the names memos use. A named law gets three votes, like a statute title on a bill.
MEMO_LAW_RULES = [
    (r"Vehicle Code|Title 75\b|State Highway Law", "transport"),
    (r"Crimes Code|Title 18\b|Title 42\b|Title 61\b|Judicial Code|Sentencing Code|Dog Law|Controlled Substance", "safety_justice"),
    (r"Public School Code|Charter School Law", "education"),
    (r"Tax Reform Code|Taxpayer Relief Act|Local Tax Enabling Act", "tax_budget"),
    (r"Municipalities Planning Code|Landlord and Tenant Act|Uniform Construction Code|Pennsylvania Construction Code|"
     r"Uniform Planned Community Act|Uniform Condominium Act|Title 68\b|Eminent Domain Code", "housing_land"),
    (r"Election Code|Right[- ]to[- ]Know Law|Sunshine Act|Lobbying Disclosure|Public Official and Employee Ethics|"
     r"(?:First|Second|Third|County) Class (?:Township|City|County) Code|Borough Code|County Code|Procurement Code", "govt_ethics"),
    (r"Human Services Code|Public Welfare Code|Health Care Facilities Act|Medical Practice Act|Child Protective Services Law|"
     r"Older Adults Protective Services Act|Human Relations Act|Title 23\b", "health_human"),
    (r"Prevailing Wage Act|Minimum Wage Act|Workers.? Compensation Act|Unemployment Compensation Law|Child Labor Act|"
     r"Public Employe+ Relations Act", "labor"),
    (r"Liquor Code|Unfair Trade Practices|Small Games of Chance|Race Horse|Title 4\b", "business_econ"),
    (r"Public Utility Code|Title 66\b|Game (?:and Wildlife )?Code|Title 34\b|Fish and Boat Code|Title 30\b|Oil and Gas Act|"
     r"Clean Streams Law|Safe Drinking Water Act|Solid Waste Management Act|Alternative Energy Portfolio Standards", "env_energy"),
]
# Words memos use that bill titles seldom do. They add to TITLE_RULES for memos only, so no bill's area changes.
MEMO_WORD_RULES = [
    (r"\bHOAs?\b|homeowners?.? association|affordable homes?\b|codes? enforcement|tangled titles?|common interest ownership|mechanics.? lien|residential buildings?|manufactured home|mobile home|real estate transfer|home ?buyer|homeless|specific plans?\b|"
     r"land use|\bblight|\brenters?\b|land banks?\b|first[- ]time home", "housing_land"),
    (r"\bPennDOT\b|\bSEPTA\b|\bpublic transportation|license plates?|\bpedestrian|\bscooters?|\bturnpike|\bemissions? (?:inspection|test)|"
     r"\bschool bus|\btruck|speed limit|\bMotorcycl|\bhelmet|distracted driving|driver.?s licen|\bREAL ID\b", "transport"),
    (r"unclaimed property|rebates?\b|\bbudget", "tax_budget"),
    (r"\bpre-?k\b|kindergarten|curriculum|classroom|literacy|\bspecial education|\btutor|\bPASSHE\b|\bPHEAA\b|tuition", "education"),
    (r"\bimmigrant|\binsulin|cost-sharing|co-?pay(?:s|ment)?\b|abortion|reproductive|\bpatients?\b|\bdoctors?\b|physician|\bnurses?\b|childcare|child care|child abuse|child support|child fatality|"
     r"foster|adoption|\bautis|dementia|alzheimer|\bcancer|vaccin|immuniz|naloxone|overdose|addiction|recovery house|\bdialysis|"
     r"\bSNAP\b|\bTANF\b|medicare|older adult|senior citizen|\belder|\bblindness|\bdeaf|hospice|blood|maternal|midwi|doula|surrogacy|"
     r"trans (?:kids|youth|people)|transgender|gender|LGBTQ|discriminat|\bfood (?:insecurity|allerg|safety)|baby food|audiolog|"
     r"psychiatr|psycholog|suicide|dental|dentist|\bEMTs?\b|\bADA\b|surviv(?:or|ing) benefits", "health_human"),
    (r"law enforcement|\bprosecut|search warrant|\bparole|probation|incarcerat|inmate|correctional|death penalty|\btheft\b|\barson|\bassault|\babuser\b|"
     r"animal (?:abuse|cruelty|kidnapping|fighting)|humane officers?|pigeon shoot|offenses?\b|offenders?\b|felony|misdemeanor|penalt(?:y|ies) for|"
     r"\bfirefighter|\bfire and EMS|\bEMS\b|\b911\b|national guard|military|\bstalking|domestic violence|sexual|torture|\bjur(?:y|ies|ors?)\b|"
     r"\bjudges?\b|statute of limitations|detention|\bICE\b|human remains|\bbail\b|expunge|clean slate|pornograph|extreme risk", "safety_justice"),
    (r"data cent(?:er|re)|native species|invasive|hunting|trapp(?:er|ing)|trap inspections|\bdeer\b|forest|\bnuclear|\bcoal\b|oil and gas|fracking|hydrogen|"
     r"\bPFAS\b|microplastic|paraquat|pesticide|broadband|\bbattery|renewable|wildlife|stormwater|\bPUC\b|carbon (?:capture|dioxide)", "env_energy"),
    (r"equal pay|rest breaks|pay range|overtime|paid (?:family|sick|leave)|family (?:and medical )?leave|\bunions?\b|apprentice|workforce|\bPSERS\b|\bSERS\b|"
     r"job postings?|\bjobs?\b|non-?compete", "labor"),
    (r"\bfantasy sports|\bscams?\b|\bticket(?:ing|s)?\b|surveillance pricing|digital goods|wineries|brewer|distiller|restaurant|kitchen|robocall|spam|"
     r"social media|data privacy|artificial intelligence|\bAI\b|chatbot|deepfake|cosmetolog|\bsalons?\b|booth rental|\bsmall businesses|tobacco|vap(?:e|ing)\b|"
     r"skill games?|streaming|warranty|right to repair|price gouging|antitrust|open markets|funeral", "business_econ"),
    (r"general assembly|\bjournalis|\blegislators?\b|regulatory review|\bREINS\b|state flag|\bvot(?:e|ing)\b|\bcampaign|\bstate holiday|term limits|"
     r"\bcandidates?\b|\bcongress\b.{0,40}\bamendment|name change|state agenc", "govt_ethics"),
    (r"playground|\btrails\b|state (?:dog|bird|fossil|insect|symbol)|\bsemiquincentennial|America250", "parks_arts"),
]
# Taken out before words are matched: a chair in a salon, a rental car and a prison cell are not housing.
MEMO_NOT_HOUSING = re.compile(r"\brental (?=cars?\b|vehicles?\b)|(?<=booth )rentals?\b|\bhousing (?=of (?:juveniles|inmates|prisoners))", re.I)
# A memo for a resolution that only recognizes. "Designating" a road or an agency is not matched: only a day, week or month.
MEMO_HONOR = re.compile(
    r"^(?:a |an )?(?:(?:concurrent |joint |house |senate )?resolution[ :\-–]*)?(?:to )?(?:recogni[zs](?:e|ing)|honor(?:ing)?|congratulat(?:e|ing)|"
    r"commend(?:ing)?|celebrat(?:e|ing)|commemorat(?:e|ing)|observing|paying tribute)\b"
    r"|\b(?:awareness|appreciation|recognition|remembrance|heritage|pride|history|memorial) (?:day|week|month)\b"
    r"|\bdesignat(?:e|ing)\b.{0,60}\b(?:day|week|month)\b"
    r"|\b(?:day|week|month)[”\"]? (?:in pennsylvania|resolution)\b"
    r"|\b(?:day|week|month)\b.{0,45}\b20\d\d$"
    r"|\b(?:day|week|month)[”\"]?$"
    r"|\bbirthday\b|\bcondolence resolution\b", re.I)
# These open like an honor and are not one: a policy finding, a law, or a holiday that is only a date.
MEMO_NOT_HONOR = re.compile(r"\bcris[ie]s\b|\bemergency\b(?! medical)|\bepidemic\b|\b(?:act|law|package)$|(?:election|labor|per|same|leap) day\b|state holiday", re.I)
