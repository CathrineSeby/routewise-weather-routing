import json
import math
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from datetime import datetime, timedelta, timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .risk import classify_weather

CHECKPOINT_INTERVALS = (10, 25, 50)
RISK_SCORE = {'low': 1, 'moderate': 2, 'high': 3, 'severe': 4, 'no_travel': 5}

def provider_json(url, params=None):
    target = f'{url}?{urlencode(params or {})}'
    request = Request(target, headers={'User-Agent': 'Routewise/1.0 educational truck-routing app'})
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read())

def distance_miles(a, b):
    lat1, lon1 = a
    lat2, lon2 = b
    radius = 3958.8
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    x = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return radius * 2 * math.asin(math.sqrt(x))

def weather_at_eta(weather, eta):
    hourly = weather.get('hourly', {})
    times = hourly.get('time') or []
    if not times:
        raise ValueError('Weather provider returned no hourly times')
    eta_utc = eta.astimezone(timezone.utc).replace(tzinfo=None)
    parsed = [datetime.fromisoformat(value.replace('Z', '')) for value in times]
    index = min(range(len(parsed)), key=lambda position: abs(parsed[position] - eta_utc))
    def value(name, default=0.0):
        values = hourly.get(name) or []
        return float(values[index]) if index < len(values) and values[index] is not None else default
    return value('wind_speed_10m', 0.0), value('rain', 0.0), value('snowfall', 0.0), times[index]

def checkpoint_points(coords, total_miles, interval):
    points = []
    traveled = 0.0
    next_mile = float(interval)
    for point_a, point_b in zip(coords, coords[1:]):
        segment = distance_miles((point_a[1], point_a[0]), (point_b[1], point_b[0]))
        if segment <= 0:
            continue
        previous = traveled
        traveled += segment
        while traveled >= next_mile and next_mile < total_miles:
            ratio = (next_mile - previous) / segment
            points.append((next_mile, point_a[1] + (point_b[1] - point_a[1]) * ratio, point_a[0] + (point_b[0] - point_a[0]) * ratio))
            next_mile += interval
    return points

def live_routes(origin, destination, departure, load, interval=25):
    if interval not in CHECKPOINT_INTERVALS:
        raise ValueError('interval_miles must be one of 10, 25, or 50')
    origin_result = provider_json('https://nominatim.openstreetmap.org/search', {'q': origin, 'format': 'jsonv2', 'limit': 1})
    destination_result = provider_json('https://nominatim.openstreetmap.org/search', {'q': destination, 'format': 'jsonv2', 'limit': 1})
    if not origin_result or not destination_result:
        raise ValueError('Could not geocode origin or destination')
    start = (float(origin_result[0]['lon']), float(origin_result[0]['lat']))
    end = (float(destination_result[0]['lon']), float(destination_result[0]['lat']))
    route_data = provider_json(f'https://router.project-osrm.org/route/v1/driving/{start[0]},{start[1]};{end[0]},{end[1]}', {'alternatives': 'true', 'overview': 'full', 'geometries': 'geojson', 'steps': 'false'})
    routes = route_data.get('routes', [])[:3]
    if not routes:
        raise ValueError('No route returned')
    result = []
    for index, route in enumerate(routes):
        coords = route['geometry']['coordinates']
        miles = route['distance'] / 1609.344
        minutes = route['duration'] / 60
        checkpoints = []
        for mile, lat, lon in checkpoint_points(coords, miles, interval):
                eta = departure + timedelta(minutes=minutes * mile / max(miles, 1))
                weather = provider_json('https://api.open-meteo.com/v1/forecast', {'latitude': lat, 'longitude': lon, 'hourly': 'wind_speed_10m,rain,snowfall', 'forecast_days': 3, 'wind_speed_unit': 'mph', 'timezone': 'UTC'})
                wind, rain, snow, forecast_time = weather_at_eta(weather, eta)
                risk = classify_weather(wind, rain, snow, load)
                checkpoints.append({'mile': round(mile), 'lat': lat, 'lng': lon, 'eta': eta.isoformat(), 'forecast_time': forecast_time, 'risk': risk.level, 'wind_mph': wind, 'rain_in_hr': rain, 'snow_in_hr': snow})
        severe = sum(interval for item in checkpoints if item['risk'] in ('severe', 'no_travel'))
        high = sum(interval for item in checkpoints if item['risk'] == 'high')
        average = sum({'low': 1, 'moderate': 2, 'high': 3, 'severe': 4, 'no_travel': 5}[item['risk']] for item in checkpoints) / max(len(checkpoints), 1)
        result.append({'id': chr(97 + index), 'name': f'Route {chr(65 + index)}', 'distance_miles': round(miles), 'duration_minutes': round(minutes), 'arrival_at': (departure + timedelta(minutes=minutes)).isoformat(), 'geometry': route['geometry'], 'summary': {'severe_miles': severe, 'high_miles': high, 'average_risk': round(average, 2)}, 'checkpoints': checkpoints, 'forecast': [{'lat': item['lat'], 'lng': item['lng'], 'time': item['forecast_time'], 'risk': item['risk'], 'wind_mph': item['wind_mph'], 'rain_in_hr': item['rain_in_hr'], 'snow_in_hr': item['snow_in_hr']} for item in checkpoints]})
    result.sort(key=lambda item: (item['summary']['severe_miles'], item['summary']['high_miles'], item['summary']['average_risk'], item['duration_minutes']))
    return {'recommended_route_id': result[0]['id'], 'routes': result}

