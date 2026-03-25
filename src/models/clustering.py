import pandas as pd
import numpy as np
import os
import joblib
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


def _assign_tier_by_rank(rank, total_clusters):
    if total_clusters <= 1:
        return "Critical"
    if rank == 1:
        return "Critical"
    if rank <= max(2, int(np.ceil(total_clusters * 0.4))):
        return "High"
    if rank <= max(3, int(np.ceil(total_clusters * 0.75))):
        return "Medium"
    return "Low"


def _safe_priority_score(values):
    min_v = values.min()
    max_v = values.max()
    if np.isclose(max_v, min_v):
        return pd.Series(np.full(len(values), 50.0), index=values.index)
    return ((values - min_v) / (max_v - min_v) * 100).round(2)

def load_data():
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    waste_df = pd.read_csv(os.path.join(data_dir, 'food_waste.csv'))
    restaurants_df = pd.read_csv(os.path.join(data_dir, 'restaurants.csv'))
    demand_df = pd.read_csv(os.path.join(data_dir, 'food_demand.csv'))
    regions_df = pd.read_csv(os.path.join(data_dir, 'regions.csv'))
    
    return waste_df, restaurants_df, demand_df, regions_df

def create_waste_clusters(waste_df, restaurants_df, n_clusters=4):
    # Aggregate waste per restaurant
    avg_waste = waste_df.groupby('restaurant_id')['surplus_food_kg'].mean().reset_index()
    # Merge with location
    waste_loc = pd.merge(avg_waste, restaurants_df[['restaurant_id', 'lat', 'lng', 'restaurant_type']])
    
    # We cluster based on lat, lng, and avg surplus
    X = waste_loc[['lat', 'lng', 'surplus_food_kg']]
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    waste_loc['cluster'] = kmeans.fit_predict(X_scaled)
    
    # Identify high waste clusters
    cluster_waste = waste_loc.groupby('cluster')['surplus_food_kg'].mean()
    high_waste_cluster = cluster_waste.idxmax()
    waste_loc['is_high_waste_hotspot'] = waste_loc['cluster'] == high_waste_cluster

    # Add human-readable cluster metadata for richer downstream analysis.
    waste_cluster_stats = (
        cluster_waste.sort_values(ascending=False)
        .reset_index(name='cluster_avg_surplus_kg')
    )
    waste_cluster_stats['cluster_rank'] = np.arange(1, len(waste_cluster_stats) + 1)
    waste_cluster_stats['cluster_tier'] = waste_cluster_stats['cluster_rank'].apply(
        lambda r: _assign_tier_by_rank(r, len(waste_cluster_stats))
    )
    waste_cluster_stats['cluster_label'] = waste_cluster_stats['cluster_tier'].map(
        lambda t: f"Waste Hotspot - {t}"
    )

    waste_loc = waste_loc.merge(waste_cluster_stats, on='cluster', how='left')
    waste_loc['waste_priority_score'] = _safe_priority_score(waste_loc['surplus_food_kg'])
    
    return kmeans, scaler, waste_loc

def create_demand_clusters(demand_df, regions_df, n_clusters=4):
    # Aggregate demand per region
    avg_demand = demand_df.groupby('region_id')['food_demand_kg'].mean().reset_index()
    # Merge with location
    demand_loc = pd.merge(avg_demand, regions_df[['region_id', 'lat', 'lng', 'region_name']])
    
    # We cluster based on lat, lng, and avg demand
    X = demand_loc[['lat', 'lng', 'food_demand_kg']]
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    demand_loc['cluster'] = kmeans.fit_predict(X_scaled)
    
    # Identify high demand clusters
    cluster_demand = demand_loc.groupby('cluster')['food_demand_kg'].mean()
    high_demand_cluster = cluster_demand.idxmax()
    demand_loc['is_high_demand_hotspot'] = demand_loc['cluster'] == high_demand_cluster

    # Add human-readable cluster metadata for richer downstream analysis.
    demand_cluster_stats = (
        cluster_demand.sort_values(ascending=False)
        .reset_index(name='cluster_avg_demand_kg')
    )
    demand_cluster_stats['cluster_rank'] = np.arange(1, len(demand_cluster_stats) + 1)
    demand_cluster_stats['cluster_tier'] = demand_cluster_stats['cluster_rank'].apply(
        lambda r: _assign_tier_by_rank(r, len(demand_cluster_stats))
    )
    demand_cluster_stats['cluster_label'] = demand_cluster_stats['cluster_tier'].map(
        lambda t: f"Demand Hotspot - {t}"
    )

    demand_loc = demand_loc.merge(demand_cluster_stats, on='cluster', how='left')
    demand_loc['demand_priority_score'] = _safe_priority_score(demand_loc['food_demand_kg'])
    
    return kmeans, scaler, demand_loc

def main():
    print("Loading data for Clustering...")
    waste_df, restaurants_df, demand_df, regions_df = load_data()
    
    # Ensure there are enough sample points for clustering
    requested_waste_k = int(os.getenv('WASTE_CLUSTERS', '4'))
    requested_demand_k = int(os.getenv('DEMAND_CLUSTERS', '4'))
    n_waste_clusters = min(max(2, requested_waste_k), len(restaurants_df))
    n_demand_clusters = min(max(2, requested_demand_k), len(regions_df))
    
    print(f"Applying K-Means Clustering on Food Waste (k={n_waste_clusters})...")
    waste_kmeans, waste_scaler, waste_clustered_df = create_waste_clusters(waste_df, restaurants_df, n_clusters=n_waste_clusters)
    print("Waste Clustering complete.")
    
    print(f"Applying K-Means Clustering on Food Demand (k={n_demand_clusters})...")
    demand_kmeans, demand_scaler, demand_clustered_df = create_demand_clusters(demand_df, regions_df, n_clusters=n_demand_clusters)
    print("Demand Clustering complete.")
    
    # Save clustered data to use in the dashboard
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    waste_clustered_df.to_csv(os.path.join(data_dir, 'clustered_waste.csv'), index=False)
    demand_clustered_df.to_csv(os.path.join(data_dir, 'clustered_demand.csv'), index=False)

    # Save compact summaries for quick inspection.
    waste_clustered_df.groupby(
        ['cluster', 'cluster_label', 'cluster_tier', 'cluster_rank'],
        as_index=False
    ).agg(
        restaurants_count=('restaurant_id', 'count'),
        avg_surplus_kg=('surplus_food_kg', 'mean')
    ).sort_values('cluster_rank').to_csv(
        os.path.join(data_dir, 'clustered_waste_summary.csv'),
        index=False
    )

    demand_clustered_df.groupby(
        ['cluster', 'cluster_label', 'cluster_tier', 'cluster_rank'],
        as_index=False
    ).agg(
        regions_count=('region_id', 'count'),
        avg_demand_kg=('food_demand_kg', 'mean')
    ).sort_values('cluster_rank').to_csv(
        os.path.join(data_dir, 'clustered_demand_summary.csv'),
        index=False
    )
    
    # Save models
    models_dir = os.path.join(os.path.dirname(__file__), 'saved_models')
    os.makedirs(models_dir, exist_ok=True)
    
    joblib.dump({'model': waste_kmeans, 'scaler': waste_scaler}, os.path.join(models_dir, 'kmeans_waste.pkl'))
    joblib.dump({'model': demand_kmeans, 'scaler': demand_scaler}, os.path.join(models_dir, 'kmeans_demand.pkl'))
    
    print(f"Clustering models and datasets saved.")

if __name__ == "__main__":
    main()
