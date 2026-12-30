"""
Test app.py
"""
import pytest

from app import app, sensors


@pytest.fixture(autouse=True)
def clear_sensors():
    sensors.clear()
    yield
    sensors.clear()


@pytest.fixture(name='client')
def client_fixture():
    return app.test_client()


def post_reading(client, sensor_id, values):
    return client.post(
        '/data.php',
        json={'software_version': 'NRZ-2020-129', 'sensordatavalues': values},
        headers={'X-Sensor': sensor_id},
    )


def test_non_numeric_value_does_not_break_metrics(client):
    # a healthy sensor
    response = post_reading(client, 'esp8266-good', [
        {'value_type': 'BME280_temperature', 'value': '20.47'},
    ])
    assert response.status_code == 201

    # one placeholder reading must not take /metrics down for everyone
    response = post_reading(client, 'esp8266-bad', [
        {'value_type': 'BME280_temperature', 'value': 'not-a-number'},
        {'value_type': 'BME280_humidity', 'value': '69.02'},
    ])
    assert response.status_code == 201

    response = client.get('/metrics')
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'airrohr_bme280_temperature{sensor_id="esp8266-good"} 20.47' in body
    assert 'airrohr_bme280_temperature{sensor_id="esp8266-bad"}' not in body
    # the valid reading from the same payload is still kept
    assert 'airrohr_bme280_humidity{sensor_id="esp8266-bad"} 69.02' in body


def test_missing_sensordatavalues_is_a_bad_request(client):
    response = client.post(
        '/data.php',
        json={'software_version': 'NRZ-2020-129'},
        headers={'X-Sensor': 'esp8266-1'},
    )
    assert response.status_code == 400


def test_non_object_payload_is_a_bad_request(client):
    response = client.post(
        '/data.php',
        json=[{'value_type': 'temperature', 'value': '20.47'}],
        headers={'X-Sensor': 'esp8266-1'},
    )
    assert response.status_code == 400


def test_non_list_sensordatavalues_is_a_bad_request(client):
    response = client.post(
        '/data.php',
        json={'sensordatavalues': 'temperature'},
        headers={'X-Sensor': 'esp8266-1'},
    )
    assert response.status_code == 400


def test_malformed_entries_are_skipped(client):
    response = post_reading(client, 'esp8266-1', [
        'value_type',
        {'value_type': 'temperature'},
        {'value': '20.47'},
        {'value_type': 'temperature', 'value': '20.47'},
    ])
    assert response.status_code == 201

    response = client.get('/metrics')
    assert response.status_code == 200
    assert 'airrohr_temperature{sensor_id="esp8266-1"} 20.47' in \
        response.get_data(as_text=True)
