r"""The rules for issues (taxonomy/issues/issues.csv). Read by build_issues.py.

A bill or memo gets an issue when a pattern below matches its text, and for no other reason. Patterns match whole words at both ends ("rent" fires on neither "current" nor "rented"): write `\w*` where a word
may go on ("evict\w*").

An issue can have NOT patterns. A text that matches one does not get that issue from words; for example an oil and gas
"lease" is not a renter's lease.

The order of ISSUES is the order issues are listed in on a row.
"""

# Regional planning bodies decide on both transit and road projects, so these phrases give a text both issues.
REGIONAL_PLANNING = [r"(?:metropolitan|rural) planning organizations?", r"transportation planning"]

ISSUES = {
    "zoning_supply": {
        "words": [
            r"zoning", r"rezon\w*", r"accessory dwelling units?", r"land use", r"subdivision and land development", r"Municipalities Planning Code",
            r"housing supply", r"housing production", r"missing middle", r"parking (?:minimum|mandate|requirement)s?",
            r"by[- ]right", r"housing (?:development|construction)", r"residential development", r"transit-oriented",
            r"lot sizes?", r"density", r"single[- ]stair\w*", r"starter homes?",
            r"specific plans?", r"housing accelerators?", r"housing approvals?", r"enough homes",
        ],
        "not": [],
    },
    "affordable_housing": {
        "words": [
            r"affordable housing", r"low[- ]income housing", r"housing affordability", r"Housing Finance Agency",
            r"housing trust fund", r"housing (?:tax )?credits?", r"workforce housing", r"(?:first[- ]time )?home ?buyers?",
            r"down ?payment", r"home repairs?", r"whole[- ]home", r"housing assistance", r"housing authorit(?:y|ies)",
            r"public housing", r"inclusionary", r"housing (?:program|fund)s?", r"PHARE",
            r"Realty Transfer Tax Fund", r"accessible housing", r"senior housing", r"housing for (?:veterans|seniors)",
            r"housing recovery", r"affordable communities",
            r"process of porting",  # moving with a housing voucher
        ],
        "not": [],
    },
    "landlord_tenant": {
        "words": [
            r"landlords?", r"tenan(?:t|ts|cy|cies)", r"evict\w*", r"security deposits?", r"residential leases?",
            r"rental (?:unit|housing|propert|dwelling|assistance|registr|inspection)\w*", r"rent (?:control|stabiliz|increase)\w*",
            r"renters?", r"manufactured home communit\w*", r"mobile home park", r"right to counsel", r"lease-purchase",
            r"rent-to-own", r"Landlord and Tenant Act",
        ],
        "not": [r"oil and gas lease", r"lease(?:s|d)? (?:of|for) (?:state|Commonwealth|public) (?:land|propert)",
                r"tenancy by the entiret\w*"],
    },
    "homelessness": {
        "words": [r"homeless\w*", r"supportive housing", r"emergency shelters?", r"housing first", r"unhoused",
                  r"encampments?"],
        "not": [],
    },
    "vacant_blight": {
        "words": [
            r"blight\w*", r"vacant (?:propert|land|lot|building|structure|home|house)\w*",
            r"abandoned (?:propert|building|home|structure)\w*", r"land banks?", r"conservatorships?",
            r"redevelopment authorit\w*", r"Urban Redevelopment Law", r"code enforcement",
            r"neighborhood (?:improvement|revitalization)", r"sheriff'?s? sales?", r"tax sales?", r"demolition",
        ],
        "not": [],
    },
    "property_tax": {
        "words": [
            r"property tax", r"real estate tax", r"real property tax", r"homestead", r"farmstead", r"rent rebate",
            r"tax rebates?", r"(?:re)?assessments? (?:of|for) (?:real )?propert\w*", r"property (?:re)?assessments?",
            r"Taxpayer Relief Act", r"millage", r"LERTA", r"Local Economic Revitalization Tax Assistance",
            r"tax abatement", r"Consolidated County Assessment Law", r"Fourth to Eighth Class County Assessment",
            r"assessment appeals?", r"clean and green", r"preferential assessment",
        ],
        "not": [],
    },
    "transit": {
        "words": [
            r"mass transit", r"public transit", r"public transportation", r"transit", r"SEPTA",
            r"Southeastern Pennsylvania Transportation Authority", r"Port Authority", r"Pittsburgh Regional Transit",
            r"passenger rail", r"intercity rail", r"Amtrak", r"commuter rail", r"(?:transit|city|public|intercity) bus(?:es)?", r"bus (?:service|route|lane|stop)s?",
            r"paratransit", r"shared[- ]ride",
            *REGIONAL_PLANNING,
        ],
        "not": [r"goods in transit", r"in transit to"],
    },
    "street_safety": {
        "words": [
            r"pedestrians?", r"bicycl\w*", r"bikes?", r"e-bikes?", r"cyclists?", r"crosswalks?", r"sidewalks?",
            r"speed (?:camera|enforcement)s?", r"automated speed", r"red light camera", r"traffic[- ]control signals?",
            r"work zones?", r"school zones?", r"speed limits?", r"complete streets", r"traffic calming",
            r"vulnerable (?:road|highway) users?", r"scooters?", r"rail[- ]trails?", r"multi[- ]use trails?",
            r"Safe Routes to School", r"Vision Zero",
            r"traffic safety", r"distracted driving", r"handheld", r"move over", r"traffic fatalit\w*",
        ],
        "not": [r"drug-free school zones?"],
    },
    "roads_highways": {
        "words": [
            r"highways?", r"roads?", r"roadways?", r"bridges?", r"turnpike", r"Interstate (?:Route|Highway|[0-9]+)", r"I-[0-9]+", r"tolls?",
            r"liquid fuels", r"motor fuels? tax", r"gas tax", r"electric vehicles?", r"charging stations?",
            r"congestion pricing", r"road user charge", r"infrastructure bank", r"potholes?",
            *REGIONAL_PLANNING,
        ],
        "not": [r"on the road to"],
    },
}

