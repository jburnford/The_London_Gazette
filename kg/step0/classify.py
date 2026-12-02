"""Rule-based notice-type classifier for London Gazette notices (step 0 census).

classify(notice_text, section, year) -> (type, family)
Rules are ordered: the first match wins. Each rule looks at the section heading, the notice head
(first ~600 chars) or the whole text. Families group types by the kind of entities they carry:
  person-legal   people in legal/financial proceedings (bankrupt, insolvent, deceased, partners)
  company        companies and firms
  state          appointments, honours, commissions, royal/state acts
  military       commissions, promotions, despatches, prize
  news           early news dispatches and addresses
  property/local private bills, transport, land, ecclesiastical, local orders
  economic       price returns, bank accounts, tenders (often tables)
  other / furniture
"""
import re

def R(p):
    return re.compile(p, re.I | re.S)

# (type, family, where, regex)   where in {"head", "sect", "text", "any"}; "any" = section or head
RULES = [
    ("bankruptcy_dividend", "person-legal", "head", R(r"amount per £|when payable|where payable|first or final,? or otherwise|last day for receiving proofs")),
    ("bankruptcy_discharge_release", "person-legal", "head", R(r"date of release|date of (?:order of )?discharge|nature of order made")),
    ("bankruptcy_receiving_order", "person-legal", "head", R(r"date of filing petition|date of receiving order|no\. of receiving order")),
    ("bankruptcy_meeting_exam", "person-legal", "head", R(r"date of first meeting|date of public examination|place of (?:first )?meeting")),
    ("bankruptcy_adjudication", "person-legal", "head", R(r"date of adjudication")),
    ("bankruptcy_trustee_appt", "person-legal", "head", R(r"date of (?:certificate of )?appointment|trustee'?s name,? address")),
    ("bankruptcy_receiving_order", "person-legal", "any", R(r"receiving orders?\b|no\. of receiving order|date of receiving order")),
    ("bankruptcy_adjudication", "person-legal", "any", R(r"^\W*adjudications?\b|adjudged (?:a )?bankrupt|adjudicated bankrupt|date of adjudication")),
    ("bankruptcy_meeting_exam", "person-legal", "any", R(r"first meetings and public examinations|date of first meeting|public examination")),
    ("bankruptcy_dividend", "person-legal", "any", R(r"\bdividends?\b.{0,80}(?:in the pound|declared|intended)|notices? of dividends|first and final dividend")),
    ("bankruptcy_discharge_release", "person-legal", "any", R(r"orders? of discharge|application for discharge|release of trustees?|certificate.{0,40}bankrupt|allowed his certificate")),
    ("bankruptcy_trustee_appt", "person-legal", "any", R(r"appointments? of trustees?|trustee.{0,40}appointed|name of trustee")),
    ("bankruptcy_commission", "person-legal", "head", R(r"commission of bankrupt|fiat in bankruptcy|\bfiat\b.{0,60}(?:bankrupt|against)|bankrupts?\b.{0,120}(?:surrender|assignees|commissioners)|commissioners in a commission")),
    ("bankruptcy_other", "person-legal", "any", R(r"bankruptcy act|\bbankrupt|court of bankruptcy|liquidation by arrangement|composition with (?:his |their )?creditors|petition.{0,40}bankruptcy|no\. of matter|amount per £|court—|first or final, or otherwise|debtor'?s name")),
    ("insolvent_debtor", "person-legal", "any", R(r"insolvent debtors?|relief of insolvent|prisoners?.{0,60}(?:gaol|prison|fleet|king'?s bench|marshalsea)|lords'? act|petitioning creditor|debtors'? prison|on their own petitions|(?:first|second|third) notice\b")),
    ("deed_of_arrangement", "person-legal", "any", R(r"deeds? of arrangement|deed of assignment.{0,80}creditors|assignment.{0,40}for the benefit of.{0,20}creditors|indenture.{0,300}(?:assign|convey).{0,200}(?:creditors|trust)|for the benefit of (?:all )?(?:his|her|their|the) creditors")),
    ("chancery_decree", "person-legal", "head", R(r"pursuant to (?:a|an) (?:decree|order) of the (?:high )?court of chancery|court of chancery|master in chancery|pursuant to a decree")),
    ("deceased_estate", "person-legal", "any", R(r"trustee act|law of property.{0,30}act|(?:claims|demands) (?:against|upon) the estate|estate of .{0,200}deceased|deceased.{0,300}(?:claims|demands|creditors)|next of kin|who died .{0,80}(?:on|at|there)|\(estate about|is still living|if living|unclaimed|treasury solicitor|bona vacantia|^\W*(?:re\s+)?[A-Z][^\n]{2,90}?,?\s*(?:widow,?\s*|spinster,?\s*)?deceased\b|relieve trustees|22nd and 23rd vic")),
    ("partnership_dissolution", "company", "any", R(r"partnerships? dissolved|partnership.{0,450}(?:dissolved|dissolution)|co-?partnership.{0,250}dissolved")),
    ("company_winding_up", "company", "any", R(r"winding[\s-]*up|liquidators?\b|voluntary liquidation|in liquidation|members'? voluntary|creditors'? voluntary")),
    ("company_resolution_meeting", "company", "any", R(r"extraordinary general meeting|special resolution|companies acts?|joint[\s-]*stock compan|limited liability|struck off the register|company limited|\blimited\.?\b.{0,60}notice|general court of (?:the )?proprietors|proprietors of (?:the|this) company|shareholders|half-yearly general meeting|hearing of the said petition")),
    ("name_change", "other", "head", R(r"renounce.{0,40}(?:former )?surname|deed poll|assume.{0,30}surname|change of name|in lieu of (?:his|her|my) surname|take and use the surname")),
    ("naturalisation", "state", "any", R(r"naturali[sz]ation|certificates? of naturali")),
    ("honours_awards", "state", "any", R(r"order of the british empire|victoria cross|military cross|distinguished (?:service|conduct|flying)|knight(?:s)? (?:grand cross|commander|bachelor)|companions? of the (?:bath|order)|\bm\.b\.e\.|\bo\.b\.e\.|\bc\.b\.e\.|honours? list|birthday honours|new year honours|conferr.{0,40}(?:dignity|decoration|honour of knighthood)|order of saint|most distinguished order|most honourable order|royal victorian order|imperial service order|king.s police medal")),
    ("despatch", "military", "head", R(r"(?:^|\n)(?:\*\*)?(?:SIR|MY LORD|MY LORDS)\b,|i have the honou?r to (?:report|transmit|acquaint|inclose|enclose)|despatch(?:es)? (?:have been|has been) received|dispatch(?:es)? (?:have been|has been) received|extract of a letter|copy of a letter from|general order\b|governor[\s-]general.{0,80}(?:received|order|pleased)")),
    ("prize_money", "military", "any", R(r"\bprize\b.{0,60}(?:money|proceeds|captured|condemned|distribution)|head[\s-]*money|salvage.{0,40}(?:paid|distribution)|captured by his majesty|bounty money")),
    ("notice_to_mariners", "property/local", "any", R(r"notice to mariners|lighthouse|light[\s-]*vessel|buoy|trinity house|hydrographic|harbour department")),
    ("tender_contract", "economic", "any", R(r"\btenders?\b|contracts? for|proposals.{0,60}(?:supply|furnish)|victualling|navy[\s-]office.{0,200}(?:contract|supply)|sealed")),
    ("customs_excise_sale", "economic", "any", R(r"commissioners of (?:his|her) majesty'?s customs|long room|custom[\s-]*house.{0,80}sale|excise office|seized goods")),
    ("military_commission", "military", "any", R(r"war office|admiralty|air ministry|regiment|to be (?:temp\.? )?(?:lieut|capt|major|ensign|cornet|2nd lt|second lieut|lt\.?)|\bvice\b.{0,60}(?:promoted|resigned|deceased)|gent\.? to be|brevet|territorial (?:army|force)|militia|yeomanry|volunteers?\b.{0,40}(?:to be|resigns)|royal navy.{0,80}(?:promot|appoint)|commissions? signed|relinquish(?:es)? (?:his|the) comm|commn\.|retains the rank|temp\.? 2nd lt|\blt\.-col|\bcapt\.|\b2nd lt\.|staff corps|indian army|royal air force|royal marines|half-pay|gazetted")),
    ("state_appointment", "state", "head", R(r"(?:king|queen|majesty|royal highness|prince regent|lords? justices|lord lieutenant)\b.{0,40}(?:has|have|hath) been (?:graciously )?pleased to (?:appoint|nominate|constitute|approve|grant|give and grant|direct letters patent|confer)|letters patent.{0,80}(?:passed|great seal)|to be (?:his|her) majesty'?s|to be sheriff|appointed (?:to be|sheriff|consul)|sheriffs? appointed|lieutenancy|deputy lieutenants?|commission.{0,30}(?:of the peace|signed by the lord lieutenant)|consul\b.{0,60}(?:approved|exequatur)")),
    ("election_return", "state", "head", R(r"member(?:s)? (?:elected|returned) to serve|crown office.{0,200}elected|writ.{0,40}election|in the room of|chiltern hundreds|returned to serve")),
    ("royal_order_proclamation", "state", "any", R(r"by the king,? a proclamation|by the queen,? a proclamation|a proclamation\b|at the court (?:at|of)|order in council|orders? in council|privy council|present,?\s.{0,60}(?:king|queen)'?s most excellent majesty|his majesty in council|her majesty in council|statutory (?:rules|instruments)|regulations? (?:made|dated)|royal warrant|^\W*by the (?:king|queen)\b|acts? of parliament now in force")),
    ("address_to_crown", "news", "head", R(r"humble address|may it please your|most excellent majesty|most gracious sovereign|most dread sovereign|your majest(?:y|ies)'?s? most (?:dutiful|loyal|obedient)")),
    ("parliamentary_bill", "property/local", "any", R(r"in parliament\.?\s*[—-]?\s*session|application (?:is intended to be|will be) made to parliament|intended to (?:apply|make application) to parliament|bill (?:to be|will be) (?:introduced|presented|deposited)|private bill|provisional order")),
    ("transport_order", "property/local", "any", R(r"minister of transport|road traffic act|ministry of transport|highways? act|stopping up|light railways?|railway.{0,40}(?:order|act)|tramways?|civil aviation|town and country planning|compulsory purchase|housing act|acquisition of land|to (?:alter|divert|stop up).{0,60}(?:footpath|highway|road)|footpaths?\b|roads, footpaths")),
    ("ecclesiastical", "property/local", "any", R(r"ecclesiastical commissioners|church commissioners|benefice|parish(?:es)? of .{0,80}(?:united|district|patronage)|consecrat|chapelry|tithe")),
    ("land_enclosure_estate_sale", "property/local", "any", R(r"inclosure|enclosure commissioners|land registry|to be (?:sold|lett?)\b|sale by auction|copyhold|land tax|number of title|the applicant")),
    ("corn_sugar_returns", "economic", "any", R(r"average prices? of (?:british )?(?:corn|grain|sugar)|corn returns?|quarters? of (?:wheat|barley|oats)|per (?:quarter|cwt)|imperial (?:measure|bushel)|muscovado|aggregate average|wheat.{0,120}barley|barley.{0,120}oats|quantities sold|british corn")),
    ("animal_disease_order", "property/local", "any", R(r"board of agriculture|swine[\s-]fever|foot[\s-]and[\s-]mouth|anthrax|rabies|diseases of animals|infected (?:area|place)|glanders|cattle plague|pleuro[\s-]pneumonia|sheep[\s-]scab|bovine|administrative county.{0,80}descriptions of areas")),
    ("trade_return", "economic", "any", R(r"\bimports?\b.{0,80}\bexports?\b|board of trade returns?|accounts? relating to trade")),
    ("bank_return", "economic", "any", R(r"bank of england.{0,80}(?:account|return|issue|circulation|week ending)|issue department|banking department|an account pursuant to the act|joint stock bank|bank notes? (?:in circulation|issued)|bullion|government securities|proprietors'? capital|other securities|name, title,? and principal place|average amount|exchequer|revenue and other receipts|expenditure and other")),
    ("patent_trade_mark", "other", "any", R(r"letters patent for inventions?|patent law amendment|provisional protection|trade marks? (?:act|registration)|designs? act|commissioners of patents|invention of|improvements? in")),
    ("news_dispatch", "news", "head", R(r"^\*{0,2}[A-Z][A-Za-z'.\- ]{2,40},?\*?\s*(?:\(\w+\)\s*)?(?:\d{1,2}(?:st|nd|rd|th|d)?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{1,2}[\s.,*]|our last letters|letters from .{0,40} (?:say|tell|advise|bring)|we have advice|they write from|by an express|(?:last |the )?letters (?:we receive |we have )?from|advices? from|an express (?:arrived|is arrived|came)|arrived (?:here|in this port|from)|sayl|sailed from hence|king of (?:sweden|france|spain|denmark|prussia|poland)|the czar|grand vizier|states general")),
    ("crime_reward_pardon", "state", "head", R(r"humbly represented|(?:his|her) majesty'?s (?:most )?gracious pardon|felony|feloniously|apprehend(?:ing|ed)|maliciously|murder|burglary|highway robbery")),
    ("commercial_advert", "other", "head", R(r"this day (?:is|was) publish|printed for|booksellers?|subscriptions? (?:are|is) taken|where may be had|a tragedy|a comedy|sold (?:by|at)|price (?:\d|one|two|six)|dentifrice|artificial teeth|medicine|elixir|pills")),
    ("creditors_notice", "person-legal", "head", R(r"creditors (?:of|who)|such creditors|debts? (?:due|owing)|by bond|pledged|pawn[\s-]?broker")),
    ("navy_army_pay", "military", "head", R(r"pay[\s-]office|will be paid|two months'? pay|wages|ships? under[\s-]?mentioned|half[\s-]pay|treasurer of the navy")),
    ("assize_circuits", "state", "head", R(r"circuits? (?:appointed|for)|assizes?|judges? .{0,40}circuit")),
    ("lost_stolen_runaway_advert", "other", "head", R(r"\blost\b.{0,80}(?:reward|whoever)|stolen|whoever (?:shall|gives|will)|ran away|run away|absconded|reward of|guineas? reward|strayed|dropt|advertisement|withdrawn (?:him|her)self|apprentice|whoever brings|taken (?:last|from)")),
    ("public_office_notice", "state", "head", R(r"(?:office|whitehall|treasury|general post[\s-]*office|navy[\s-]office|east[\s-]india[\s-]house|board of trade|home office|foreign office|colonial office|india office)\b.{0,120}(?:notice is hereby given|is hereby given|have directed|are pleased|give notice|has directed)")),
    ("legal_notice_generic", "other", "head", R(r"notice is hereby given|in the matter of|in the high court|in the county court|pursuant to")),
]

