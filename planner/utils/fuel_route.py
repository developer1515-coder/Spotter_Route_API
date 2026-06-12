import json
import pandas as pd
import numpy as np
import requests
from geopy.geocoders import Nominatim
from geopy.distance import great_circle
from shapely.geometry import LineString, Point

geolocator = Nominatim(user_agent="fuel_optimizer", timeout=10)
fuel_stations_df = pd.read_csv('planner/scripts/fuel_stations.csv')
fuel_stations_df.dropna(inplace=True)

def geocode_location(location):
    """
    Geocode a location address into coordinates (latitude, longitude).
    
    Args:
        location (str): Address to be geocoded.
    
    Returns:
        tuple: Coordinates (longitude, latitude) or None if geocoding fails.
    """
    # Accept direct coordinates in `lat,lon` or `lon,lat` string format to avoid unnecessary geocoding.
    try:
        if isinstance(location, str) and "," in location:
            parts = [p.strip() for p in location.split(",")]
            if len(parts) == 2:
                # Try to interpret as numeric coordinates (lat,lon or lon,lat)
                try:
                    a = float(parts[0])
                    b = float(parts[1])
                    # Heuristic: if absolute value of first > 90 it's longitude first, otherwise assume lat,lon
                    if abs(a) > 90:
                        # a is longitude, b is latitude
                        return (a, b)
                    else:
                        # a is latitude, b is longitude -> return (lon, lat)
                        return (b, a)
                except ValueError:
                    pass

        # Fallback to geocoding for address strings
        location_data = geolocator.geocode(location)
        if location_data:
            return (location_data.longitude, location_data.latitude)
        return None
    except Exception:
        return None

def get_route_data(start_coords, end_coords):
    """
    Fetch route data from the OSRM API.
    
    Args:
        start_coords (tuple): Starting coordinates (longitude, latitude).
        end_coords (tuple): Ending coordinates (longitude, latitude).
    
    Returns:
        dict: Route data from OSRM API response.
    """
    osrm_url = f"http://router.project-osrm.org/route/v1/driving/{start_coords[0]},{start_coords[1]};{end_coords[0]},{end_coords[1]}?geometries=geojson&alternatives=true"
    response = requests.get(osrm_url)
    return response.json()

def get_cumulative_distances(route_coords):
    """
    Compute cumulative distances for each coordinate in the route.
    
    Args:
        route_coords (DataFrame): Coordinates of the route.
    
    Returns:
        np.array: Cumulative distances for each coordinate.
    """
    cumulative_distances = np.zeros(len(route_coords))
    for i in range(1, len(route_coords)):
        prev_lon, prev_lat = route_coords.iloc[i-1]
        curr_lon, curr_lat = route_coords.iloc[i]
        segment_distance = great_circle((prev_lat, prev_lon), (curr_lat, curr_lon)).miles
        cumulative_distances[i] = cumulative_distances[i-1] + segment_distance
    return cumulative_distances

def get_eligible_stations(route_line, route_coords, cumulative_distances, fuel_stations_df):
    """
    Find fuel stations within 5 miles of the route and calculate their position along the route.
    
    Args:
        route_line (LineString): The route as a LineString.
        route_coords (DataFrame): Coordinates of the route.
        cumulative_distances (np.array): Cumulative distances for each coordinate.
        fuel_stations_df (DataFrame): DataFrame containing fuel station information.
    
    Returns:
        list: List of eligible fuel stations.
    """
    eligible_stations = []
    # Precompute route points as tuples for faster distance checks
    route_points = [(row['Latitude'], row['Longitude']) for _, row in route_coords.iterrows()]

    for _, station in fuel_stations_df.iterrows():
        try:
            station_point = Point(station['longitude'], station['latitude'])
        except Exception:
            continue

        # Nearest point on the route (in geometric coordinates)
        nearest_point = route_line.interpolate(route_line.project(station_point))

        # Distance from station to the nearest point on route (in miles)
        distance_to_route = great_circle((station_point.y, station_point.x), (nearest_point.y, nearest_point.x)).miles

        if distance_to_route <= 5:
            # Find the closest route coordinate index to the nearest_point using great-circle distances
            dists = [great_circle(rp, (nearest_point.y, nearest_point.x)).miles for rp in route_points]
            idx = int(np.argmin(dists)) if len(dists) > 0 else 0

            # Compute position along route in miles using cumulative distances and the small partial distance
            partial = great_circle(route_points[idx], (nearest_point.y, nearest_point.x)).miles
            # Ensure idx is within bounds
            base_dist = cumulative_distances[idx] if idx < len(cumulative_distances) else cumulative_distances[-1]
            position = float(base_dist + partial)

            # Ensure price is numeric
            try:
                price = float(station.get('Retail Price', 0))
            except Exception:
                price = 0.0

            eligible_stations.append({
                'position': position,
                'price': price,
                'name': station.get('Truckstop Name', 'Unknown'),
                'latitude': station.get('latitude', None),
                'longitude': station.get('longitude', None),
                'distance_to_route': distance_to_route
            })

    return eligible_stations


