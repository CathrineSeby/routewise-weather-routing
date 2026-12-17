from dataclasses import dataclass

RISK_SCORE = {'low': 1, 'moderate': 2, 'high': 3, 'severe': 4, 'no_travel': 5}

@dataclass(frozen=True)
class WeatherRisk:
    level: str
    score: int
    reason: str

def band(value, thresholds):
    for upper, level in thresholds:
        if value < upper:
            return level
    return thresholds[-1][1]

def classify_weather(wind_mph, rain_in_hr, snow_in_hr, load_weight_lb):
    wind = band(wind_mph, [(25, 'low'), (35, 'moderate'), (45, 'high'), (55, 'severe')])
    rain = band(rain_in_hr, [(0.10, 'low'), (0.25, 'moderate'), (0.50, 'high'), (1.00, 'severe')])
    snow = band(snow_in_hr, [(0.5, 'low'), (1.0, 'moderate'), (2.0, 'high'), (3.0, 'severe')])
    severity = max((wind, rain, snow), key=lambda level: RISK_SCORE[level])
    if wind_mph >= 55:
        return WeatherRisk('no_travel', 5, 'Wind is at least 55 mph')
    if 45 <= wind_mph < 55 and load_weight_lb > 30000:
        return WeatherRisk('no_travel', 5, '45–54 mph wind with load over 30,000 lb')
    if 35 <= wind_mph < 45 and load_weight_lb > 40000:
        return WeatherRisk('severe', 4, '35–44 mph wind with load over 40,000 lb')
    return WeatherRisk(severity, RISK_SCORE[severity], f'Wind {wind_mph} mph, rain {rain_in_hr} in/hr, snow {snow_in_hr} in/hr')
