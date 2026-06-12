# Route Planner API

This project provides an API for calculating optimal routes between two US locations, including the cost of fuel and identifying cost-effective fuel stops along the route. The API minimizes total fuel cost based on real fuel-station price data, while respecting a vehicle's maximum range of 500 miles per tank and assuming 10 miles per gallon fuel efficiency.

Built with Django and uses the free OSRM routing service for map and distance calculations.

## Features
- **Route Calculation**: Get the most cost-effective route between two US locations using OSRM.
- **Optimal Fuel Stops**: Identify the cheapest fuel stations along the route, respecting a 500-mile vehicle range and 10 mpg fuel efficiency.
- **Total Fuel Cost**: Calculate and return the total money spent on fuel for the entire trip.
- **Flexible Input**: Accept both coordinates (`latitude,longitude`) and US address strings for start/end locations.

## API Endpoints

### `GET /api/route/`

#### Description:
This endpoint calculates the optimal route between two US locations and returns the route geometry, fuel stops, and total fuel cost. The API makes a single call to the OSRM routing service.

#### Parameters:
- `start` (required): Starting location. Can be:
  - **Coordinates**: `latitude,longitude` (e.g., `40.7128,-74.0060` for New York City)
  - **Address**: Any US address string (e.g., `New York, NY` or `Los Angeles, California`)
- `end` (required): Ending location in the same format as `start`.

#### Vehicle Assumptions:
- **Maximum Range**: 500 miles per full tank
- **Fuel Efficiency**: 10 miles per gallon (mpg)
- **Fuel Pricing**: Based on real fuel-station price data (OPIS Truckstop)

#### Response Fields:
- `data`: Object containing:
  - `total_cost`: Total fuel cost in USD for the entire trip.
  - `fuel_stops`: Array of fuel stations where the vehicle should refuel.
    - `name`: Truckstop name.
    - `latitude`, `longitude`: Station coordinates.
    - `price_per_gallon`: Price of fuel at this station.
    - `gallons_purchased`: Amount of fuel to purchase at this station.
    - `cost`: Cost of fuel purchased at this station.
  - `route_geometry`: GeoJSON LineString representing the route coordinates.
  - `total_distance_miles`: Total distance of the route in miles.
- `status`: HTTP status code (200 = success).
- `message`: Descriptive message.
- `error`: Boolean flag (`false` for success).

#### Example Request (Coordinates):
```http
GET /api/route/?start=40.7128,-74.0060&end=34.0522,-118.2437
```

#### Example Request (Address):
```http
GET /api/route/?start=New%20York,%20NY&end=Los%20Angeles,%20CA
```

#### Example Response:
```json
{
    "data": {
        "total_cost": 352.50,
        "fuel_stops": [
            {
                "name": "LOVES TRAVEL STOPS #382",
                "latitude": 35.489,
                "longitude": -89.25,
                "price_per_gallon": 2.85,
                "gallons_purchased": 50.0,
                "cost": 142.50
            },
            {
                "name": "TA/PETRO #456",
                "latitude": 32.5,
                "longitude": -92.0,
                "price_per_gallon": 2.80,
                "gallons_purchased": 30.0,
                "cost": 84.00
            }
        ],
        "route_geometry": {
            "type": "LineString",
            "coordinates": [
                [-74.0060, 40.7128],
                [-73.9352, 40.7306],
                ...
                [-118.2437, 34.0522]
            ]
        },
        "total_distance_miles": 2100.5
    },
    "status": 200,
    "message": "Route found successfully",
    "error": false
}
```

#### Fuel Cost Calculation:
The total fuel cost is calculated as:
- Total miles ÷ 10 mpg = gallons needed
- Gallons are purchased at the cheapest reachable stations along the route
- Cost = Σ (gallons purchased at each station × price per gallon at that station)

## Installation

### Prerequisites:
- Python 3.8+
- Django 4.2+ (latest stable)
- Virtual environment (venv or conda)

### Setup Instructions:

1. Clone or download the repository:
    ```bash
    git clone <repository-url>
    cd spotter.v2
    ```

2. Create and activate a virtual environment:
    ```bash
    # On Windows
    python -m venv venv
    venv\Scripts\activate
    
    # On macOS/Linux
    python3 -m venv venv
    source venv/bin/activate
    ```

3. Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

4. Generate fuel-station data (one-time setup):
    ```bash
    python planner/scripts/process_fuel_stations.py
    ```
    This geocodes fuel stations from the provided CSV and generates `planner/scripts/fuel_stations.csv`. 
    **Note:** This may take 30+ minutes due to geocoding API rate limits.

5. Apply database migrations:
    ```bash
    python manage.py migrate
    ```

6. Run the development server:
    ```bash
    python manage.py runserver
    ```
    The API will be available at `http://127.0.0.1:8000/api/route/`

## Data Sources

- **Routing**: Uses the free [OSRM (Open Source Routing Machine)](http://project-osrm.org/) for route calculation and distance computation.
- **Fuel Prices**: Uses fuel-station pricing data from the included assessment CSV (`planner/data/fuel-prices-for-be-assessment.csv`), preprocessed with geographic coordinates via geocoding.

## Running Tests

Run the test suite to validate the API:

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test
pytest planner/tests.py::test_missing_start_or_end
```

### Test Coverage:
- **Missing Parameters**: Validates that the API returns a 400 error when `start` or `end` is missing.
- **Valid Route**: Confirms the API returns a 200 response with `fuel_stops` and `total_cost` for a valid route.

## Algorithm Overview

The API uses a **dynamic programming approach** to find the cheapest fuel plan:

1. **Route Calculation**: Calls OSRM once to get the route geometry and distance.
2. **Eligible Stations**: Finds all fuel stations within 5 miles of the route.
3. **Optimization**: Uses DP to select the cheapest refuel sequence while respecting the 500-mile max range.
4. **Fuel Cost**: Calculates total cost assuming 10 mpg efficiency and charging each station's respective price.

Key constraints:
- Vehicle cannot travel more than 500 miles without refueling.
- Must be able to reach the destination from the final refuel stop.
- Fuel stations are selected in increasing route order (no backtracking).

## API Performance

- **Single Routing Call**: The API makes only one call to OSRM per request (meets requirement of 1–3 calls max).
- **Cached Fuel Data**: Fuel-station data is loaded once at app startup, avoiding repeated lookups.
- **Fast Response**: Typical response time is < 2 seconds for routes under 2000 miles.

## Troubleshooting

### "Location Not Found"
- The address string could not be geocoded.
- Try using latitude/longitude coordinates instead (e.g., `40.7128,-74.0060`).
- Ensure the location is within the USA.

### "No routes found"
- OSRM could not compute a route between the two locations.
- Verify both locations are in the USA and not isolated.

### "No feasible fuel plan"
- The route is longer than can be covered with available fuel stations.
- Verify that fuel stations exist along the planned route corridor.

## License

This project is provided as-is for the assessment.