MULTIPART = {"despatch", "news_dispatch", "address_to_crown", "royal_order_proclamation", "public_office_notice",
             "state_appointment", "military_commission", "notice_to_mariners", "corn_sugar_returns", "bank_return",
             "honours_awards", "parliamentary_bill", "transport_order"}


def classify(text, section="", year=None):
    head = text[:600]
    # pass 1: the notice's own words decide; pass 2: fall back to the running section heading
    # (section headings can leak across pages when a heading is missed, so they never override the head)
    generic = False
    for typ, fam, where, rx in RULES:
        if (where == "text" and rx.search(text)) or (where in ("head", "any") and rx.search(head)):
            if typ == "legal_notice_generic":
                generic = True
                break          # generic boilerplate: let a section heading refine it if possible
            return typ, fam
    for typ, fam, where, rx in RULES:
        if where in ("sect", "any") and rx.search(section):
            # a generic legal notice under a stale non-legal heading must not become e.g. military
            if generic and fam not in ("person-legal", "company", "property/local"):
                continue
            return typ, fam
    for typ, fam, where, rx in RULES:
        if typ == "legal_notice_generic" and rx.search(head):
            return typ, fam
    return "unclassified", "other"


def classify_issue(notices, year=None):
    """Classify notices in order; short unclassified continuation segments inherit the type of the
    preceding notice when that type is a multi-part one (despatch letters, address bodies, lists)."""
    prev = None
    out = []
    for n in notices:
        if n.kind in ("furniture", "heading"):
            out.append(("furniture", "furniture")); continue
        typ, fam = classify(n.text, n.section, year)
        if typ in ("unclassified", "legal_notice_generic") and prev and prev[0] in MULTIPART and n.cue.split("+")[0].replace("-lead","") in ("caps", "orphan", "dropcap", "italic", "record", "caption", "opener") :
            typ, fam = prev[0], prev[1]
            n.cue += "|inherit"
        out.append((typ, fam))
        prev = (typ, fam)
    return out
