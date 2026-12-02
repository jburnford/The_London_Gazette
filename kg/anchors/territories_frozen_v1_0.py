"""Territory gazetteer for Gazette colonial appointments.

TERRITORIES: list of (label, qid, [regex variants as printed]). Labels/QIDs are copied from the Imperial
Careers KG (col_matching data/{kg,iol}/graph_stage3 colony labels) so Gazette records join directly.
Territories the KG does not cover (mostly pre-1862) have qid=None: they get a label now, grounding later;
QIDs are never guessed.

find_territories(text) -> list of (start, end, label, qid, printed) non-overlapping, longest match first.
"""
import re

T = [
    # --- Caribbean / Atlantic -------------------------------------------------------------
    ("Jamaica", "Q2526023", [r"Jamaica"]),
    ("Barbados Colony", "Q63973349", [r"Barbad(?:o|oe)s", r"Bridgetown"]),
    ("Trinidad and Tobago", "Q116282722", [r"Trinidad(?: and Tobago)?"]),
    ("Tobago", None, [r"(?<!Trinidad and )Tobago"]),
    ("Grenada Colony", "Q3116419", [r"Grenada"]),
    ("St. Vincent Colony", "Q15240384", [r"S(?:ain)?t\.? Vincent"]),
    ("Saint Lucia Colony", "Q15238409", [r"S(?:ain)?t\.? Lucia"]),
    ("Dominica Colony", "Q784", [r"Dominica"]),
    ("Antigua Colony", "Q130386222", [r"Antigua"]),
    ("Saint Kitts and Nevis Colony", "Q1637975", [r"S(?:ain)?t\.? (?:Kitts|Christopher)(?:[- ]Nevis)?(?: and Nevis)?(?:,? and Anguilla)?", r"Nevis"]),
    ("Montserrat", "Q13353", [r"Montserrat"]),
    ("British Virgin Islands", "Q25305", [r"Virgin Islands"]),
    ("British Leeward Islands", "Q1796551", [r"Leeward (?:Charibbee |Caribbee )?Islands"]),
    ("British Windward Islands", "Q2660774", [r"Windward Islands"]),
    ("Bahamas Colony", "Q21815597", [r"Bahama(?:s| Islands)"]),
    ("Bermuda", "Q23635", [r"Bermuda(?:s)?", r"Somers Islands"]),
    ("Turks and Caicos Islands", "Q18221", [r"Turks and Caicos(?: Islands)?"]),
    ("British Honduras", "Q1643555", [r"(?:British )?Honduras", r"Belize"]),
    ("British Guiana", "Q918126", [r"British Guiana"]),
    ("Demerara", "Q1185346", [r"Demerara(?: and Essequibo)?"]),
    ("Berbice", "Q675322", [r"Berbice"]),
    ("Falkland Islands", "Q9648", [r"Falkland Islands"]),
    ("St. Helena", "Q34497", [r"S(?:ain)?t\.? Helena"]),
    # --- North America ----------------------------------------------------------------------
    ("Dominion of Canada", "Q16", [r"Dominion of Canada"]),
    ("Province of Canada", "Q1121436", [r"Province of Canada"]),
    ("Upper Canada", "Q795427", [r"Upper Canada"]),
    ("Lower Canada", None, [r"Lower Canada"]),
    ("Province of Quebec (1763-1791)", None, [r"Province of Quebec"]),
    ("Quebec", "Q176", [r"Quebec", r"Montreal"]),
    ("Ontario", "Q1904", [r"Ontario", r"Toronto"]),
    ("Nova Scotia (Province)", "Q1952", [r"Nova Scotia"]),
    ("New Brunswick (Province)", "Q1965", [r"New Brunswick"]),
    ("Prince Edward Island (Province)", "Q1978", [r"Prince Edward(?:'s)? Island", r"Island of S(?:ain)?t\.? John"]),
    ("Cape Breton", None, [r"Cape Breton"]),
    ("Colony of Newfoundland", "Q2984260", [r"Newfoundland"]),
    ("British Columbia", "Q1973", [r"British Columbia"]),
    ("Colony of Vancouver Island", "Q2510000", [r"Vancouver(?:'s)? Island", r"Island of Vancouver"]),
    ("Manitoba", "Q1948", [r"Manitoba"]),
    ("Saskatchewan", "Q1989", [r"Saskatchewan"]),
    ("Alberta", "Q1951", [r"Alberta"]),
    ("Massachusetts Bay", None, [r"Massachuset(?:t)?s(?:[- ]Bay)?"]),
    ("New Hampshire", None, [r"New Hampshire"]),
    ("New York (colony)", None, [r"(?:Province of )?New[- ]York"]),
    ("New Jersey", None, [r"New[- ]Jersey"]),
    ("Pennsylvania", None, [r"Pennsylvania"]),
    ("Virginia", None, [r"Virginia"]),
    ("Maryland", None, [r"Maryland"]),
    ("North Carolina", None, [r"North Carolina"]),
    ("South Carolina", None, [r"South Carolina"]),
    ("Georgia (colony)", None, [r"(?:Province of )?Georgia(?= |,|\.|;|$)"]),
    ("East Florida", None, [r"East Florida"]),
    ("West Florida", None, [r"West Florida"]),
    # --- Europe / Mediterranean -------------------------------------------------------------
    ("Gibraltar", "Q1410", [r"Gibraltar"]),
    ("Minorca", None, [r"Minorca"]),
    ("Malta", "Q6744657", [r"Malta", r"Valletta|Valetta"]),
    ("Ionian Islands", "Q1063498", [r"Ionian Islands"]),
    ("Heligoland", None, [r"Heligoland"]),
    ("Cyprus", "Q15240466", [r"Cyprus"]),
    ("Palestine", "Q193714", [r"Palestine"]),
    ("Transjordan", "Q1121819", [r"Trans-?[Jj]ordan"]),
    # --- Africa ------------------------------------------------------------------------------
    ("Cape Colony", "Q370736", [r"Cape of Good Hope", r"Cape Colony", r"Cape Town"]),
    ("Colony of Natal", "Q1301901", [r"Natal"]),
    ("Zululand", "Q729768", [r"Zululand"]),
    ("Griqualand West", "Q2547918", [r"Griqualand West"]),
    ("Transvaal Colony", "Q1187978", [r"Transvaal"]),
    ("Orange River Colony", "Q1142179", [r"Orange River Colony"]),
    ("Union of South Africa", "Q193619", [r"Union of South Africa"]),
    ("Basutoland", "Q2340665", [r"Basutoland"]),
    ("Bechuanaland Protectorate", "Q747314", [r"Bechuanaland"]),
    ("Swaziland", "Q1050", [r"Swaziland"]),
    ("Southern Rhodesia", "Q750583", [r"Southern Rhodesia"]),
    ("Northern Rhodesia", "Q953903", [r"Northern Rhodesia"]),
    ("Nyasaland", "Q1649306", [r"Nyasaland"]),
    ("British Central Africa Protectorate", "Q2642989", [r"British Central Africa"]),
    ("Sierra Leone Colony and Protectorate", "Q30059027", [r"Sierra Leone", r"Freetown"]),
    ("Gambia Colony and Protectorate", "Q3557236", [r"(?:the )?Gambia"]),
    ("British Gold Coast", "Q503623", [r"Gold Coast", r"Accra"]),
    ("Ashanti", "Q96372444", [r"Ashanti"]),
    ("Lagos Colony", "Q472146", [r"Lagos"]),
    ("Southern Nigeria Protectorate", "Q2062030", [r"Southern Nigeria"]),
    ("Northern Nigeria", "Q585408", [r"Northern Nigeria"]),
    ("Colony and Protectorate of Nigeria", "Q2046345", [r"Nigeria"]),
    ("Oil Rivers Protectorate", "Q2566427", [r"Oil Rivers", r"Niger Coast Protectorate"]),
    ("British Cameroons", "Q1028835", [r"Cameroons"]),
    ("British Togoland", "Q797527", [r"Togoland"]),
    ("Senegambia", None, [r"Senegambia", r"Senegal"]),
    ("Kenya, Colony & Protectorate of", "Q2538511", [r"Kenya", r"Nairobi"]),
    ("East Africa Protectorate", "Q876185", [r"East Africa Protectorate"]),
    ("Uganda", "Q1097943", [r"Uganda"]),
    ("Tanganyika Territory", "Q158725", [r"Tanganyika"]),
    ("Zanzibar", "Q3574782", [r"Zanzibar"]),
    ("British Somaliland", "Q662653", [r"Somaliland"]),
    ("Sudan, Anglo-Egyptian", "Q541455", [r"Sudan"]),
    ("Mauritius", "Q12053604", [r"Mauritius", r"Port Louis"]),
    ("Seychelles", "Q21821453", [r"Seychelles"]),
    ("Aden Colony", "Q49910", [r"Aden"]),
    # --- Asia ---------------------------------------------------------------------------------
    ("Ceylon", "Q918153", [r"Ceylon", r"Colombo"]),
    ("Hong Kong", "Q1054923", [r"Hong[- ]?Kong"]),
    ("Straits Settlements", "Q376178", [r"Straits Settlements"]),
    ("Singapore Crown Colony", "Q4373718", [r"Singapore"]),
    ("Malacca Settlement", "Q7621163", [r"Malacca"]),
    ("Federated Malay States", "Q1400154", [r"Federated Malay States", r"Kuala Lumpur"]),
    ("Federation of Malaya", "Q1479726", [r"Federation of Malaya"]),
    ("Labuan", "Q6420545", [r"Labuan"]),
    ("British North Borneo", "Q1147441", [r"North Borneo"]),
    ("Sarawak", "Q1658411", [r"Sarawak"]),
    ("Weihaiwei", "Q15939896", [r"Wei-?hai-?wei"]),
    ("Burma", "Q2376315", [r"Burma"]),
    ("Indian Empire (British Raj)", "Q129286", [r"(?:East )?India(?! Company)(?! House)"]),
    ("Bengal Presidency (Company)", "Q817165", [r"Bengal", r"Fort William", r"Calcutta"]),
    ("Madras Presidency", "Q1772596", [r"Madras", r"Fort S(?:ain)?t\.? George"]),
    ("Punjab Province", "Q2629708", [r"Punjab", r"Lahore"]),
    ("United Provinces", "Q2160037", [r"United Provinces(?! of (?:the )?(?:Rio|River|La Plata|Netherlands|Central America|South America|New Granada))", r"North[- ]Western Provinces", r"Allahabad"]),
    ("Central Provinces", "Q521864", [r"Central Provinces"]),
    ("Sind Province", "Q7522091", [r"Sind", r"Karachi|Kurrachee"]),
    ("Assam Province (Restored)", "Q17513379", [r"Assam"]),
    ("Bihar and Orissa", "Q4907084", [r"Bihar(?: and Orissa)?", r"Patna"]),
    ("North-West Frontier Province", "Q4412467", [r"North[- ]West Frontier"]),
    ("Bombay Presidency (Company)", "Q891827", [r"Bombay"]),
    ("Rangoon (Burma)", "Q2376315", [r"Rangoon"]),
    # --- Pacific / Australasia ----------------------------------------------------------------
    ("New South Wales", "Q18348382", [r"New South Wales", r"Sydney"]),
    ("Victoria (Colony)", "Q56850459", [r"(?:[Cc]olony of |[Ss]tate of )Victoria", r"Melbourne"]),
    ("Queensland", "Q28401203", [r"Queensland", r"Brisbane"]),
    ("South Australia", "Q35715", [r"South Australia", r"Adelaide"]),
    ("Western Australia", "Q57676556", [r"Western Australia"]),
    ("Tasmania", "Q5148519", [r"Tasmania", r"Van Diemen'?s Land", r"Hobart(?:[- ]Town)?"]),
    ("Commonwealth of Australia", "Q408", [r"Commonwealth of Australia"]),
    ("New Zealand", "Q664", [r"New Zealand", r"Auckland"]),
    ("Fiji", "Q5148320", [r"Fiji"]),
    ("Tonga Protectorate", "Q17197946", [r"Tonga"]),
    ("British Solomon Islands", "Q13410267", [r"Solomon Islands"]),
    ("Gilbert and Ellice Islands", "Q1050859", [r"Gilbert and Ellice"]),
    ("British Western Pacific Territories", "Q1545934", [r"Western Pacific"]),
    ("New Hebrides", "Q752431", [r"New Hebrides"]),
    ("British New Guinea", "Q2645837", [r"British New Guinea"]),
    ("Territory of Papua", "Q530560", [r"Papua"]),
]

_ALT = []
for label, qid, pats in T:
    for p in pats:
        _ALT.append((re.compile(r"(?<![A-Za-z])" + p + r"(?![A-Za-z])"), label, qid))


def find_territories(text):
    hits = []
    for rx, label, qid in _ALT:
        for m in rx.finditer(text):
            hits.append((m.start(), m.end(), label, qid, m.group(0)))
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    out, last = [], -1
    for h in hits:
        if h[0] >= last:
            out.append(h); last = h[1]
    return out
