"""R1.2: the per-ward text box parser, diff and name normalisation (pure functions)."""

from apps.geo import area_text as t


def test_normalise_ignores_case_spaces_punctuation_and_bangla_digits():
    assert t.normalise("Block - 2") == t.normalise("block২") == "block2"
    assert t.normalise("  Dhanmondi R/A ") == t.normalise("dhanmondi r a")
    assert t.normalise("ধানমন্ডি ১৫") == t.normalise("ধানমন্ডি 15")
    assert t.normalise("") == "" and t.normalise(" - ") == ""


def test_parse_english_bangla_and_both():
    p = t.parse_text("Dhanmondi | ধানমন্ডি\nLalbagh\nহাজারীবাগ\n")
    assert [(x.name_en, x.name_bn) for x in p.lines] == [
        ("Dhanmondi", "ধানমন্ডি"),
        ("Lalbagh", ""),
        ("", "হাজারীবাগ"),
    ]
    assert [x.number for x in p.lines] == [1, 2, 3]


def test_blank_lines_and_extra_spaces_are_skipped_or_cleaned():
    p = t.parse_text("\n\n  Azimpur   Colony  |   আজিমপুর \n   \n")
    assert [(x.name_en, x.name_bn) for x in p.lines] == [("Azimpur Colony", "আজিমপুর")]
    assert p.duplicates == [] and p.invalid == []


def test_bangla_written_first_is_swapped_and_a_lone_bar_is_invalid():
    p = t.parse_text("ধানমন্ডি | Dhanmondi\n | \n|")
    assert [(x.name_en, x.name_bn) for x in p.lines] == [("Dhanmondi", "ধানমন্ডি")]
    assert p.invalid == [2, 3]


def test_duplicates_are_reported_and_dropped_keeping_the_first():
    p = t.parse_text("Azimpur\nazimpur | আজিমপুর\nAZIMPUR \nBlock-A\nblock a")
    assert [x.name_en for x in p.lines] == ["Azimpur", "Block-A"]
    assert p.duplicates == [2, 3, 5]
    q = t.parse_text("ধানমন্ডি\nধানমন্ডি\n")
    assert len(q.lines) == 1 and q.duplicates == [2]


def rows(*items):
    return [(str(i), en, bn, active) for i, (en, bn, active) in enumerate(items, start=1)]


def test_diff_added_unchanged_renamed_reactivated_deactivated():
    existing = rows(
        ("Azimpur", "", True),  # 1: gets a Bangla name -> renamed
        ("Lalbagh", "লালবাগ", True),  # 2: untouched
        ("Old Place", "পুরনো", True),  # 3: not typed any more -> deactivated
        ("Hidden", "", False),  # 4: typed again -> reactivated
    )
    parsed = t.parse_text("Azimpur | আজিমপুর\nLalbagh | লালবাগ\nHidden\nNew Area").lines
    d = t.diff_lines(existing, parsed)
    assert [(i, line.name_bn) for i, line in d.renamed] == [("1", "আজিমপুর")]
    assert d.unchanged == 1
    assert d.deactivated == ["3"]
    assert [i for i, _ in d.reactivated] == ["4"]
    assert [line.name_en for line in d.added] == ["New Area"]


def test_a_bangla_only_line_matches_the_existing_area_by_its_bangla_name():
    existing = rows(("Lalbagh", "লালবাগ", True))
    d = t.diff_lines(existing, t.parse_text("লালবাগ").lines)
    assert d.added == [] and d.renamed == [] and d.unchanged == 1 and d.deactivated == []


def test_an_english_spelling_change_is_a_rename_and_matching_is_digit_and_space_blind():
    existing = rows(("Block 2", "", True))
    same_name = t.diff_lines(existing, t.parse_text("Block 2").lines)
    assert same_name.unchanged == 1
    respelt = t.diff_lines(existing, t.parse_text("Block-২").lines)  # matched, new spelling
    assert (len(respelt.renamed), respelt.added, respelt.deactivated) == (1, [], [])
    d = t.diff_lines(existing, t.parse_text("Block 2 | ব্লক ২").lines)
    assert len(d.renamed) == 1


def test_normalise_keeps_bangla_vowel_signs_and_conjuncts():
    assert t.normalise("ধানমন্ডি আবাসিক") == "ধানমন্ডিআবাসিক"  # not stripped to bare consonants
    assert t.normalise("ধানমন্ডি") != t.normalise("ধনমনড")