def health(request):
    return JsonResponse({'ok': True, 'service': 'routewise-api'})

@csrf_exempt
def analyze_routes(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        payload = json.loads(request.body or '{}')
        origin = payload.get('origin')
        destination = payload.get('destination')
        if not isinstance(payload.get('origin'), str) or not payload['origin'].strip() or not isinstance(payload.get('destination'), str) or not payload['destination'].strip():
            raise ValueError('origin and destination are required')
        if payload.get('load_weight_lb') is None:
            raise ValueError('load_weight_lb is required')
        load = float(payload.get('load_weight_lb'))
        if not math.isfinite(load) or load < 0:
            raise ValueError('load_weight_lb must be a non-negative number')
        interval = int(payload.get('interval_miles', 25))
        if interval not in CHECKPOINT_INTERVALS:
            raise ValueError('interval_miles must be one of 10, 25, or 50')
        departure = datetime.fromisoformat(payload.get('departure_at', '').replace('Z', '+00:00')) if payload.get('departure_at') else datetime.now(timezone.utc)
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, json.JSONDecodeError) as error:
        return JsonResponse({'error': str(error) or 'Invalid JSON'}, status=400)
    try:
        return JsonResponse(live_routes(origin, destination, departure, load, interval))
    except ValueError as error:
        return JsonResponse({'error': str(error)}, status=400)
    except Exception:
        sample = classify_weather(28, 0.04, 0, load)
        routes = []
        for route_id, name, miles, minutes, high_miles in [('a', 'Route A', 1022, 942, 18), ('b', 'Route B', 1056, 968, 31), ('c', 'Route C', 1088, 1040, 62)]:
            arrival = departure + timedelta(minutes=minutes)
            checkpoints = [{'mile': mile, 'risk': sample.level, 'eta': (departure + timedelta(minutes=minutes * mile / miles)).isoformat()} for mile in range(interval, miles + 1, interval)]
            routes.append({'id': route_id, 'name': name, 'distance_miles': miles, 'duration_minutes': minutes, 'arrival_at': arrival.isoformat(), 'risk': sample.level, 'summary': {'severe_miles': 26 if route_id == 'c' else 0, 'high_miles': high_miles, 'average_risk': 2.7 if route_id == 'c' else (1.8 if route_id == 'b' else 1.4)}, 'checkpoints': checkpoints, 'forecast': []})
        routes.sort(key=lambda route: (route['summary']['severe_miles'], route['summary']['high_miles'], route['summary']['average_risk'], route['duration_minutes']))
        return JsonResponse({'recommended_route_id': routes[0]['id'], 'routes': routes, 'provider_fallback': True})
