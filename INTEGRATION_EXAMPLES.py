"""
Location Search Integration Examples
Demonstrates how to use the LocationSearchManager in your Streamlit app
"""

import streamlit as st
from src.dashboard.location_search import (
    LocationSearchManager,
    get_location_manager,
    render_location_search_sidebar,
    validate_coordinates,
    get_location_name_from_coords
)


# ============================================
# EXAMPLE 1: Basic Location Search in Sidebar
# ============================================
def example_basic_sidebar_search():
    """
    Simple location search in sidebar.
    Copy-paste this code into your Streamlit app.
    """
    with st.sidebar:
        st.markdown("### 🔍 Location Search")
        
        location_manager = get_location_manager()
        
        # Search input
        search_query = st.text_input(
            "Type a city name",
            placeholder="e.g., Chennai, Mumbai..."
        )
        
        if search_query:
            # Fetch suggestions
            suggestions = location_manager.search_locations(search_query)
            
            if suggestions:
                # Display suggestions
                for i, location in enumerate(suggestions[:5], 1):
                    suggestion = location_manager.format_suggestion(location)
                    if st.button(
                        f"{i}. {suggestion['name']} ({suggestion['region']})",
                        key=f"location_{i}"
                    ):
                        # Handle selection
                        st.session_state.selected_location = suggestion
                        st.rerun()
            else:
                st.warning("No Indian cities found")
        
        # Show selected location
        if 'selected_location' in st.session_state:
            loc = st.session_state.selected_location
            st.success(f"Selected: {loc['name']}")


# ============================================
# EXAMPLE 2: Using LocationSearchManager Directly
# ============================================
def example_direct_usage():
    """
    Direct usage of LocationSearchManager without Streamlit
    """
    # Initialize manager
    manager = LocationSearchManager()
    
    # Search for locations
    results = manager.search_locations("Chennai")
    
    # Process results
    for location in results:
        formatted = manager.format_suggestion(location)
        print(f"City: {formatted['name']}")
        print(f"Region: {formatted['region']}")
        print(f"Coordinates: {formatted['lat']}, {formatted['lon']}")
        print(f"Full Name: {formatted['full_name']}")
        print("---")


# ============================================
# EXAMPLE 3: Get Coordinates for a City
# ============================================
def example_get_coordinates():
    """
    Get latitude and longitude for a city
    """
    manager = get_location_manager()
    
    # Method 1: Get coordinates directly
    coords = manager.get_coordinates("Mumbai")
    if coords:
        lat, lng = coords
        print(f"Mumbai: {lat:.4f}°N, {lng:.4f}°E")
    
    # Method 2: Validate coordinates
    is_valid = validate_coordinates(lat, lng)
    print(f"Valid India coordinates: {is_valid}")


# ============================================
# EXAMPLE 4: Reverse Geocoding
# ============================================
def example_reverse_geocoding():
    """
    Get city name from coordinates
    """
    lat, lng = 13.0827, 80.2707  # Chennai
    
    city_name = get_location_name_from_coords(lat, lng)
    print(f"Location at {lat}, {lng}: {city_name}")


# ============================================
# EXAMPLE 5: Advanced Search with Caching
# ============================================
def example_advanced_search():
    """
    Search with caching benefits
    """
    manager = get_location_manager()
    
    # First search (API call, takes 200-500ms)
    results1 = manager.search_locations("Delhi")
    
    # Same search repeated (cache hit, returns instantly)
    results2 = manager.search_locations("Delhi")
    
    # Both return identical results, but second is much faster
    assert results1 == results2
    print("Both searches return same results (second from cache)")


# ============================================
# EXAMPLE 6: Error Handling
# ============================================
def example_error_handling():
    """
    Proper error handling for edge cases
    """
    manager = get_location_manager()
    
    # Empty query
    results = manager.search_locations("")
    print(f"Empty query: {len(results)} results")  # Returns 0
    
    # Too short query (< 2 characters)
    results = manager.search_locations("C")
    print(f"Single character: {len(results)} results")  # Returns 0
    
    # Invalid/nonexistent location
    results = manager.search_locations("ZZZZZZZZZZZZ")
    print(f"Invalid location: {len(results)} results")  # Returns 0
    
    # Valid search
    results = manager.search_locations("Bangalore")
    print(f"Valid city: {len(results)} results")  # Returns suggestions


