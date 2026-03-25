import pandas as pd
import numpy as np
import os

def haversine(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in km"""
    R = 6371.0
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat/2) * np.sin(dlat/2) + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon/2) * np.sin(dlon/2)
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
    return R * c

def match_restaurants_to_ngos(waste_df, ngos_df, demand_df, save=True, rests_df=None):
    """
    Match restaurants with surplus food to NGOs based on distance, capacity, and demand.
    """
    today_waste = waste_df[waste_df['surplus_food_kg'] > 0].copy()
    latest_date = today_waste['date'].max()
    today_waste = today_waste[today_waste['date'] == latest_date]
    
    latest_demand = demand_df[demand_df['date'] == demand_df['date'].max()]
    
    ngos = pd.merge(ngos_df, latest_demand[['region_id', 'food_demand_kg']], on='region_id', how='left')
    ngos['food_demand_kg'] = ngos['food_demand_kg'].fillna(0)
    
    matches = []
    
    ngo_capacities = ngos.set_index('ngo_id')['capacity_kg'].to_dict()
    ngo_demand = ngos.set_index('ngo_id')['food_demand_kg'].to_dict()
    
    if rests_df is None:
        data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
        rests_info = pd.read_csv(os.path.join(data_dir, 'restaurants.csv'))
    else:
        rests_info = rests_df
        
    today_waste = pd.merge(today_waste, rests_info[['restaurant_id', 'lat', 'lng']], on='restaurant_id')
    
    # Sort by highest surplus
    today_waste = today_waste.sort_values(by='surplus_food_kg', ascending=False)
    
    for _, rest in today_waste.iterrows():
        surplus = rest['surplus_food_kg']
        best_ngo = None
        best_score = -float('inf')
        best_transfer = 0
        best_distance = 0
        
        for _, ngo in ngos.iterrows():
            ngo_id = ngo['ngo_id']
            rem_cap = ngo_capacities[ngo_id]
            rem_demand = ngo_demand[ngo_id]
            
            if rem_cap <= 0:
                continue
                
            dist = haversine(rest['lat'], rest['lng'], ngo['lat'], ngo['lng'])
            
            if dist > 50:
                continue
                
            # Simple scoring: 
            # higher demand met = better score
            # larger distance = lower score
            score = (rem_demand * 0.5) - (dist * 2)
            
            if score > best_score:
                best_score = score
                best_ngo = ngo_id
                best_distance = dist
                best_transfer = min(surplus, rem_cap)
                
        if best_ngo is not None and best_transfer > 0:
            matches.append({
                'restaurant_id': rest['restaurant_id'],
                'ngo_id': best_ngo,
                'food_qty_kg': best_transfer,
                'distance_km': best_distance,
                'priority_score': best_score
            })
            
            ngo_capacities[best_ngo] -= best_transfer
            ngo_demand[best_ngo] = max(0, ngo_demand[best_ngo] - best_transfer)
            
    matches_df = pd.DataFrame(matches)
    if save and len(matches_df) > 0:
        matches_df.to_csv(os.path.join(data_dir, 'matched_deliveries.csv'), index=False)
    return matches_df

def main():
    print("Running Intelligent Food Matching...")
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    
    waste_df = pd.read_csv(os.path.join(data_dir, 'food_waste.csv'))
    ngos_df = pd.read_csv(os.path.join(data_dir, 'ngos.csv'))
    demand_df = pd.read_csv(os.path.join(data_dir, 'food_demand.csv'))
    
    matches_df = match_restaurants_to_ngos(waste_df, ngos_df, demand_df)
    print(f"Total Matches found: {len(matches_df)}")
    print(f"Total Food Matched: {matches_df['food_qty_kg'].sum()} kg")

if __name__ == "__main__":
    main()
