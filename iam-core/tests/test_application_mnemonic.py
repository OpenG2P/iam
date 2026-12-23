from iam_core.models.application import agent_mnemonic_from_staff


def test_agent_mnemonic_from_staff_replaces_staff_suffix():
    assert agent_mnemonic_from_staff("farmer-registry-staff") == "farmer-registry-agent"
    assert agent_mnemonic_from_staff(" fr-ibr-registry-staff ") == "fr-ibr-registry-agent"


def test_agent_mnemonic_from_staff_requires_staff_suffix():
    assert agent_mnemonic_from_staff("farmer-registry") is None
    assert agent_mnemonic_from_staff("farmer-registry-agent") is None
    assert agent_mnemonic_from_staff("-staff") is None
    assert agent_mnemonic_from_staff("") is None
    assert agent_mnemonic_from_staff(None) is None
