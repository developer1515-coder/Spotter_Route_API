import pandas as pd
from geopy.geocoders import Nominatim

# Load and preprocess fuel stations data
fuel_stations_df = pd.read_csv('planner/data/fuel-prices-for-be-assessment.csv')

# Group by Truckstop ID and get the minimum Retail Price
fuel_stations_df = fuel_stations_df.groupby('OPIS Truckstop ID').agg({
    'Truckstop Name': 'first',
    'Address': 'first',
    'City': 'first',
    'State': 'first',
    'Retail Price': 'min'
}).reset_index()

geolocator = Nominatim(user_agent="fuel_optimizer", timeout=10)

def geocode_station(row):
    try:
        print(f"Processing: {row['OPIS Truckstop ID']}")
        address = row['Address'].split()
        address_part = " ".join(_ for _ in address if "US" in _)
        location = geolocator.geocode(f"{address_part}, {row['City']}, {row['State']}")

        if location:
            return pd.Series({'latitude': location.latitude, 'longitude': location.longitude})
        else:
            return pd.Series({'latitude': None, 'longitude': None})
    except Exception as e:
        print(f"Geocoding failed for {row['OPIS Truckstop ID']}: {e}")
        return pd.Series({'latitude': None, 'longitude': None})

print("Calculating Coordinates (This may take around 1 hour)...")
fuel_stations_df[['latitude', 'longitude']] = fuel_stations_df.apply(geocode_station, axis=1)
print("Geocoding completed.")

# Save processed data
fuel_stations_df.to_csv('fuel_stations.csv', index=False)
