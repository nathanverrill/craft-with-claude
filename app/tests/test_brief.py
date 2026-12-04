from bridge import brief


def test_wright_skills_principles_first_and_no_review():
    names = [d.name for d in brief.skills_for("Frank Lloyd Wright")]
    assert names[0] == "wright-principles" and "wright-review" not in names


def test_a_tight_budget_keeps_every_section_not_just_the_first():
    text, info = brief.pack("wright", 700)
    assert info["tokens"] <= 700
    for head in ("Site:", "Massing and proportion:", "Light:", "Materials and colour:"):
        assert head in text
    assert "docs/" not in text  # pointers to other files are not rules


def test_a_bigger_budget_keeps_more_and_adds_the_method():
    small = brief.pack("wright", 700)[1]["rules_kept"]
    big_text, big = brief.pack("wright", 3000)
    assert big["rules_kept"] > small and "Usonian" in big_text