# Removed before the patterns run: chapter and act names that say where a change goes, not what it is about, and
# demolition as a kind of trash rather than as a thing done to blighted buildings.
STRIP = [r"rules of the road(?: in general)?", r"State Highway Law", r"Interstate Compacts?",
         r"(?:construction (?:and|or|and/or) )?demolition (?:waste|debris|materials?|sites?)"]

# Newer subjects a reader looks for. A flag is not an issue: it says what the bill is about, for search, and does not
# change its issues.
NEW_ISSUES = {
    "short_term_rentals": [r"short[- ]term rentals?", r"Airbnb", r"vacation rentals?"],
    "data_centers": [r"data cent(?:er|re)s?"],
    "ai": [r"AI", r"artificial intelligence", r"deepfakes?", r"generative", r"algorithmic", r"machine learning",
           r"chatbots?", r"synthetic media"],
    "broadband": [r"broadband", r"high[- ]speed internet", r"internet access"],
    "cannabis": [r"cannabis", r"marijuana", r"adult[- ]use"],
    "covid": [r"COVID", r"coronavirus", r"SARS-CoV", r"pandemic"],
}

# A resolution that only recognizes a person, day or group gets no row at all: "Transit Workers Awareness Day" is not
# transit policy. Unlike the area rules, "memorializing" is not here: in Pennsylvania a resolution memorializing
# Congress asks it to act, and has policy content.
CEREMONIAL = (
    r"^(?:a |an )?(?:concurrent |joint )?resolution (?:recognizing|honoring|congratulating|commending|designating|"
    r"observing|paying tribute|expressing (?:sincere )?(?:gratitude|condolences|thanks))"
)

# A bill that only names a road, bridge or interchange after someone, or names a building or office for a person. It
# keeps whatever issue its words give it except Roads & highways, which it would otherwise inflate.
NAMING = (
    r"(?:designating|renaming|naming) (?:a |the |that )?(?:bridge|portion|section|segment|interchange|highway|road|"
    r"overpass|underpass|memorial|state route|S\.R\.|SR|tunnel|rest area|building|facility)"
)
NAMING_BLOCKS = ["roads_highways"]
