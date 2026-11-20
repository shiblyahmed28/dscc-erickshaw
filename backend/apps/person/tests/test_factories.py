from apps.person.tests.factories import SYNTHETIC_PREFIX, fake_nid


def test_factory_nids_are_obviously_synthetic_and_valid_lengths():
    seen = set()
    for length in (10, 13, 17) * 30:
        nid = fake_nid(length)
        assert nid.startswith(SYNTHETIC_PREFIX) and len(nid) == length and nid.isdigit()
        assert not nid.endswith("0000") and nid not in seen
        seen.add(nid)
