"""Build the 2025-26 leadership and committee-chair records from the caucuses' own announcements.

    python3 scripts/leadership_2025.py

Writes leadership/2025/<chamber>/<post_id>.toml. The lists below were read on 2026-12-23 from the pages in SRC.
Each name is matched to the member seated in that chamber and district (or with that surname) in 2025-26; a name
that matches no one, or more than one, stops the script. Standard library only.

Not covered: House Republican committee chairs other than Appropriations and Policy (no caucus list found), and
changes during the session, except the Senate Republican whip.
"""
import glob
import json
import os
import re
import tomllib
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READ = "2026-12-23"
START = "As announced for the start of the session; later changes aren't recorded."
SRC = {
    "hd": ("PoliticsPA", "2025-01-07", "https://politicspa.com/house-dems-select-leadership-committee-chairs-for-2025-26/140357/", START),
    "hr": ("WGAL", "2024-11-12", "https://www.wgal.com/article/pennsylvania-lawmakers-announce-leadership-teams-2025-26-session/62898208", START),
    "sd": ("PoliticsPA", "2024-11-13", "https://politicspa.com/pa-senate-democratic-caucus-elects-leadership-team/139871/", START),
    "sdc": ("PA Senate Democratic Caucus", "2025-01-08", "https://pasenate.com/pennsylvania-senate-democratic-caucus-announces-committee-chairs-for-2025-26-legislative-session/", START),
    "sr": ("Senate Republican Caucus", "2024-11-13", "https://senatorward.com/2024/11/13/senate-republicans-re-elect-leadership-team-for-2025-26-legislative-session/", START),
    "srw": ("Sen. Langerholc's Senate website", READ, "https://senatorlangerholc.com/", "Succeeded Ryan Aument, who was re-elected whip in November 2024 and left the Senate before the session."),
    "src": ("Pennsylvania Senate Republicans", READ, "https://www.pasenategop.com/committees/", "As the caucus's committee page listed it on 2026-12-23, after the session ended."),
}
HD, HR = "House Democrats (majority)", "House Republicans (minority)"
SD, SR = "Senate Democrats (minority)", "Senate Republicans (majority)"

LEADERS = [
    ("house", HD, "hd", [("Speaker", "Joanna McClinton"), ("Majority Leader", "Matt Bradford"), ("Majority Whip", "Mike Schlossberg"),
        ("Appropriations Chair", "Jordan Harris"), ("Caucus Chair", "Rob Matzie"), ("Caucus Secretary", "Tina Davis"),
        ("Caucus Administrator", "Leanne Krueger"), ("Policy Chair", "Ryan Bizzarro")]),
    ("house", HR, "hr", [("Minority Leader", "Jesse Topper"), ("Minority Whip", "Tim O'Neal"), ("Appropriations Chair", "Jim Struzzi"),
        ("Caucus Chair", "Martina White"), ("Caucus Secretary", "Clint Owlett"), ("Caucus Administrator", "Sheryl Delozier"),
        ("Policy Chair", "David Rowe")]),
    ("senate", SD, "sd", [("Minority Leader", "Jay Costa"), ("Minority Whip", "Tina Tartaglione"), ("Appropriations Chair", "Vincent Hughes"),
        ("Caucus Chair", "Maria Collett"), ("Caucus Secretary", "Steve Santarsiero"), ("Policy Chair", "Nick Miller"),
        ("Caucus Administrator", "Judy Schwank")]),
    ("senate", SR, "sr", [("President Pro Tempore", "Kim Ward"), ("Majority Leader", "Joe Pittman"), ("Appropriations Chair", "Scott Martin"),
        ("Caucus Chair", "Kristin Phillips-Hill"), ("Caucus Secretary", "Camera Bartolotta")]),
    ("senate", SR, "srw", [("Majority Whip", "Wayne Langerholc 35")]),
    ("senate", SR, "src", [("Policy Chair", "Dave Argall 29")]),
]
# Appropriations is a leadership post above. A trailing number is the district the source gives.
CHAIRS = [
    ("house", HD, "hd", "Majority Chair", """Aging and Older Adult Services: Maureen Madden; Agriculture and Rural Affairs: Eddie Day Pashinski;
        Children and Youth: Jeanne McNeill; Commerce: Scott Conklin; Committee on Committees: Dan Miller; Communications and Technology: Joe Ciresi;
        Consumer Protection, Technology and Utilities: Danilo Burgos; Education: Pete Schweyer; Energy: Elizabeth Fiedler;
        Environmental and Natural Resource Protection: Greg Vitali; Ethics: Pete Schweyer; Finance: Steve Samuelson; Game and Fisheries: Anita Kulik;
        Gaming Oversight: Pat Harkins; Government Oversight: Morgan Cephas; Health: Dan Frankel; Housing and Community Development: Brandon Markosek;
        Human Services: Dan Williams; Insurance: Perry Warren; Intergovernmental Affairs and Operations: Dave Delloso; Judiciary: Tim Briggs;
        Labor and Industry: Jason Dawkins; Liquor Control: Dan Deasy; Local Government: Bob Freeman; Professional Licensure: Frank Burns;
        State Government: Carol Hill-Evans; Tourism, Recreation and Economic Development: Mary Jo Daley; Transportation: Ed Neilson;
        Veterans Affairs and Emergency Preparedness: Jared Solomon"""),
    ("senate", SD, "sdc", "Minority Chair", """Aging and Youth: Maria Collett; Agriculture and Rural Affairs: Judy Schwank; Banking and Insurance: Sharif Street;
        Communications and Technology: Nick Miller; Community, Economic and Recreational Development: Anthony Williams;
        Consumer Protection and Professional Licensure: Lisa Boscola; Education: Lindsey Williams; Environmental Resources and Energy: Carolyn Comitta;
        Finance: Nick Pisciottano; Game and Fisheries: Lisa Boscola; Health and Human Services: Art Haywood;
        Institutional Sustainability and Innovation: Tim Kearney; Intergovernmental Operations: Tina Tartaglione; Judiciary: Amanda Cappelletti;
        Labor and Industry: John Kane; Law and Justice: Wayne Fontana; Local Government: Patty Kim; Rules and Executive Nominations: Jay Costa;
        State Government: Steve Santarsiero; Transportation: Marty Flynn; Urban Affairs and Housing: Nikil Saval;
        Veterans Affairs and Emergency Preparedness: Katie Muth"""),
    ("senate", SR, "src", "Majority Chair", """Aging and Youth: Wayne Langerholc 35; Agriculture and Rural Affairs: Elder Vogel 47; Banking and Insurance: Chris Gebhard 48;
        Communications and Technology: Tracy Pennycuick 24; Community, Economic and Recreational Development: Rosemary Brown 40;
        Consumer Protection and Professional Licensure: Pat Stefano 32; Education: Lynda Schlegel Culver 27; Environmental Resources and Energy: Gene Yaw 23;
        Finance: Scott Hutchinson 21; Game and Fisheries: Greg Rothman 34; Health and Human Services: Michele Brooks 50;
        Institutional Sustainability and Innovation: Frank Farry 6; Intergovernmental Operations: Jarrett Coleman 16; Judiciary: Lisa Baker 20;
        Labor and Industry: Devlin Robinson 37; Law and Justice: Dan Laughlin 49; Local Government: Dawn Keefer 31;
        Rules and Executive Nominations: Joe Pittman 41; State Government: Cris Dush 25; Transportation: Judy Ward 30;
        Urban Affairs and Housing: Joe Picozzi 5; Veterans Affairs and Emergency Preparedness: Doug Mastriano 33"""),
]


