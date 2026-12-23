"""B-040: Form-1 prints the NID in full (X2.1), so it must not say that it is masked."""

from django.template.loader import render_to_string


def test_form1_does_not_claim_a_masked_nid():
    html = render_to_string("pdf/form1.html", {"application_no": "APP-2026-000001"})

    assert "APP-2026-000001" in html
    assert "মাস্ক" not in html
