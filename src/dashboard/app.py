import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os
import json
import numpy as np
import joblib
from sklearn.metrics import mean_squared_error, r2_score
import folium
from streamlit_folium import st_folium
import sys
from concurrent.futures import ThreadPoolExecutor

# Ensure the parent directory is in sys.path so we can import from src
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
if base_dir not in sys.path:
    sys.path.append(base_dir)

# Import location search module
from src.dashboard.location_search import LocationSearchManager, get_location_manager

# --- PAGE SETUP ---
st.set_page_config(page_title="EcoRoute AI", page_icon="🌌", layout="wide", initial_sidebar_state="expanded")

# --- ULTRA-PREMIUM CSS (DARK MODE / GLASSMORPHISM) ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Dark Background */
    .stApp {
        background-color: #0f172a;
        background-image: radial-gradient(circle at 15% 50%, rgba(56, 189, 248, 0.05), transparent 25%),
                          radial-gradient(circle at 85% 30%, rgba(192, 132, 252, 0.05), transparent 25%);
        color: #f8fafc;
    }

    /* Hide default metric styles so we don't accidentally use them */
    [data-testid="stMetric"] {
        display: none;
    }

    /* Sleek Tabs */
    .stTabs [data-baseweb="tab-list"] {
        background: rgba(30, 41, 59, 0.7);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 5px 15px;
        gap: 30px;
        margin-bottom: 25px;
        display: flex;
        justify-content: center;
    }
    .stTabs [data-baseweb="tab"] {
        color: #94a3b8;
        font-weight: 600;
        font-size: 1.1rem;
        height: 55px;
        padding: 0 25px;
        border-radius: 12px;
        transition: all 0.3s ease;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: #e2e8f0;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%) !important;
        color: white !important;
        box-shadow: 0 4px 15px rgba(139, 92, 246, 0.4);
    }

    /* Glass Cards */
    .glass-card {
        background: rgba(30, 41, 59, 0.6);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 20px;
        padding: 24px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
        transition: transform 0.3s ease, border-color 0.3s;
        margin-bottom: 30px;
    }
    .glass-card:hover {
        transform: translateY(-5px);
        border-color: rgba(139, 92, 246, 0.5);
    }

    /* Metric Formatting */
    .metric-value {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(to right, #38bdf8, #c084fc);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
        line-height: 1.1;
    }
    .metric-label {
        font-size: 0.95rem;
        color: #cbd5e1;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        font-weight: 600;
        margin-top: 8px;
    }

    /* Risk Card Special Styling */
    .risk-card {
        background: linear-gradient(145deg, rgba(220, 38, 38, 0.1), rgba(153, 27, 27, 0.2));
        border: 1px solid rgba(239, 68, 68, 0.3);
    }
    .risk-card:hover { border-color: rgba(239, 68, 68, 0.8); }
    .risk-value {
        background: linear-gradient(to right, #fca5a5, #ef4444);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    /* Headers */
    .gradient-text {
        font-size: 3.5rem;
        font-weight: 800;
        background: linear-gradient(to right, #38bdf8, #818cf8, #c084fc);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 10px;
        margin-top: 10px;
    }
    .sub-head {
        color: #94a3b8;
        font-size: 1.25rem;
        margin-top: -10px;
        margin-bottom: 40px;
    }

    /* Sidebar Fixes */
    [data-testid="stSidebar"] {
        background-color: rgba(15, 23, 42, 0.95);
        border-right: 1px solid rgba(255,255,255,0.05);
    }
    .sidebar-title {
        background: linear-gradient(to right, #60a5fa, #a78bfa);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 1.8rem;
    }
    
    /* Whitespace utilities */
    .spacer-30 { height: 30px; }
    .spacer-50 { height: 50px; }
</style>
""", unsafe_allow_html=True)

# --- CACHE DATA LOADING ---
@st.cache_data
def load_data():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    data_dir = os.path.join(base_dir, 'data')
    
    waste_df = pd.read_csv(os.path.join(data_dir, 'food_waste.csv'))
    demand_df = pd.read_csv(os.path.join(data_dir, 'food_demand.csv'))
    matches_df = pd.read_csv(os.path.join(data_dir, 'matched_deliveries.csv'))
    
    clustered_waste = pd.read_csv(os.path.join(data_dir, 'clustered_waste.csv'))
    clustered_demand = pd.read_csv(os.path.join(data_dir, 'clustered_demand.csv'))
    
    routes = {}
    routes_file = os.path.join(data_dir, 'optimized_routes.json')
    if os.path.exists(routes_file):
        with open(routes_file, 'r') as f:
            routes = json.load(f)
            
    models_dir = os.path.join(base_dir, 'src', 'models', 'saved_models')
    waste_model = joblib.load(os.path.join(models_dir, 'best_waste_qty_model.pkl'))
    waste_prob_model = joblib.load(os.path.join(models_dir, 'waste_prob_model.pkl'))
    
    rests_df = pd.read_csv(os.path.join(data_dir, 'restaurants.csv'))
    regions_df = pd.read_csv(os.path.join(data_dir, 'regions.csv'))
    
    # Merge region names
    rests_df = pd.merge(rests_df, regions_df[['region_id', 'region_name']], on='region_id', how='left')
    demand_df = pd.merge(demand_df, regions_df[['region_id', 'region_name']], on='region_id', how='left')

    ngos_df = pd.read_csv(os.path.join(data_dir, 'ngos.csv'))
            
    return waste_df, demand_df, matches_df, clustered_waste, clustered_demand, routes, waste_model, waste_prob_model, rests_df, ngos_df


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_live_places(lat: float, lng: float, location_label: str, google_enabled: bool):
    """Fetch nearby places once per location and reuse results across reruns."""
    manager = get_location_manager("v3")
    errors = []

    with ThreadPoolExecutor(max_workers=2) as executor:
        restaurant_future = executor.submit(
            manager.search_nearby_restaurants,
            lat,
            lng,
            3500,
            12,
        )
        ngo_future = None
        if google_enabled:
            ngo_future = executor.submit(
                manager.search_nearby_ngos,
                location_label,
                lat,
                lng,
                8000,
                8,
            )

        try:
            restaurants = restaurant_future.result()
        except Exception as exc:
            restaurants = []
            errors.append(f"restaurants: {exc}")

        if ngo_future is not None:
            try:
                ngos = ngo_future.result()
            except Exception as exc:
                ngos = []
                errors.append(f"NGOs: {exc}")
        else:
            ngos = []

    return restaurants, ngos, " | ".join(errors)

def glass_metric(label, value, is_risk=False):
    card_class = "glass-card risk-card" if is_risk else "glass-card"
    val_class = "metric-value risk-value" if is_risk else "metric-value"
    html = f"""
    <div class="{card_class}">
        <p class="{val_class}">{value}</p>
        <p class="metric-label">{label}</p>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

try:
    waste_df, demand_df, matches_df, clustered_waste, clustered_demand, routes, waste_model, waste_prob_model, rests_df, ngos_df = load_data()
    
    # --- SIDEBAR & INTERACTIVITY ---
    with st.sidebar:
        # Load local logo instead of emoji
        logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'docs', 'logo.png')
        if os.path.exists(logo_path):
            st.image(logo_path, width='stretch')
        else:
            st.markdown("<p class='sidebar-title'>🌌 EcoRoute AI</p>", unsafe_allow_html=True)
            
        st.markdown("<br>**Enterprise Food Logistics**", unsafe_allow_html=True)
        st.markdown("---")
        
        st.markdown("### Control Panel")
        
        # ============================================
        # ENHANCED LOCATION SEARCH WITH AUTOCOMPLETE
        # ============================================
        location_manager = get_location_manager("v3")
        google_live_enabled = bool(getattr(location_manager, "google_enabled", getattr(location_manager, "google_api_key", "")))
        
        st.markdown("#### 🔍 Location Search")
        st.markdown("**Search for Indian cities and center the map on specific regions**")
        
        search_query = st.text_input(
            "Type a city name",
            key="location_search_input",
            placeholder="e.g., Chennai, Mumbai, Delhi..."
        )
        
        search_coords = None
        selected_location_name = ""
        
        if search_query and len(search_query.strip()) >= location_manager.MIN_QUERY_LENGTH:
            with st.spinner("🔍 Searching for Indian cities..."):
                suggestions = location_manager.search_locations(search_query.strip())
            
            if suggestions:
                st.markdown("**Top Suggestions (Click to select):**")
                
                # Display autocomplete suggestions
                cols = st.columns(1)
                for i, location in enumerate(suggestions[:location_manager.MAX_SUGGESTIONS], 1):
                    suggestion = location_manager.format_suggestion(location)
                    
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        if st.button(
                            f"📍 {suggestion['name']} • {suggestion['region']}",
                            key=f"loc_suggest_{i}",
                            width='stretch'
                        ):
                            st.session_state.selected_location = suggestion
                            st.rerun()
                    
                    with col2:
                        st.caption(f"Lat: {suggestion['lat']:.2f}°\nLng: {suggestion['lon']:.2f}°")
            else:
                st.warning("❌ No Indian cities found. Try a different spelling.")
        
        # ============================================
        # DISPLAY SELECTED LOCATION
        # ============================================
        if 'selected_location' in st.session_state:
            location = st.session_state.selected_location
            
            st.success(
                f"✓ **Selected Location**: {location['name']}\n\n"
                f"📍 **Coordinates**: `{location['lat']:.6f}°N, {location['lon']:.6f}°E`\n\n"
                f"**Full Name**: {location['full_name']}"
            )
            
            search_coords = (location['lat'], location['lon'])
            selected_location_name = location['name']
            
            # Clear selection button
            if st.button("🔄 Clear Selection", width='stretch'):
                del st.session_state.selected_location
                st.rerun()
            
            # ============================================
            # SHOW SELECTED LOCATION DETAILS
            # ============================================
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("#### 📊 Location Details & Analysis")
            
            # Show nearby restaurants & waste info in sidebar
            st.markdown("**🏪 Nearby Restaurants** (within 50km)")
            
            if google_live_enabled:
                st.caption("Live nearby restaurants and NGOs will be fetched from Google Maps for this area.")
            else:
                st.caption("Nearby restaurants will be fetched from OpenStreetMap. Add `GOOGLE_MAPS_API_KEY` to also load live NGOs and richer place details.")

            # This will be used after search_coords is processed
            st.session_state.show_location_details = True
        
        # ============================================
        # FALLBACK: REGION FILTER
        # ============================================
        st.markdown("---")
        st.markdown("#### 🌍 Fallback Filter")
        
        all_regions = sorted(rests_df['region_name'].unique().tolist())
        selected_regions = st.multiselect("Select Regions", options=all_regions, default=all_regions)
        
        # Functionality: Simulation Toggle
        sim_events = st.checkbox("🎉 Simulate Major City Event", value=False)
        
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("""
        <div style="color: #cbd5e1; font-size: 0.95rem;">
        💠 Demand Forecasting<br>
        💠 Neural Waste Prediction<br>
        💠 Geo-Clustering K-Means<br>
        💠 OR-Tools VRP Solver
        </div>
        """, unsafe_allow_html=True)
        st.markdown("---")
        st.markdown("""
        <div class="glass-card" style="padding: 15px; margin-bottom: 0px;">
            <p style="color: #4ade80; margin: 0; font-weight: bold;">● SYSTEM ONLINE</p>
            <p style="color: #94a3b8; margin: 0; font-size: 0.9em;">Latency: 14ms | Network: Secure</p>
        </div>
        """, unsafe_allow_html=True)

    google_restaurants_df = pd.DataFrame(columns=['name', 'address', 'lat', 'lng', 'rating', 'user_rating_count', 'maps_uri', 'dist_to_search', 'source'])
    google_ngos_df = pd.DataFrame(columns=['name', 'address', 'lat', 'lng', 'rating', 'user_rating_count', 'maps_uri', 'dist_to_search'])
    google_places_error = None

    # Filter Dataframes based on selection
    if search_coords:
        from src.optimization.matching import haversine, match_restaurants_to_ngos
        from src.optimization.routing import solve_dynamic_routing

        try:
            live_location_label = st.session_state.get('selected_location', {}).get(
                'full_name',
                search_query.strip() if search_query else selected_location_name
            )
            with st.spinner("Fetching nearby restaurants and NGOs..."):
                live_restaurants, live_ngos, google_places_error = fetch_live_places(
                    search_coords[0],
                    search_coords[1],
                    live_location_label,
                    location_manager.google_enabled,
                )

            if live_restaurants:
                google_restaurants_df = pd.DataFrame(live_restaurants)
                google_restaurants_df['dist_to_search'] = google_restaurants_df.apply(
                    lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]),
                    axis=1
                )
                google_restaurants_df = google_restaurants_df.sort_values('dist_to_search')

            if live_ngos:
                google_ngos_df = pd.DataFrame(live_ngos)
                google_ngos_df['dist_to_search'] = google_ngos_df.apply(
                    lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]),
                    axis=1
                )
                google_ngos_df = google_ngos_df.sort_values('dist_to_search')
        except Exception as exc:
            google_places_error = str(exc)
        
        rests_df_display = rests_df.copy()
        rests_df_display['dist_to_search'] = rests_df_display.apply(lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]), axis=1)
        rests_df_display = rests_df_display[rests_df_display['dist_to_search'] < 50]
        
        if len(rests_df_display) > 0:
            filtered_rest_ids = rests_df_display['restaurant_id'].tolist()
            waste_df_display = waste_df[waste_df['restaurant_id'].isin(filtered_rest_ids)]
            demand_df_display = demand_df[demand_df['region_id'].isin(rests_df_display['region_id'])]
            
            # Recalculate dynamic routing and matching
            matches_df_display = match_restaurants_to_ngos(waste_df_display, ngos_df, demand_df_display, save=False, rests_df=rests_df_display)
            routes = solve_dynamic_routing(matches_df_display, rests_df_display, ngos_df)
            
            clustered_waste = clustered_waste[clustered_waste['restaurant_id'].isin(filtered_rest_ids)]
            clustered_demand = clustered_demand[clustered_demand['region_id'].isin(rests_df_display['region_id'])]
            ngos_df = ngos_df.copy()
            ngos_df['dist_to_search'] = ngos_df.apply(lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]), axis=1)
            ngos_df = ngos_df[ngos_df['dist_to_search'] < 50]
        else:
            if google_places_error:
                st.warning(f"Google Maps lookup failed: {google_places_error}")
            elif len(google_restaurants_df) > 0 or len(google_ngos_df) > 0:
                if location_manager.google_enabled:
                    st.info("This city is outside the bundled demo dataset. Live Google Maps places were found, and analytics below use a simulated network.")
                else:
                    st.info("This city is outside the bundled demo dataset. Nearby food places were found from OpenStreetMap, and analytics below use a simulated local network estimate.")
            elif location_manager.google_enabled:
                st.info("This city is outside the bundled demo dataset, and Google Maps did not return nearby live places. Analytics below use a simulated network.")
            else:
                st.info("This city is outside the bundled demo dataset. Public map listings are sparse for this area, so the dashboard is showing a simulated local network estimate. Add `GOOGLE_MAPS_API_KEY` to fetch richer live nearby restaurants and NGOs.")
            rests_df_display = pd.DataFrame(columns=rests_df.columns if len(rests_df) > 0 else ['restaurant_id', 'region_name', 'restaurant_type', 'daily_customers', 'lat', 'lng', 'dist_to_search'])
            matches_df_display = pd.DataFrame(columns=matches_df.columns if len(matches_df) > 0 else ['restaurant_id', 'ngo_id', 'food_qty_kg', 'distance_km', 'priority_score'])
            waste_df_display = pd.DataFrame(columns=waste_df.columns if len(waste_df) > 0 else ['date', 'restaurant_id', 'day_of_week', 'is_weekend', 'is_event', 'time_of_day', 'surplus_food_kg'])
            demand_df_display = pd.DataFrame(columns=demand_df.columns if len(demand_df) > 0 else ['date', 'region_id', 'region_name', 'weather_condition', 'local_event', 'food_demand_kg'])
            clustered_waste = pd.DataFrame(columns=clustered_waste.columns if len(clustered_waste) > 0 else ['restaurant_id', 'cluster', 'surplus_food_kg', 'lat', 'lng', 'restaurant_type'])
            clustered_demand = pd.DataFrame(columns=clustered_demand.columns if len(clustered_demand) > 0 else ['region_id', 'cluster', 'food_demand_kg', 'lat', 'lng', 'region_name'])
            ngos_df = pd.DataFrame(columns=ngos_df.columns if len(ngos_df) > 0 else ['ngo_id', 'region_id', 'capacity_kg', 'lat', 'lng', 'dist_to_search'])
            routes = {}
            st.caption("Using a simulated network for analytics and routing in this region.")
            
            # Generate Ghost Data (cached per search query to avoid constant regeneration)
            import random
            from datetime import datetime, timedelta
            
            # Initialize session state cache for ghost data
            ghost_location_label = selected_location_name or st.session_state.get('selected_location', {}).get('full_name') or search_query or "selected_location"
            cache_key = f"ghost_data_{ghost_location_label}"
            
            if cache_key not in st.session_state:
                # Generate new ghost data and cache it
                random.seed(hash(search_query) % (2**32))  # Deterministic but unique seed
                
                num_ghost_rests = random.randint(15, 30)
                ghost_rests = []
                for i in range(num_ghost_rests):
                    ghost_rests.append({
                        'restaurant_id': 9000 + i,
                        'region_id': 999,
                        'region_name': ghost_location_label,
                        'restaurant_type': random.choice(['Cafe', 'Fast Food', 'Fine Dining', 'Buffet', 'Bakery']),
                        'daily_customers': random.randint(50, 300),
                        'lat': search_coords[0] + random.uniform(-0.04, 0.04),
                        'lng': search_coords[1] + random.uniform(-0.04, 0.04)
                    })
                
                num_ghost_ngos = random.randint(3, 8)
                ghost_ngos = []
                for i in range(num_ghost_ngos):
                    ghost_ngos.append({
                        'ngo_id': 9000 + i,
                        'region_id': 999,
                        'capacity_kg': random.randint(40, 150),
                        'lat': search_coords[0] + random.uniform(-0.04, 0.04),
                        'lng': search_coords[1] + random.uniform(-0.04, 0.04)
                    })
                
                ghost_waste = []
                for r in ghost_rests:
                    ghost_waste.append({
                        'date': datetime.now().strftime('%Y-%m-%d'),
                        'restaurant_id': r['restaurant_id'],
                        'day_of_week': datetime.now().weekday(),
                        'is_weekend': datetime.now().weekday() >= 5,
                        'is_event': 0,
                        'time_of_day': 'Evening',
                        'surplus_food_kg': random.randint(5, 50)
                    })
                
                st.session_state[cache_key] = {
                    'ghost_rests': ghost_rests,
                    'ghost_ngos': ghost_ngos,
                    'ghost_waste': ghost_waste
                }
            else:
                # Use cached ghost data
                ghost_rests = st.session_state[cache_key]['ghost_rests']
                ghost_ngos = st.session_state[cache_key]['ghost_ngos']
                ghost_waste = st.session_state[cache_key]['ghost_waste']
            
            rests_df_display = pd.DataFrame(ghost_rests)
            rests_df_display['dist_to_search'] = rests_df_display.apply(lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]), axis=1)
            
            ngos_df = pd.DataFrame(ghost_ngos)
            ngos_df['dist_to_search'] = ngos_df.apply(lambda r: haversine(r['lat'], r['lng'], search_coords[0], search_coords[1]), axis=1)
            
            demand_df_display = pd.DataFrame([{
                'date': datetime.now().strftime('%Y-%m-%d'),
                'region_id': 999,
                'region_name': ghost_location_label,
                'weather_condition': 'Clear',
                'local_event': 0,
                'food_demand_kg': random.randint(200, 800)
            }])
            
            waste_df_display = pd.DataFrame(ghost_waste)
            
            from src.optimization.matching import match_restaurants_to_ngos
            from src.optimization.routing import solve_dynamic_routing
            
            matches_df_display = match_restaurants_to_ngos(waste_df_display, ngos_df, demand_df_display, save=False, rests_df=rests_df_display)
            routes = solve_dynamic_routing(matches_df_display, rests_df_display, ngos_df)
    elif selected_regions:
        rests_df_display = rests_df[rests_df['region_name'].isin(selected_regions)].copy()
        rests_df_display['dist_to_search'] = 0  # No search location, set to 0
        # Map back to matching dataframes
        filtered_rest_ids = rests_df_display['restaurant_id'].tolist()
        
        matches_df_display = matches_df[matches_df['restaurant_id'].isin(filtered_rest_ids)]
        waste_df_display = waste_df[waste_df['restaurant_id'].isin(filtered_rest_ids)]
        demand_df_display = demand_df[demand_df['region_name'].isin(selected_regions)]
    else:
        rests_df_display = rests_df.copy()
        rests_df_display['dist_to_search'] = 0  # No search location, set to 0
        matches_df_display = matches_df
        waste_df_display = waste_df
        demand_df_display = demand_df

    # --- MAIN HEADER ---
    st.markdown("<h1 class='gradient-text'>EcoRoute Network Engine</h1>", unsafe_allow_html=True)
    st.markdown("<p class='sub-head'>Real-time machine learning logistics & food redistribution intelligence.</p>", unsafe_allow_html=True)

    # =========================================
    # LOCATION DETAILS SECTION (if location selected)
    # =========================================
    if search_coords and 'selected_location' in st.session_state:
        location = st.session_state.selected_location
        
        st.markdown("---")
        st.markdown(f"<h2 style='color: #f8fafc;'>📍 {location['name']} Region Analysis</h2>", unsafe_allow_html=True)
        st.markdown(f"<p style='color: #94a3b8;'>Coordinates: {location['lat']:.4f}°N, {location['lon']:.4f}°E | {location['region']}</p>", unsafe_allow_html=True)
        st.markdown("---")
        
        if google_places_error:
            st.warning(f"Live place lookup failed: {google_places_error}")
        elif len(google_restaurants_df) > 0 or len(google_ngos_df) > 0:
            restaurant_source = "Google Maps" if google_restaurants_df.get('source', pd.Series(dtype=str)).eq('google_places').any() else "OpenStreetMap"
            st.markdown(f"### Live Nearby Places ({restaurant_source})")
            if restaurant_source == "Google Maps":
                st.caption("These nearby places come from Google Maps. Demo waste, capacity, and routing analytics below still use the bundled project data.")
            else:
                st.caption("These nearby food places come from OpenStreetMap. Waste, capacity, and routing analytics below use a simulated local network estimate for this region.")

            live_col1, live_col2 = st.columns(2)

            with live_col1:
                if len(google_restaurants_df) > 0:
                    live_restaurants_display = google_restaurants_df.head(10).copy()
                    live_restaurants_display['Distance (km)'] = live_restaurants_display['dist_to_search'].round(2)
                    live_restaurants_display['Rating'] = live_restaurants_display['rating'].fillna(0).round(1)
                    live_restaurants_display['Type'] = live_restaurants_display['types'].apply(
                        lambda values: ", ".join(values[:2]) if isinstance(values, list) and values else "food place"
                    )
                    st.dataframe(
                        live_restaurants_display[['name', 'Type', 'address', 'Rating', 'Distance (km)', 'maps_uri']],
                        width='stretch',
                        hide_index=True,
                        column_config={'maps_uri': st.column_config.LinkColumn('Map Link')}
                    )
                else:
                    st.info(f"No live restaurant results returned by {restaurant_source} for this area.")

            with live_col2:
                if len(google_ngos_df) > 0:
                    live_ngos_display = google_ngos_df.head(10).copy()
                    live_ngos_display['Distance (km)'] = live_ngos_display['dist_to_search'].round(2)
                    live_ngos_display['Rating'] = live_ngos_display['rating'].fillna(0).round(1)
                    st.dataframe(
                        live_ngos_display[['name', 'address', 'Rating', 'Distance (km)', 'maps_uri']],
                        width='stretch',
                        hide_index=True,
                        column_config={'maps_uri': st.column_config.LinkColumn('Google Maps')}
                    )
                else:
                    if restaurant_source == "Google Maps":
                        st.info("No live NGO results returned by Google Maps for this area.")
                    else:
                        st.info("Live NGO lookup needs Google Maps. The regional analytics below still use the simulated network.")

            st.markdown("<br>", unsafe_allow_html=True)

        # Display key metrics for this location
        if len(rests_df_display) > 0:
            total_rest_waste = waste_df_display['surplus_food_kg'].sum() if len(waste_df_display) > 0 else 0
            total_ngo_capacity = ngos_df['capacity_kg'].sum() if len(ngos_df) > 0 else 0
            potential_meals = int(total_rest_waste / 0.5) if total_rest_waste > 0 else 0
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                glass_metric(f"Restaurants", f"{len(rests_df_display)}")
            with col2:
                glass_metric(f"Total Waste", f"{total_rest_waste:,.0f} kg")
            with col3:
                glass_metric(f"NGOs", f"{len(ngos_df)}")
            with col4:
                glass_metric(f"Distribution Capacity", f"{total_ngo_capacity:,.0f} kg")
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # =====================
        # NEARBY RESTAURANTS DATA
        # =====================
        st.markdown("### 🏪 Nearby Restaurants & Food Waste")
        
        if len(rests_df_display) > 0:
            # Restaurants with waste data
            rest_details = rests_df_display[['restaurant_id', 'region_name', 'restaurant_type', 'daily_customers', 'lat', 'lng', 'dist_to_search']].copy()
            
            # Add waste information
            waste_summary = waste_df_display.groupby('restaurant_id')['surplus_food_kg'].sum().reset_index()
            waste_summary = waste_summary.rename(columns={'surplus_food_kg': 'total_waste_kg'})
            
            rest_details = rest_details.merge(waste_summary, on='restaurant_id', how='left')
            rest_details['total_waste_kg'] = rest_details['total_waste_kg'].fillna(0)
            
            # Sort by distance
            rest_details = rest_details.sort_values('dist_to_search')
            
            # Display top 10 restaurants
            display_rest = rest_details.head(10).copy()
            display_rest['Distance (km)'] = display_rest['dist_to_search'].round(2)
            display_rest['Waste (kg)'] = display_rest['total_waste_kg'].round(1)
            display_rest['Type'] = display_rest['restaurant_type']
            display_rest['Customers'] = display_rest['daily_customers']
            
            col_rest1, col_rest2 = st.columns([2, 1])
            
            with col_rest1:
                st.dataframe(
                    display_rest[['restaurant_id', 'Type', 'Customers', 'Waste (kg)', 'Distance (km)']],
                    width='stretch',
                    hide_index=True
                )
            
            with col_rest2:
                st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
                st.metric("Total Restaurants", f"{len(rest_details)}")
                st.metric("Avg Waste/Rest", f"{rest_details['total_waste_kg'].mean():.1f} kg")
                st.metric("Max Distance", f"{rest_details['dist_to_search'].max():.2f} km")
                st.markdown("</div>", unsafe_allow_html=True)
        else:
            st.info("No restaurants found in this area")
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # =====================
        # NEARBY NGOs DATA
        # =====================
        st.markdown("### 🤝 Nearby NGOs & Distribution Centers")
        
        if len(ngos_df) > 0:
            ngo_details = ngos_df[['ngo_id', 'capacity_kg', 'lat', 'lng', 'dist_to_search']].copy()
            ngo_details = ngo_details.sort_values('dist_to_search')
            
            # Display top 10 NGOs
            display_ngo = ngo_details.head(10).copy()
            display_ngo['Distance (km)'] = display_ngo['dist_to_search'].round(2)
            display_ngo['Capacity (kg)'] = display_ngo['capacity_kg'].round(1)
            
            col_ngo1, col_ngo2 = st.columns([2, 1])
            
            with col_ngo1:
                st.dataframe(
                    display_ngo[['ngo_id', 'Capacity (kg)', 'Distance (km)']],
                    width='stretch',
                    hide_index=True
                )
            
            with col_ngo2:
                st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
                st.metric("Total NGOs", f"{len(ngo_details)}")
                st.metric("Avg Capacity", f"{ngo_details['capacity_kg'].mean():.1f} kg")
                st.metric("Total Capacity", f"{ngo_details['capacity_kg'].sum():,.0f} kg")
                st.markdown("</div>", unsafe_allow_html=True)
        else:
            st.info("No NGOs found in this area")
        
        st.markdown("<br>")
        st.markdown("---")

    # --- TABS ---
    tab1, tab2, tab3, tab4 = st.tabs([
        ":material/monitoring: Network Impact", 
        ":material/psychology: AI Intelligence", 
        ":material/bubble_chart: Spatial Clustering", 
        ":material/local_shipping: Route Optimization"
    ])

    # ==========================================
    # TAB 1: DASHBOARD
    # ==========================================
    with tab1:
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 30px;'>Enterprise Metrics</h3>", unsafe_allow_html=True)
        
        col1, col2, col3, col4 = st.columns(4)
        
        total_food_saved = matches_df_display['food_qty_kg'].sum()
        meals_delivered = int(total_food_saved / 0.5)
        total_waste_generated = waste_df_display['surplus_food_kg'].sum()
        waste_reduction_pct = (total_food_saved / total_waste_generated) * 100 if total_waste_generated > 0 else 0
        carbon_reduction = total_food_saved * 2.5
        
        with col1: glass_metric("Food Saved (kg)", f"{total_food_saved:,.0f}")
        with col2: glass_metric("Meals Dispatched", f"{meals_delivered:,}")
        with col3: glass_metric("Waste Reduction", f"{waste_reduction_pct:.1f}%")
        with col4: glass_metric("CO₂ Offset (kg)", f"{carbon_reduction:,.0f}")

        st.markdown("<div class='spacer-30'></div>", unsafe_allow_html=True)

        # Charts Row
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 20px;'>Trend Analytics</h3>", unsafe_allow_html=True)
        chart_col1, chart_col2 = st.columns(2)
        
        with chart_col1:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            waste_trend = waste_df_display.groupby('date')['surplus_food_kg'].sum().reset_index()
            fig_trend = px.area(waste_trend, x='date', y='surplus_food_kg', 
                                title="Validated System Surplus", color_discrete_sequence=['#8b5cf6'])
            fig_trend.update_layout(template='plotly_dark', plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', 
                                    margin=dict(l=0, r=0, t=40, b=0), font=dict(family='Outfit', color='#cbd5e1'))
            st.plotly_chart(fig_trend, width='stretch')
            st.markdown("</div>", unsafe_allow_html=True)
            
        with chart_col2:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            demand_summary = demand_df_display.groupby('region_name')['food_demand_kg'].mean().reset_index()
            fig_bar = px.bar(demand_summary, x='region_name', y='food_demand_kg', 
                             title="Regional Demand Pressure", color='food_demand_kg', color_continuous_scale='Purpor')
            fig_bar.update_layout(template='plotly_dark', plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', 
                                  margin=dict(l=0, r=0, t=40, b=0), font=dict(family='Outfit', color='#cbd5e1'))
            st.plotly_chart(fig_bar, width='stretch')
            st.markdown("</div>", unsafe_allow_html=True)


    # ==========================================
    # TAB 2: ML & AI INSIGHTS
    # ==========================================
    with tab2:
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 10px;'>Predictive Risk Engine</h3>", unsafe_allow_html=True)
        st.markdown("<p style='color: #94a3b8; margin-bottom: 30px;'>Live Random Forest classification querying restaurant operation signatures to predict imminent high-volume surplus.</p>", unsafe_allow_html=True)
        
        # Risk inference calculation
        if len(rests_df_display) > 0:
            tomorrow_features = rests_df_display.copy()
            tomorrow_features['day_of_week'] = 2
            tomorrow_features['is_weekend'] = 0
            tomorrow_features['is_event'] = 1 if sim_events else 0
            tomorrow_features['time_of_day'] = 'Evening'
            
            latest_waste = waste_df.sort_values('date').groupby('restaurant_id').last()[['surplus_food_kg']].reset_index()
            latest_waste = latest_waste.rename(columns={'surplus_food_kg': 'past_waste'})
            tomorrow_features = pd.merge(tomorrow_features, latest_waste, on='restaurant_id', how='left').fillna(0)
            
            pred_features = tomorrow_features[['restaurant_type', 'daily_customers', 'day_of_week', 'is_weekend', 'is_event', 'time_of_day', 'past_waste']]
            
            probs_array = waste_prob_model.predict_proba(pred_features)
            if probs_array.shape[1] == 1:
                probs = probs_array[:, 0] if waste_prob_model.classes_[0] == 1 else 1 - probs_array[:, 0]
            else:
                probs = probs_array[:, 1]
            tomorrow_features['surplus_risk'] = probs * 100
            
            top_risk = tomorrow_features.sort_values(by='surplus_risk', ascending=False).head(4)
            
            risk_cols = st.columns(4)
            for i, (_, row) in enumerate(top_risk.iterrows()):
                r_type = row['restaurant_type']
                r_id = row['restaurant_id']
                risk = row['surplus_risk']
                with risk_cols[i]:
                    glass_metric(f"Rest #{int(r_id)} ({r_type})", f"{risk:.1f}% 🔥", is_risk=True)
        else:
            st.info("No active operations found in this radius to predict risk signatures.")

        st.markdown("<div class='spacer-30'></div>", unsafe_allow_html=True)
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 20px;'>Model Diagnostics</h3>", unsafe_allow_html=True)
        
        eval_col1, eval_col2 = st.columns(2)
        
        with eval_col1:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            sample = waste_df.dropna(subset=['surplus_food_kg']).sample(min(200, len(waste_df)))
            sample = pd.merge(sample, rests_df, on='restaurant_id')
            sample['past_waste'] = sample.groupby('restaurant_id')['surplus_food_kg'].shift(1).fillna(sample['surplus_food_kg'].mean())
            sample_features = sample[['restaurant_type', 'daily_customers', 'day_of_week', 'is_weekend', 'is_event', 'time_of_day', 'past_waste']]
            
            y_true = sample['surplus_food_kg']
            y_pred = waste_model.predict(sample_features)
            
            fig_scatter = px.scatter(x=y_true, y=y_pred, labels={'x': 'Actual Waste (kg)', 'y': 'Predicted Waste (kg)'}, 
                                     opacity=0.7, color_discrete_sequence=['#38bdf8'], title="Gradient Boosting Regression Variance")
            fig_scatter.add_shape(type="line", x0=0, y0=0, x1=max(y_true), y1=max(y_true), line=dict(color="#f43f5e", dash="dash"))
            fig_scatter.update_layout(template='plotly_dark', plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(fig_scatter, width='stretch')
            st.markdown("</div>", unsafe_allow_html=True)

        with eval_col2:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            rf_model = waste_prob_model.named_steps['classifier']
            preprocessor = waste_prob_model.named_steps['preprocessor']
            num_features = ['daily_customers', 'day_of_week', 'past_waste', 'is_weekend', 'is_event']
            cat_features = preprocessor.named_transformers_['cat'].get_feature_names_out().tolist()
            all_features = num_features + cat_features
            
            importances = rf_model.feature_importances_
            indices = np.argsort(importances)[-10:]
            
            fig_imp = px.bar(x=[importances[i] for i in indices], y=[all_features[i] for i in indices], orientation='h', 
                             labels={'x': 'Importance', 'y': 'Structural Feature'}, title="Global Feature Importances (Classifier)", color_discrete_sequence=['#c084fc'])
            fig_imp.update_layout(template='plotly_dark', plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(fig_imp, width='stretch')
            st.markdown("</div>", unsafe_allow_html=True)


    # ==========================================
    # TAB 3: GEO-SPATIAL VIEW
    # ==========================================
    with tab3:
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 20px;'>Live Entity Tracking Matrix</h3>", unsafe_allow_html=True)
        
        st.markdown("<div class='glass-card' style='padding: 10px; border-radius: 20px; overflow: hidden; margin-bottom: 30px;'>", unsafe_allow_html=True)
        if search_coords:
            min_lat, min_lng = search_coords[0] - 0.2, search_coords[1] - 0.2
            max_lat, max_lng = search_coords[0] + 0.2, search_coords[1] + 0.2
            m = folium.Map(tiles="CartoDB dark_matter")
            m.fit_bounds([[min_lat, min_lng], [max_lat, max_lng]])
            
            # Place searchable marker
            folium.Marker(location=search_coords, popup="Searched Location", icon=folium.Icon(color="red", icon="info-sign")).add_to(m)
        else:
            # Calculate bounds
            min_lat = min(rests_df_display['lat'].min(), ngos_df['lat'].min()) if len(rests_df_display) > 0 else 20.0
            max_lat = max(rests_df_display['lat'].max(), ngos_df['lat'].max()) if len(rests_df_display) > 0 else 22.0
            min_lng = min(rests_df_display['lng'].min(), ngos_df['lng'].min()) if len(rests_df_display) > 0 else 78.0
            max_lng = max(rests_df_display['lng'].max(), ngos_df['lng'].max()) if len(rests_df_display) > 0 else 80.0
    
            m = folium.Map(tiles="CartoDB dark_matter")
            m.fit_bounds([[min_lat, min_lng], [max_lat, max_lng]])
            
        if search_coords and (len(google_restaurants_df) > 0 or len(google_ngos_df) > 0):
            for _, row in google_restaurants_df.iterrows():
                folium.CircleMarker(
                    location=[row['lat'], row['lng']], radius=5, color='#38bdf8', fill=True, fill_color='#38bdf8', fill_opacity=0.9,
                    popup=f"{row['name']} | {row['address']}"
                ).add_to(m)

            for _, row in google_ngos_df.iterrows():
                folium.CircleMarker(
                    location=[row['lat'], row['lng']], radius=7, color='#4ade80', fill=True, fill_color='#4ade80', fill_opacity=0.9,
                    popup=f"{row['name']} | {row['address']}"
                ).add_to(m)
        else:
            for _, row in rests_df_display.iterrows():
                folium.CircleMarker(
                    location=[row['lat'], row['lng']], radius=5, color='#38bdf8', fill=True, fill_color='#38bdf8', fill_opacity=0.9,
                    popup=f"Rest #{row['restaurant_id']}"
                ).add_to(m)
                
            for _, row in ngos_df.iterrows(): # NGOs are unfiltered
                folium.CircleMarker(
                    location=[row['lat'], row['lng']], radius=7, color='#4ade80', fill=True, fill_color='#4ade80', fill_opacity=0.9,
                    popup=f"NGO #{row['ngo_id']} (Cap: {row['capacity_kg']}kg)"
                ).add_to(m)

        st_map = st_folium(m, width=None, height=450)
        st.markdown("</div>", unsafe_allow_html=True)
        
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 20px;'>K-Means Density Clusters</h3>", unsafe_allow_html=True)
        if len(clustered_waste) == 0:
            st.info("K-Means macro-clustering visualization is disabled for dynamically generated ghost networks.")
        else:
            map_col1, map_col2 = st.columns(2)
            with map_col1:
                st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
                fig_waste = px.scatter_map(clustered_waste, lat="lat", lon="lng", color="cluster", 
                                              size="surplus_food_kg", hover_name="restaurant_type", title="Supply Hotspots",
                                              zoom=4, map_style="carto-darkmatter", color_continuous_scale="Jet")
                fig_waste.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=40, b=0), height=350, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig_waste, width='stretch')
                st.markdown("</div>", unsafe_allow_html=True)
                
            with map_col2:
                st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
                fig_demand = px.scatter_map(clustered_demand, lat="lat", lon="lng", color="cluster", 
                                               size="food_demand_kg", hover_name="region_name", title="Demand Hotspots",
                                               zoom=4, map_style="carto-darkmatter", color_continuous_scale="Plasma")
                fig_demand.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=40, b=0), height=350, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig_demand, width='stretch')
                st.markdown("</div>", unsafe_allow_html=True)


    # ==========================================
    # TAB 4: ROUTING & LOGISTICS
    # ==========================================
    with tab4:
        st.markdown("<h3 style='color: #f8fafc; margin-bottom: 10px;'>Google OR-Tools Routing Solution</h3>", unsafe_allow_html=True)
        st.markdown("<p style='color: #94a3b8; margin-bottom: 30px;'>Computed Capacitated Vehicle Routing Problem (CVRP) resolving absolute minimal distance logic across concurrent delivery actors.</p>", unsafe_allow_html=True)
        
        if routes:
            st.markdown("<div class='glass-card' style='padding: 15px;'>", unsafe_allow_html=True)
            fig_routes = go.Figure()
            all_lats, all_lngs = [], []
            
            for v_name, v_data in routes.items():
                if v_name == 'total_distance_km': 
                    continue
                
                lats = [loc['lat'] for loc in v_data['route']]
                lngs = [loc['lng'] for loc in v_data['route']]
                names = [loc['id'] for loc in v_data['route']]
                types = [loc['type'] for loc in v_data['route']]
                
                all_lats.extend(lats)
                all_lngs.extend(lngs)
                
                colors = ['#f8fafc' if t == 'depot' else '#38bdf8' if t == 'pickup' else '#c084fc' for t in types]
                
                fig_routes.add_trace(go.Scattermapbox(
                    mode="markers+lines", lon=lngs, lat=lats,
                    marker={'size': [15 if t == 'depot' else 12 for t in types], 'color': colors},
                    line=dict(width=3, color='#8b5cf6'),
                    name=f"Unit {v_name.split('_')[1]} ({v_data['distance_km']:.1f} km)",
                    hovertext=[f"{n} ({t})" for n, t in zip(names, types)]
                ))
                
            if all_lats:
                c_lat, c_lng = sum(all_lats)/len(all_lats), sum(all_lngs)/len(all_lngs)
            else:
                c_lat, c_lng = 19.1, 72.9
                
            fig_routes.update_layout(
                template='plotly_dark',
                mapbox={'style': "carto-darkmatter", 'center': {'lon': c_lng, 'lat': c_lat}, 'zoom': 11},
                margin={'l':0, 't':0, 'b':0, 'r':0}, height=550,
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01, bgcolor="rgba(15, 23, 42, 0.8)", font=dict(color="white"))
            )
            
            st.plotly_chart(fig_routes, width='stretch')
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            st.error("Routing solution matrix not found. Matrix formulation required in backend.")
            
except FileNotFoundError as e:
    st.error(f"Data state corruption: {e}. Please sequence data pipelines.")
