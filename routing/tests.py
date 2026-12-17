import json
from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from .risk import classify_weather
from .views import checkpoint_points, live_routes, weather_at_eta


class RiskTests(TestCase):
    def test_exact_boundaries_match_specification(self):
        self.assertEqual(classify_weather(25, 0, 0, 10000).level, 'moderate')
        self.assertEqual(classify_weather(35, 0, 0, 10000).level, 'high')
        self.assertEqual(classify_weather(45, 0, 0, 10000).level, 'severe')
        self.assertEqual(classify_weather(55, 0, 0, 10000).level, 'no_travel')
        self.assertEqual(classify_weather(0, 0.10, 0, 10000).level, 'moderate')
        self.assertEqual(classify_weather(0, 1.00, 0, 10000).level, 'severe')
        self.assertEqual(classify_weather(0, 0, 3.00, 10000).level, 'severe')

    def test_load_overrides(self):
        self.assertEqual(classify_weather(46, 0, 0, 30001).level, 'no_travel')
        self.assertEqual(classify_weather(36, 0, 0, 40001).level, 'severe')


class WeatherAndRouteTests(TestCase):
    def test_weather_uses_nearest_hour_to_eta(self):
        weather = {'hourly': {'time': ['2026-01-01T00:00', '2026-01-01T01:00'], 'wind_speed_10m': [10, 40], 'rain': [0, 0.5], 'snowfall': [0, 1]}}
        values = weather_at_eta(weather, datetime(2026, 1, 1, 0, 45, tzinfo=timezone.utc))
        self.assertEqual(values, (40.0, 0.5, 1.0, '2026-01-01T01:00'))

    def test_checkpoint_intervals(self):
        coords = [[0, 0], [1, 0]]
        self.assertEqual(len(checkpoint_points(coords, 70, 10)), 6)
        self.assertEqual(len(checkpoint_points(coords, 70, 25)), 2)
        self.assertEqual(len(checkpoint_points(coords, 70, 50)), 1)

    @patch('routing.views.provider_json')
    def test_live_route_uses_eta_weather_and_returns_forecast(self, provider):
        provider.side_effect = [
            [{'lon': '0', 'lat': '0'}], [{'lon': '1', 'lat': '0'}],
            {'routes': [{'distance': 100000, 'duration': 3600, 'geometry': {'coordinates': [[0, 0], [0.9, 0], [1, 0]]}}]},
        ] + [{'hourly': {'time': ['2026-01-01T00:00', '2026-01-01T01:00'], 'wind_speed_10m': [10, 40], 'rain': [0, 0], 'snowfall': [0, 0]}}] * 9
        response = live_routes('A', 'B', datetime(2026, 1, 1, tzinfo=timezone.utc), 10000, 10)
        self.assertEqual(response['routes'][0]['checkpoints'][0]['wind_mph'], 10.0)
        self.assertIn('forecast', response['routes'][0])


class ApiValidationTests(TestCase):
    def test_invalid_interval_is_rejected(self):
        response = self.client.post('/api/routes/analyze/', data=json.dumps({'origin': 'A', 'destination': 'B', 'load_weight_lb': 1000, 'interval_miles': 20}), content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_invalid_load_is_rejected(self):
        response = self.client.post('/api/routes/analyze/', data=json.dumps({'origin': 'A', 'destination': 'B', 'load_weight_lb': -1}), content_type='application/json')
        self.assertEqual(response.status_code, 400)