# ============================================
# EXAMPLE 7: Full Streamlit Integration
# ============================================
def example_full_streamlit_app():
    """
    Complete Streamlit app with location search
    This is how the main app.py uses the feature
    """
    st.title("Food Waste Redistribution Dashboard")
    
    # Get location manager (cached)
    location_manager = get_location_manager()
    
    with st.sidebar:
        st.markdown("### 🔍 Location Search")
        
        # Search input
        search_query = st.text_input(
            "Type a city name",
            key="location_search_input",
            placeholder="e.g., Chennai, Mumbai, Delhi..."
        )
        
        search_coords = None
        selected_location = None
        
        # Fetch suggestions
        if search_query and len(search_query.strip()) >= location_manager.MIN_QUERY_LENGTH:
            with st.spinner("🔍 Searching for Indian cities..."):
                suggestions = location_manager.search_locations(search_query.strip())
            
            if suggestions:
                st.markdown("**Top Suggestions:**")
                
                # Display suggestions
                for i, location in enumerate(suggestions[:location_manager.MAX_SUGGESTIONS], 1):
                    suggestion = location_manager.format_suggestion(location)
                    
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        if st.button(
                            f"📍 {suggestion['name']} • {suggestion['region']}",
                            key=f"loc_suggest_{i}",
                            use_container_width=True
                        ):
                            st.session_state.selected_location = suggestion
                            st.rerun()
                    
                    with col2:
                        st.caption(f"Lat: {suggestion['lat']:.2f}°\nLng: {suggestion['lon']:.2f}°")
            else:
                st.warning("❌ No Indian cities found. Try a different spelling.")
        
        # Display selected location
        if 'selected_location' in st.session_state:
            location = st.session_state.selected_location
            
            st.success(
                f"✓ **Selected Location**: {location['name']}\n\n"
                f"📍 **Coordinates**: `{location['lat']:.6f}°N, {location['lon']:.6f}°E`"
            )
            
            search_coords = (location['lat'], location['lon'])
            selected_location = location
            
            # Clear selection button
            if st.button("🔄 Clear Selection", use_container_width=True):
                del st.session_state.selected_location
                st.rerun()
    
    # Main content (use search_coords for filtering/simulation)
    if search_coords:
        st.write(f"Showing data for: **{selected_location['name']}** ({search_coords[0]:.2f}°N, {search_coords[1]:.2f}°E)")
        # ... rest of dashboard logic
    else:
        st.write("Select a location to see redistribution analysis")


# ============================================
# EXAMPLE 8: Configuration Customization
# ============================================
def example_configuration():
    """
    How to customize the LocationSearchManager
    """
    # Create custom manager with different settings
    manager = LocationSearchManager()
    
    # Change settings before using
    manager.MAX_SUGGESTIONS = 10  # Show 10 instead of 5
    manager.MIN_QUERY_LENGTH = 1  # Allow single character
    
    # Now searches will use these settings
    results = manager.search_locations("C")  # Now works with single char
    print(f"Found {len(results)} cities starting with 'C'")


# ============================================
# EXAMPLE 9: Integration with Map Display
# ============================================
def example_map_integration():
    """
    How to integrate location search with a map display
    """
    import folium
    from streamlit_folium import st_folium
    
    st.title("Location Search with Map")
    
    manager = get_location_manager()
    
    # Search
    location_query = st.text_input("Search for a location")
    
    if location_query:
        locations = manager.search_locations(location_query)
        
        if locations:
            # Select first result for map display
            selected = locations[0]
            lat = float(selected['lat'])
            lng = float(selected['lon'])
            
            # Create and display map
            m = folium.Map(location=[lat, lng], zoom_start=12)
            folium.Marker(
                [lat, lng],
                popup=selected['display_name'],
                icon=folium.Icon(color='blue', icon='info-sign')
            ).add_to(m)
            
            st_folium(m, width=700, height=500)
            
            # Display coordinates
            st.info(f"**Coordinates**: {lat:.6f}°N, {lng:.6f}°E")


# ============================================
# EXAMPLE 10: Batch Processing Multiple Locations
# ============================================
def example_batch_processing():
    """
    Search for multiple cities and compare
    """
    manager = get_location_manager()
    
    cities = ["Chennai", "Mumbai", "Delhi", "Bangalore", "Hyderabad"]
    locations_data = []
    
    for city in cities:
        results = manager.search_locations(city)
        if results:
            suggestion = manager.format_suggestion(results[0])
            locations_data.append({
                'city': suggestion['name'],
                'lat': suggestion['lat'],
                'lng': suggestion['lon'],
                'region': suggestion['region']
            })
    
    # Now you have structured data for all cities
    for loc in locations_data:
        print(f"{loc['city']}: {loc['lat']:.2f}°N, {loc['lng']:.2f}°E ({loc['region']})")


# ============================================
# RUN EXAMPLES
# ============================================
if __name__ == "__main__":
    """
    Run different examples by uncommenting below
    """
    
    # Example 2: Direct usage (no Streamlit required)
    # example_direct_usage()
    
    # Example 3: Get coordinates
    # example_get_coordinates()
    
    # Example 4: Reverse geocoding
    # example_reverse_geocoding()
    
    # Example 5: Caching benefits
    # example_advanced_search()
    
    # Example 6: Error handling
    # example_error_handling()
    
    # Example 10: Batch processing
    # example_batch_processing()
    
    # For Streamlit examples, run with:
    # streamlit run this_file.py
    
    # Example 7: Full Streamlit app
    example_full_streamlit_app()


# ============================================
# USAGE IN YOUR APP.PY
# ============================================
"""
In your src/dashboard/app.py:

# Import at top
from src.dashboard.location_search import get_location_manager

# In your sidebar section
with st.sidebar:
    location_manager = get_location_manager()
    
    search_query = st.text_input("Search for a city")
    
    if search_query:
        suggestions = location_manager.search_locations(search_query)
        # ... display suggestions
    
    if 'selected_location' in st.session_state:
        location = st.session_state.selected_location
        search_coords = (location['lat'], location['lon'])
        # ... use search_coords for filtering/map updates

# Use search_coords in your main logic
if search_coords:
    # Filter data by coordinates
    # Update map
    # Run simulation
    pass
"""
