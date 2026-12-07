import pytest

from custom_components.ha_mqtt_sensors.util import (
    InvalidConfiguration,
    bool_payload,
    validate_sensor_id,
    validate_topic_prefix,
)


@pytest.mark.parametrize("sensor_id", ["", " / ", "abc+", "abc#"])
def test_invalid_sensor_ids(sensor_id):
    with pytest.raises(InvalidConfiguration):
        validate_sensor_id(sensor_id)


@pytest.mark.parametrize(
    "prefix", ["", "/root", "root/", "root//sensor", "root/#"]
)
def test_invalid_topic_prefixes(prefix):
    with pytest.raises(InvalidConfiguration):
        validate_topic_prefix(prefix)


def test_valid_mqtt_identifiers_are_normalized():
    assert validate_sensor_id(" 702442 ") == "702442"
    assert validate_topic_prefix(" building/sensors ") == "building/sensors"


@pytest.mark.parametrize("value", ["1", "true", "on", "open", "yes", True])
def test_true_payloads(value):
    assert bool_payload(value) is True


@pytest.mark.parametrize("value", ["0", "false", "off", "closed", "no", False])
def test_false_payloads(value):
    assert bool_payload(value) is False


def test_unknown_boolean_is_unknown():
    assert bool_payload("maybe") is None
