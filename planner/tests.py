from django.test import TestCase
import pytest
from unittest.mock import patch
from rest_framework.test import APIClient
from django.urls import reverse
import os

# Create your tests here.

@pytest.mark.django_db
def test_missing_start_or_end():
    client = APIClient()

    # Missing start
    response = client.get(reverse('get_route'), {
        'end': '34.0522,-118.2437'
    })

    assert response.status_code == 400
    assert response.data['error'] is True
    assert 'start' in response.data['message']

    # Missing end
    response = client.get(reverse('get_route'), {
        'start': '40.7128,-74.0060'
    })

    assert response.status_code == 400
    assert response.data['error'] is True
    assert 'end' in response.data['message']



@pytest.mark.django_db
def test_valid_route_request():
    client = APIClient()

    start = '40.7128,-74.0060'
    end = '34.0522,-118.2437'

    response = client.get(reverse('get_route'), {
        'start': start,
        'end': end
    })

    assert response.status_code == 200
    assert response.data['error'] is False
    assert response.data['message'] == 'Route found successfully'

    assert 'data' in response.data
    assert 'fuel_stops' in response.data['data']
    assert 'total_cost' in response.data['data']

    assert isinstance(response.data['data']['fuel_stops'], list)
    assert isinstance(response.data['data']['total_cost'], (int, float))


@pytest.mark.django_db
def test_coordinate_input_parsing():
    """
    Test that the API correctly accepts and parses latitude,longitude coordinates.
    Expected: Returns 200 with route data and fuel stops.
    """
    client = APIClient()

    # Test with coordinates in lat,lon format
    start = '40.7128,-74.0060'  # NYC
    end = '34.0522,-118.2437'   # LA

    response = client.get(reverse('get_route'), {'start': start, 'end': end})

    # Should succeed with coordinate input
    assert response.status_code == 200
    assert 'data' in response.data
    assert response.data['data'].get('route_geometry') is not None


@pytest.mark.django_db
def test_non_negative_fuel_costs():
    """
    Test that fuel costs and gallons purchased are never negative.
    Expected: All fuel_stops have non-negative 'gallons_purchased' and 'cost'.
    """
    client = APIClient()

    start = '40.7128,-74.0060'  # NYC
    end = '34.0522,-118.2437'   # LA

    response = client.get(reverse('get_route'), {'start': start, 'end': end})

    if response.status_code == 200:
        data = response.data.get('data', {})
        total_cost = data.get('total_cost', 0)
        fuel_stops = data.get('fuel_stops', [])

        # Total cost must be non-negative
        assert total_cost >= 0, f"Total cost is negative: {total_cost}"

        # Each fuel stop must have non-negative gallons and cost
        for stop in fuel_stops:
            gallons = stop.get('gallons_purchased', 0)
            cost = stop.get('cost', 0)
            assert gallons >= 0, f"Negative gallons at {stop['name']}: {gallons}"
            assert cost >= 0, f"Negative cost at {stop['name']}: {cost}"


@pytest.mark.django_db
def test_route_distance_and_geometry():
    """
    Test that the API returns route geometry and total distance.
    Expected: Response includes 'route_geometry' (GeoJSON) and positive 'total_distance_miles'.
    """
    client = APIClient()

    start = '40.7128,-74.0060'
    end = '34.0522,-118.2437'

    response = client.get(reverse('get_route'), {'start': start, 'end': end})

    if response.status_code == 200:
        data = response.data.get('data', {})
        
        # Check route_geometry exists and is valid GeoJSON LineString
        route_geometry = data.get('route_geometry')
        assert route_geometry is not None
        assert route_geometry.get('type') == 'LineString'
        assert 'coordinates' in route_geometry
        assert len(route_geometry['coordinates']) > 0

        # Check total distance is positive
        total_distance = data.get('total_distance_miles', 0)
        assert total_distance > 0, f"Total distance should be positive, got {total_distance}"


@pytest.mark.django_db
def test_500_mile_range_constraint():
    """
    Test that long routes include fuel stops (respecting 500-mile vehicle range).
    Expected: Routes > 500 miles should have at least one fuel stop.
    """
    client = APIClient()

    start = '40.7128,-74.0060'  # NYC
    end = '34.0522,-118.2437'   # LA (approx 2100+ miles)

    response = client.get(reverse('get_route'), {'start': start, 'end': end})

    if response.status_code == 200:
        data = response.data.get('data', {})
        total_distance = data.get('total_distance_miles', 0)

        # For very long routes, we should have fuel stops
        if total_distance > 500:
            fuel_stops = data.get('fuel_stops', [])
            assert len(fuel_stops) > 0, f"Long routes (>{total_distance} mi) should have at least one fuel stop"