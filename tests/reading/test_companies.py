from reading.companies import (display_case, display_name, excerpt, find_name, group, kind_of, name_for,
                               name_key)

CASES = [
    ("In the High Court of Justice.—Companies (Winding-up). Mr. Registrar Stiebel. No. 00137, of 1922. In the Matter "
     "of the Companies (Consolidation) Act, 1908, and in the Matter of the LONDON JOINT STOCK TRUST Limited. NOTICE",
     "LONDON JOINT STOCK TRUST Limited"),
    ("In the Matter of the Joint Stock Companies Winding-up Acts, 1848 and 1849, and in the Matter of the London and "
     "Eastern Banking Corporation. His Honour", "London and Eastern Banking Corporation"),
    ("In the County Court of Yorkshire holden at Sheffield. No. 05 of 1923. In the Matter of the Companies "
     "(Consolidation) Act, 1908, and in the Matter of PEACE, SONS & VARLEY Limited. NOTICE", "PEACE, SONS & VARLEY Limited"),
    ("In the Matter of the Companies Act, 1862, and of the Gilnow Spinning Company Limited, of Bolton, Lancashire. "
     "NOTICE is hereby given", "Gilnow Spinning Company Limited"),
    ("In the Matter of the Steamship “ Landore ” Company Limited. NOTICE", "Steamship “ Landore ” Company Limited"),
    ("NOTICE is hereby given, that a General Meeting of the Members of the Leeds Mercantile Club Limited will be held",
     "Leeds Mercantile Club Limited"),
    ("Re M. L. COMPANY Limited. (In Voluntary Liquidation.) NOTICE is hereby given", "M. L. COMPANY Limited"),
    ("The Companies Acts, 1908 to 1917. HOLMES AND JORDAN COLLIERY COMPANY Limited. (In Voluntary Liquidation.) NOTICE",
     "HOLMES AND JORDAN COLLIERY COMPANY Limited"),
    ("E. & H. TIDSWELL & CO. (1921) Limited. (In Voluntary Liquidation.) PURSUANT", "E. & H. TIDSWELL & CO. (1921) Limited"),
    ("The Companies Acts, 1908-1913. In the Matter of MURPHY, STEDMAN & COM- PANY Ltd. (In Voluntary Liquidation.)",
     "MURPHY, STEDMAN & COMPANY Ltd"),
    ("In the Matter of the **ZEEHAN SOUTH COMSTOCK Limited**. NOTICE", "ZEEHAN SOUTH COMSTOCK Limited"),
]


def test_names_read_from_the_notice():
    for text, want in CASES:
        assert find_name(text)[0] == want, text


def test_people_and_boilerplate_are_not_companies():
    assert find_name("William Sandeman, of Market-street, Church, near Accrington, one of the Liquidators of the said "
                     "Company")[0] is None
    assert find_name("NOTICE is hereby given, that a General Meeting of the Members of the above named Company")[0] is None


def test_above_named_company_takes_the_caption_before_it():
    before = "JOHN SMITH, Liquidator.\n\nThe SYLHET OIL SYNDICATE Limited.\n\n"
    text = "NOTICE is hereby given, that the creditors of the above named Company are required"
    assert name_for(text, before) == ("SYLHET OIL SYNDICATE Limited", "before-head")


def test_a_trailing_caption_is_not_taken_for_an_above_named_company():
    text = ("NOTICE is hereby given, that a General Meeting of the Members of the above named Company will be held. "
            "J. SMITH, Liquidator.\n\nIn the Matter of the NEXT COMPANY Limited. NOTICE")
    before = "\n\nIn the Matter of the Companies Acts, 1862 to 1890, and of the FIRST Company Limited.\n\n"
    assert name_for(text, before) == ("FIRST Company Limited", "before-acts")


