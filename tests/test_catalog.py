def test_search_finds_indicator_by_plain_word(catalog):
    assert catalog.search("stunting in children")[0].id == "CN_NUTS_C_HA2"


def test_british_spelling_reaches_catalogue(catalog):
    assert catalog.search("anaemia in women")[0].id == "AN_ANEM_W_ANY"


def test_error_bounds_rank_below_the_estimate(catalog):
    ids = [i.id for i in catalog.search("under-five mortality rate")]
    assert ids.index("CM_ECMR_C_U5M") < ids.index("CM_ECMR_C_U5L")


def test_headline_bonus_does_not_beat_a_real_match(catalog):
    # "women" alone matches the quick-stat literacy indicator; anemia must still win.
    assert catalog.search("women anemia")[0].id == "AN_ANEM_W_ANY"


def test_no_match_returns_empty(catalog):
    assert catalog.search("zzzz qqqq") == []