def simulate_trip(eligible_stations, total_distance_miles, remaining_range=500.0):
    """
    Simulate the trip using a dynamic programming approach to minimize total fuel cost.

    Args:
        eligible_stations (list): List of eligible fuel stations.
        total_distance_miles (float): Total distance of the route in miles.
        remaining_range (float): Vehicle's range per fuel tank in miles.

    Returns:
        dict: Total cost and fuel stops made during the trip.
    """
    # Ensure stations are ordered along the route
    eligible_stations = sorted(eligible_stations, key=lambda s: s['position'])
    # Keep original list commented above for reference
    # original: eligible_stations.insert(0, {'position': 0, 'price': 0, 'name': 'Start'})
    eligible_stations.insert(0, {'position': 0, 'price': 0, 'name': 'Start'})
    eligible_stations.append({'position': total_distance_miles, 'price': 0, 'name': 'End'})

    n = len(eligible_stations)
    dp = [float('inf')] * n
    prev = [-1] * n
    dp[0] = 0

    for i in range(1, n):
        for j in range(i):
            distance_between = eligible_stations[i]['position'] - eligible_stations[j]['position']
            if distance_between <= remaining_range:
                gallons_needed = distance_between / 10
                cost = gallons_needed * eligible_stations[j]['price']
                if dp[j] + cost < dp[i]:
                    dp[i] = dp[j] + cost
                    prev[i] = j

    # Backtrack to get the path; if any node has no predecessor then the end is unreachable
    path = []
    idx = n - 1
    if prev[idx] == -1:
        return {'error': 'No feasible fuel plan (end unreachable with given station range)'}
    while idx != 0:
        path.append(eligible_stations[idx])
        idx = prev[idx]
        if idx == -1:
            return {'error': 'No feasible fuel plan (broken predecessor chain)'}
    path.append(eligible_stations[0])
    path.reverse()

    fuel_stops = []
    total_cost = 0
    for i in range(1, len(path)):
        prev_stop = path[i - 1]
        current_stop = path[i]
        # Ensure non-negative travel distance
        distance_segment = max(0.0, current_stop['position'] - prev_stop['position'])
        gallons_needed = distance_segment / 10.0
        # Charge for fuel purchased at the previous stop
        cost = round(gallons_needed * prev_stop.get('price', 0.0), 2)
        total_cost += cost
        if prev_stop['name'] != 'Start' and gallons_needed > 0:
            fuel_stops.append({
                'name': prev_stop['name'],
                'latitude': prev_stop.get('latitude', None),
                'longitude': prev_stop.get('longitude', None),
                'price_per_gallon': prev_stop.get('price', 0.0),
                'gallons_purchased': round(gallons_needed, 2),
                'cost': cost
            })

    return {'total_cost': round(total_cost, 2), 'fuel_stops': fuel_stops}

def process_multiple_routes(start_coords=None, end_coords=None, start=None, end=None):
    """
    Process multiple routes and simulate trips for each.
    
    Args:
        start_coords (tuple): Starting coordinates (longitude, latitude).
        end_coords (tuple): Ending coordinates (longitude, latitude).
        start (str): Optional starting address for backward compatibility.
        end (str): Optional ending address for backward compatibility.
    
    Returns:
        list: Results for each route.
    """
    if start_coords is None or end_coords is None:
        if start is None or end is None:
            return [{'error': 'Location Not Found'}]
        start_coords = geocode_location(start)
        end_coords = geocode_location(end)

    if not start_coords or not end_coords:
        return [{'error': 'Location Not Found'}]

    route_data = get_route_data(start_coords, end_coords)
    if route_data.get('code') != 'Ok':
        return [{'error': 'NO Route Found'}]

    results = []
    for route in route_data['routes']:
        route_coords = pd.DataFrame(route['geometry']['coordinates'], columns=['Longitude', 'Latitude'])
        route_line = LineString(route_coords.values)
        cumulative_distances = get_cumulative_distances(route_coords)
        eligible_stations = get_eligible_stations(route_line, route_coords, cumulative_distances, fuel_stations_df)
        total_distance_miles = route['distance'] / 1609.34
        trip_result = simulate_trip(eligible_stations, total_distance_miles)

        # Skip routes where no feasible fuel plan was found
        if isinstance(trip_result, dict) and trip_result.get('error'):
            continue

        results.append({
            'total_cost': trip_result['total_cost'],
            'fuel_stops': trip_result['fuel_stops'],
            'route_geometry': route['geometry'],
            'total_distance_miles': round(total_distance_miles, 2)
        })

    return results