def test_running_head_does_not_join_a_signature_to_a_caption():
    before = ("TAYLOR and BROWN, Buxton, Solicitors for the Liquidator.6800THE LONDON GAZETTE, DECEMBER 8, 1891."
              "The Jupiter Cycle Company Limited.\n\n")
    assert name_for("NOTICE is hereby given that the creditors of the above named Company", before)[0] == \
        "Jupiter Cycle Company Limited"


def test_name_key_folds_variant_printings():
    assert name_key("HOLLOWAY HALL COMPANY Ltd.") == name_key("the Holloway Hall Company Limited") == \
        name_key("Holloway Hall Co.") == "holloway hall company"
    assert name_key("Peace, Sons & Varley Limited") == "peace sons and varley"


def test_display_name_prefers_the_commonest_printing_in_title_case():
    assert display_case("HOLMES AND JORDAN COLLIERY COMPANY Limited") == "Holmes and Jordan Colliery Company Limited"
    assert display_case("DAVIS'S THEATRES Limited") == "Davis's Theatres Limited"
    assert display_case("Gilnow Spinning Company Limited") == "Gilnow Spinning Company Limited"
    assert display_name(["KALSITE Limited", "Kalsite Limited", "KALSITE Limited"]) == "Kalsite Limited"


def test_group_splits_a_name_reused_years_later():
    rows = [{"key": "a", "year": y, "iso": f"{y}-01-01", "notice_id": f"{y}-1"} for y in (1880, 1881, 1885, 1900)]
    rows.append({"key": "b", "year": 1881, "iso": "1881-02-01", "notice_id": "x-2"})
    g = group(rows)
    assert sorted(len(v) for v in g.values()) == [1, 1, 3]
    assert "co1880-1" in g and "co1900-1" in g


def test_kind_of_reads_what_the_notice_is_about():
    assert kind_of("NOTICE is hereby given, that a petition for the winding up of the above-named Company") == "Petition"
    assert kind_of("the creditors of the above named Company are required, on or before the 1st day") == "Creditors’ claims"
    assert kind_of("a Meeting of the creditors of the above named Company will be held") == "Creditors’ meeting"
    assert kind_of("pursuant to section 142 of the Companies Act, 1862, that a General Meeting of the Members of the "
                   "above-named Company will be held for the purpose of having an account laid before them") == "Final meeting"
    assert kind_of("the following Special Resolution was duly passed") == "Resolution to wind up"


def test_generic_words_and_signatures_are_not_companies():
    assert find_name("In the Matter of the Companies Acts, 1908 to 1917, and of the Company Limited. NOTICE")[0] is None
    assert find_name("Name of Company. Address of Registered Office. Court.")[0] is None
    assert find_name('"That the Company be wound up voluntarily"')[0] is None
    assert find_name("J. S. PURCELL, Registrar of Bank")[0] is None
    assert name_for("NOTICE is hereby given that the creditors of the above named Company",
                    "\n\nDYSON and CO., 2, Laurence Pountney-hill, London, Solicitors for the Liquidator.\n\n") == (None, None)
    assert find_name("In the Matter of the Companies Acts, and of the National Bank of Wales Limited.")[0] == \
        "National Bank of Wales Limited"


def test_a_caption_glued_to_the_sentence_before_it():
    before = "\n\nThe Companies (Consolidation) Act, 1908.COOKE BROS. & ROBERTS Limited.\n\n"
    assert name_for("PURSUANT to section 188, a Meeting of the creditors of the above named Company", before)[0] == \
        "COOKE BROS. & ROBERTS Limited"
    assert find_name("The Companies (Consolidation) Act, 1908. LYLCO Limited. NOTICE")[0] == "LYLCO Limited"


def test_excerpt_drops_the_next_notices_heading():
    text = ("NOTICE is hereby given, that a General Meeting will be held. WILLIAM AUSTIN, for the Liquidators.\n\n"
            "The City of London Trading Syndicate Limited.\n\n")
    assert excerpt(text).endswith("for the Liquidators.")
    assert find_name("NOTICE is hereby given, that a General Meeting of the Partners of the Sea Insurance Company "
                     "will be held")[0] == "Sea Insurance Company"