def plain(s):
    return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("-", " ")).split()


def seated(chamber):
    out = []
    for f in glob.glob(os.path.join(ROOT, "members", "*.toml")):
        with open(f, "rb") as fh:
            m = tomllib.load(fh)
        for t in m.get("terms", []):
            if t["session_year"] == "2025" and t["chamber"] == chamber:
                out.append((m, t))
    return out


def find(chamber, party, who, people):
    m = re.match(r"(.+?)(?: (\d+))?$", who)
    name, district = plain(m[1]), m[2]
    hits = [(p, t) for p, t in people if t["party"] == party and name[-1] in plain(p["full_name"])
            and (district is None or t["district"] == district)]
    if len(hits) > 1:
        hits = [h for h in hits if plain(h[0]["full_name"])[0][:3] == name[0][:3]]
    if len(hits) != 1:
        raise SystemExit(f"{who} ({chamber} {party}) matches {[h[0]['member_id'] for h in hits]}")
    return m[1], *hits[0]


def main():
    n = 0
    rows = [(c, cau, s, role, who) for c, cau, s, posts in LEADERS for role, who in posts]
    for c, cau, s, kind, text in CHAIRS:
        for item in re.sub(r"\s+", " ", text).split("; "):
            committee, who = item.split(": ")
            rows.append((c, cau, s, f"{committee} {kind}", who.strip()))
    for chamber, caucus, src, role, who in rows:
        party = "D" if "Democrats" in caucus else "R"
        name, m, t = find(chamber, party, who, seated(chamber))
        source, date, url, note = SRC[src]
        slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r" (Majority|Minority) Chair$", " chair", role).lower()).strip("-")
        rec = {"as_of": READ, "caucus": caucus, "chamber": chamber, "district": t["district"], "holder_name": name, "member_id": m["member_id"],
               "note": f"{note} {url}", "post_id": f"{chamber}-{'dem' if party == 'D' else 'rep'}-{slug}", "role": role, "session_year": "2025",
               "source": source, "source_date": date, "status": "Elected" if role in ("Speaker", "President Pro Tempore") else "Announced"}
        if m.get("palegis_bio_id"):
            rec["palegis_bio_id"] = m["palegis_bio_id"]
        d = os.path.join(ROOT, "leadership", "2025", chamber)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, rec["post_id"] + ".toml"), "w", encoding="utf-8") as fh:
            fh.writelines(f"{k} = {json.dumps(rec[k], ensure_ascii=False)}\n" for k in sorted(rec))
        n += 1
        print(f"{role:62} {name:24} {m['full_name']:28} {t['district']}")
    print(n, "posts")


if __name__ == "__main__":
    main()
