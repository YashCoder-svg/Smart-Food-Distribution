import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta

def generate_synthetic_data(num_restaurants=50, num_ngos=10, num_regions=5, days=30):
    """
    Generates synthetic data for the Smart Food Waste Redistribution System.
    """
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    os.makedirs(data_dir, exist_ok=True)
    
    np.random.seed(42)
    
    # 1. Generate Regions
    cities = [
        {"name": "Mumbai", "lat": 19.0760, "lng": 72.8777},
        {"name": "Delhi", "lat": 28.7041, "lng": 77.1025},
        {"name": "Bangalore", "lat": 12.9716, "lng": 77.5946},
        {"name": "Hyderabad", "lat": 17.3850, "lng": 78.4867},
        {"name": "Ahmedabad", "lat": 23.0225, "lng": 72.5714},
        {"name": "Chennai", "lat": 13.0827, "lng": 80.2707},
        {"name": "Kolkata", "lat": 22.5726, "lng": 88.3639},
        {"name": "Pune", "lat": 18.5204, "lng": 73.8567},
        {"name": "Jaipur", "lat": 26.9124, "lng": 75.7873},
        {"name": "Lucknow", "lat": 26.8467, "lng": 80.9462}
    ]
    
    # Pick regions from these cities (cycling if needed)
    region_data = []
    for i in range(num_regions):
        city = cities[i % len(cities)]
        suffix = f"_{i//len(cities)+1}" if i >= len(cities) else ""
        region_data.append({
            'region_id': i + 1,
            'region_name': city['name'] + suffix,
            'population_density': np.random.randint(1000, 10000),
            'poverty_index': np.random.uniform(0.1, 0.8),
            'lat': city['lat'] + np.random.uniform(-0.05, 0.05), # City center with slight noise
            'lng': city['lng'] + np.random.uniform(-0.05, 0.05)
        })
    regions = pd.DataFrame(region_data)
    
    # 2. Generate Restaurants
    restaurant_types = ['Cafe', 'Fast Food', 'Fine Dining', 'Buffet', 'Bakery']
    
    rest_regions = np.random.choice(regions['region_id'], num_restaurants)
    rest_lats, rest_lngs = [], []
    for rid in rest_regions:
        r_lat = regions.loc[regions['region_id'] == rid, 'lat'].values[0]
        r_lng = regions.loc[regions['region_id'] == rid, 'lng'].values[0]
        rest_lats.append(r_lat + np.random.uniform(-0.05, 0.05)) # Random scatter around region center
        rest_lngs.append(r_lng + np.random.uniform(-0.05, 0.05))
        
    restaurants = pd.DataFrame({
        'restaurant_id': range(1, num_restaurants + 1),
        'region_id': rest_regions,
        'restaurant_type': np.random.choice(restaurant_types, num_restaurants),
        'daily_customers': np.random.randint(50, 500, num_restaurants),
        'lat': rest_lats,
        'lng': rest_lngs
    })
    
    # 3. Generate NGOs
    ngo_regions = np.random.choice(regions['region_id'], num_ngos)
    ngo_lats, ngo_lngs = [], []
    for rid in ngo_regions:
        r_lat = regions.loc[regions['region_id'] == rid, 'lat'].values[0]
        r_lng = regions.loc[regions['region_id'] == rid, 'lng'].values[0]
        ngo_lats.append(r_lat + np.random.uniform(-0.05, 0.05))
        ngo_lngs.append(r_lng + np.random.uniform(-0.05, 0.05))
        
    ngos = pd.DataFrame({
        'ngo_id': range(1, num_ngos + 1),
        'region_id': ngo_regions,
        'capacity_kg': np.random.randint(50, 200, num_ngos),
        'lat': ngo_lats,
        'lng': ngo_lngs
    })
    
    # 4. Generate Food Waste Records (Time Series)
    start_date = datetime.now() - timedelta(days=days)
    dates = [start_date + timedelta(days=i) for i in range(days)]
    
    waste_records = []
    for date in dates:
        for _, row in restaurants.iterrows():
            is_weekend = date.weekday() >= 5
            is_event = np.random.choice([0, 1], p=[0.9, 0.1])
            time_of_day = np.random.choice(['Morning', 'Afternoon', 'Evening', 'Night'])
            
            # Base waste slightly correlated with customers and type
            base_waste = row['daily_customers'] * np.random.uniform(0.05, 0.15)
            if row['restaurant_type'] == 'Buffet':
                base_waste *= 1.5
            
            # Weekend and event modifiers
            if is_weekend:
                base_waste *= 1.2
            if is_event:
                base_waste *= 1.3
                
            generated_surplus = max(0, int(np.random.normal(base_waste, base_waste * 0.2)))
            
            waste_records.append({
                'date': date.strftime('%Y-%m-%d'),
                'restaurant_id': row['restaurant_id'],
                'day_of_week': date.weekday(),
                'is_weekend': is_weekend,
                'is_event': is_event,
                'time_of_day': time_of_day,
                'surplus_food_kg': generated_surplus
            })
            
    waste_df = pd.DataFrame(waste_records)
    
    # 5. Generate Food Demand Data (Time Series)
    demand_records = []
    weather_conditions = ['Clear', 'Rain', 'Extreme Heat']
    
    for date in dates:
        weather = np.random.choice(weather_conditions, p=[0.7, 0.2, 0.1])
        local_event = np.random.choice([0, 1], p=[0.85, 0.15])
        
        for _, row in regions.iterrows():
            # Base demand correlated with population and poverty
            base_demand = (row['population_density'] / 100) * row['poverty_index']
            
            if weather != 'Clear':
                base_demand *= 1.2
            if local_event:
                base_demand *= 1.1
                
            demand = max(0, int(np.random.normal(base_demand, base_demand * 0.1)))
            
            demand_records.append({
                'date': date.strftime('%Y-%m-%d'),
                'region_id': row['region_id'],
                'weather_condition': weather,
                'local_event': local_event,
                'food_demand_kg': demand
            })
            
    demand_df = pd.DataFrame(demand_records)
    
    # Save to CSV
    regions.to_csv(os.path.join(data_dir, 'regions.csv'), index=False)
    restaurants.to_csv(os.path.join(data_dir, 'restaurants.csv'), index=False)
    ngos.to_csv(os.path.join(data_dir, 'ngos.csv'), index=False)
    waste_df.to_csv(os.path.join(data_dir, 'food_waste.csv'), index=False)
    demand_df.to_csv(os.path.join(data_dir, 'food_demand.csv'), index=False)
    
    print(f"✅ Generated synthetic data in {data_dir}")
    print(f"Regions: {len(regions)}")
    print(f"Restaurants: {len(restaurants)}")
    print(f"NGOs: {len(ngos)}")
    print(f"Waste Records: {len(waste_df)}")
    print(f"Demand Records: {len(demand_df)}")

if __name__ == "__main__":
    print("Generating Synthetic Data...")
    generate_synthetic_data(num_restaurants=200, num_ngos=40, num_regions=10, days=30)
