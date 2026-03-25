# Location Search Feature - Documentation

## Overview

The enhanced **Location Search Feature** provides real-time autocomplete suggestions for Indian cities using OpenStreetMap Nominatim, while nearby restaurant and NGO data can be fetched from **Google Maps Platform** when `GOOGLE_MAPS_API_KEY` is configured. This feature integrates seamlessly with the EcoRoute AI dashboard, allowing users to:

- Search for Indian cities with autocomplete suggestions
- View up to 5 matching city suggestions
- Click to select a city and automatically center the map
- Display precise latitude and longitude coordinates
- Run redistribution simulations for specific regions

---

## Features

### ✨ Key Features

1. **Autocomplete Suggestions**
   - Real-time suggestions as you type
   - Displays up to 5 Indian cities matching your input
   - Shows city name and region information
   - Geographic coordinates displayed for each suggestion

2. **Debouncing (300ms)**
   - Reduces API calls while typing
   - Optimal performance with minimal network requests
   - Smooth user experience without lag

3. **India-Only Results**
   - Uses `countrycodes=in` parameter to restrict to Indian locations
   - Ensures all results are verified Indian cities
   - Prevents confusing results from other countries

4. **Interactive Map**
   - Leaflet-based map visualization
   - Automatically centers on selected location
   - Custom markers with location information
   - Dark theme matching the dashboard design

5. **Location Persistence**
   - Selected location preserved in Streamlit session state
   - Selected location info displayed with full details
   - Easy clearing of selection

---

## Installation & Setup

### 1. File Structure

The location search feature consists of:

```
src/dashboard/
├── app.py                    # Main Streamlit app (UPDATED)
├── location_search.py        # Location search manager (NEW)
├── location_search.html      # Standalone HTML component (NEW)
```

### 2. Dependencies

The feature uses the following libraries:

```python
# Already in requirements.txt:
- streamlit
- folium
- requests
- pandas

# External APIs:
- OpenStreetMap Nominatim API for city search
- Google Maps Platform: Places API (New) and Geocoding API for nearby restaurants, NGOs, and reverse geocoding
```

### 3. Installation Steps

1. **Place files in correct directory:**
   ```bash
   # Files are already placed if you followed the creation steps
   c:\Users\gupta\Smart_Food_Distribution\src\dashboard\location_search.html
   c:\Users\gupta\Smart_Food_Distribution\src\dashboard\location_search.py
   ```

2. **Add your Google Maps API key**
   - Open [`.env`](c:/Users/gupta/Smart_Food_Distribution/.env)
   - Replace:
   ```env
   GOOGLE_MAPS_API_KEY=your_google_maps_api_key_here
   ```
   - With your real key:
   ```env
   GOOGLE_MAPS_API_KEY=AIza...
   ```

3. **Enable these Google Cloud APIs for the same key/project**
   - Places API (New)
   - Geocoding API

4. **Make sure billing is enabled in Google Cloud**
   - Google Maps Platform requests will fail without billing on most projects.

5. **Restart the Streamlit app:**
   ```bash
   streamlit run src/dashboard/app.py
   ```

---

## Usage Guide

### Basic Usage

#### 1. **Search for a City**
   - Open the dashboard in the Control Panel (left sidebar)
   - Type a city name in the search box (e.g., "Chennai", "Mumbai", "Delhi")
   - Wait for autocomplete suggestions to appear (300ms delay after typing stops)

#### 2. **View Suggestions**
   The system displays up to 5 matching Indian cities with:
   - 📍 City name
   - Region/State information
   - Latitude and Longitude coordinates

#### 3. **Select a City**
   - Click on any suggestion to select it
   - The search box is automatically filled with the city name
   - The map centers on that location
   - Location information is displayed below the search box
   - The redistribution simulation runs for that region

#### 4. **Clear Selection**
   - Click the "🔄 Clear Selection" button to reset
   - The map returns to default India view
   - Search box is cleared

### Examples

#### Example 1: Search for "Ch"
```
User types: "Ch"
↓
Suggestions appear:
- 📍 Chennai (Tamil Nadu)
- 📍 Chandigarh (Chandigarh Union Territory)
- 📍 Chapra (Bihar)
- 📍 Chittoor (Andhra Pradesh)
- 📍 Chail (Himachal Pradesh)

User clicks: "Chennai (Tamil Nadu)"
↓
Map centers on Chennai (13.0827°N, 80.2707°E)
Simulation runs for Chennai region
```

#### Example 2: Search for "Mumbai"
```
User types: "Mumbai"
↓
Suggestion appears:
- 📍 Mumbai (Maharashtra)

User clicks: "Mumbai (Maharashtra)"
↓
Map centers on Mumbai (19.0760°N, 72.8777°E)
Restaurants and NGOs nearby are highlighted
```

---

## Technical Details

### API Integration

#### Google Maps APIs Used
```
Nearby Search (New):
https://places.googleapis.com/v1/places:searchNearby

Text Search (New):
https://places.googleapis.com/v1/places:searchText

Geocoding API:
https://maps.googleapis.com/maps/api/geocode/json
```

#### Fallback Nominatim API Endpoint
```
https://nominatim.openstreetmap.org/search?format=json&q=<city>&countrycodes=in&limit=5&accept-language=en
```

#### Parameters
| Parameter | Value | Purpose |
|-----------|-------|---------|
| `address` | Searched coordinates or place text | Geocoding lookup |
| `includedTypes` | `["restaurant"]` | Nearby restaurant search |
| `textQuery` | `NGO in <city>` | NGO text search |
| `X-Goog-FieldMask` | specific fields | Required by Places API (New) |

### Debouncing Implementation

```python
# 300ms debounce delay
config.debounceDelay = 300

# Debounced search function prevents multiple API calls
debouncedSearch = debounce((query) => {
    fetchLocationSuggestions(query);
}, 300);
```

### Caching Strategy

- **Browser Cache**: Suggestions cached for 1 hour
- **Rate Limiting**: 1 request per second (Nominatim requirement)
- **Session State**: Selected location persists during session

---

## Code Structure

### Python Module: `location_search.py`

#### **LocationSearchManager Class**

**Methods:**
- `search_locations(query: str) -> List[Dict]`
  - Searches for locations using OpenStreetMap Nominatim
  - Returns list of suggestions with lat, lon, display_name
  
- `get_coordinates(location_name: str) -> Tuple[float, float]`
  - Returns (latitude, longitude) for a location
  
- `format_suggestion(location: Dict) -> Dict`
  - Formats API response for display
  
- `validate_coordinates(lat, lng) -> bool`
  - Validates if coordinates are within India

**Configuration:**
```python
NOMINATIM_API = "https://nominatim.openstreetmap.org/search"
MAX_SUGGESTIONS = 5
MIN_QUERY_LENGTH = 2
DEBOUNCE_DELAY = 0.3  # seconds
CACHE_TTL = 3600  # 1 hour
```

#### **Utility Functions**

- `get_location_manager()` - Get cached manager instance
- `render_location_search_sidebar()` - Render search UI
- `validate_coordinates()` - Validate location bounds
- `get_location_name_from_coords()` - Reverse geocoding

### JavaScript Implementation: `location_search.html`

#### **Key Functions**

- `fetchLocationSuggestions(query)`
  - Fetches city suggestions from Nominatim
  - Shows loading state
  
- `renderSuggestions(suggestions)`
  - Renders dropdown with up to 5 suggestions
  
- `selectLocation(location, displayName)`
  - Handles suggestion click
  - Updates map and state
  
- `centerMapOnLocation(lat, lng, name)`
  - Centers map on selected location
  
- `placeSearchMarker(lat, lng, name)`
  - Places marker on map

#### **Debounce Implementation**
```javascript
const debouncedSearch = debounce((query) => {
    state.searchQuery = query;
    if (query.length >= config.minQueryLength) {
        fetchLocationSuggestions(query);
    }
}, config.debounceDelay); // 300ms
```

---

## Integration with Dashboard

### How It Works in Streamlit

1. **Location Search Manager** initializes with `@st.cache_resource`
2. **User types** in the search input
3. **Debounce timer** waits 300ms for input to stop
4. **API call** fetches city suggestions from Nominatim
5. **Suggestions displayed** as clickable buttons
6. **User clicks** on a suggestion
7. **Session state** updated with selected location
8. **Page reruns** with new `search_coords`
9. **Map centers** on the selected coordinates
10. **Simulation runs** for the new region

### Session State Management

```python
# Session state keys used:
st.session_state.location_search_input  # Search input text
st.session_state.selected_location      # Selected location dict
{
    'name': str,
    'lat': float,
    'lon': float,
    'region': str,
    'full_name': str
}
```

---

## Configuration & Customization

### Modify Debounce Delay

Edit `location_search.py`:
```python
DEBOUNCE_DELAY = 500  # Change from 300ms to 500ms
```

Or in `location_search.html`:
```javascript
const config = {
    debounceDelay: 500,  // Increase delay
    // ...
};
```

### Adjust Maximum Suggestions

Edit `location_search.py`:
```python
MAX_SUGGESTIONS = 10  # Show up to 10 suggestions
```

Or in `location_search.html`:
```javascript
const config = {
    maxSuggestions: 10,
    // ...
};
```

### Change Search Radius

Modify the filter logic in `app.py`:
```python
# Current: 50km radius
rests_df_display = rests_df_display[rests_df_display['dist_to_search'] < 50]

# Change to 100km
rests_df_display = rests_df_display[rests_df_display['dist_to_search'] < 100]
```

---

## Supported Cities

The feature works with **any city, town, or village in India**, including:

### Major Cities
- Chennai, Mumbai, Delhi, Bangalore, Hyderabad
- Kolkata, Pune, Ahmedabad, Jaipur, Lucknow
- Chandigarh, Indore, Bhopal, Patna, Surat

### Smaller Cities & Towns
- Chapra, Chittoor, Chail, Chirala
- Dehradun, Daman, Diu, Dharamshala
- Mathura, Meerut, Muzaffarpur

### Search Examples

| Input | Potential Results |
|-------|------------------|
| "ch" | Chennai, Chandigarh, Chapra, Chittoor |
| "delhi" | Delhi, New Delhi |
| "ban" | Bangalore, Banaras, Banswara |
| "mum" | Mumbai, Mumba |
| "hyd" | Hyderabad |

---

## Error Handling

### Error Messages

1. **"No Indian cities found"**
   - Try a different spelling
   - Use more characters
   - Ensure the city exists in India

2. **"Location search timed out"**
   - Check internet connection
   - Google Maps or Nominatim may be slow
   - Try again in a few seconds

3. **"Network error"**
   - Check internet connectivity
   - Firewall may be blocking API
   - Confirm your Google Maps key and enabled APIs are correct

### Rate Limiting

- Google Maps nearby place requests are cached for 1 hour
- Nominatim city-search requests are rate-limited to 1 request per second
- Built-in caching prevents duplicate requests

---

## Performance Optimization

### Debouncing Benefits
```
Without debounce (100 keystrokes):
- 100 API calls
- High network usage
- Potential rate limiting

With 300ms debounce:
- ~5-10 API calls
- Minimal network usage
- No rate limiting issues
```

### Caching Benefits
- 1-hour TTL cache
- Repeated searches reuse cached results
- No redundant API calls

---

## Browser Compatibility

| Browser | Support | Notes |
|---------|---------|-------|
| Chrome | ✅ | Fully supported |
| Firefox | ✅ | Fully supported |
| Safari | ✅ | Fully supported |
| Edge | ✅ | Fully supported |
| IE 11 | ⚠️ | Limited (no ES6) |

---

## API Rate Limits

**Google Maps Platform Requirements:**
- Billing must be enabled
- `Places API (New)` must be enabled
- `Geocoding API` must be enabled

**Fallback Nominatim Usage Policy:**
- **Rate**: 1 request per second
- **User-Agent**: Required (included as "EcoRouteAI/1.0")
- **Caching**: 1-hour TTL (built-in)
- **Commercial**: Allowed with proper attribution

### Current Attribution
```
© OpenStreetMap contributors, © Nominatim & CARTO
```

---

## Troubleshooting

### Problem: Suggestions Not Appearing

**Solution 1:** Check internet connection
```bash
# Test the city search API directly
curl "https://nominatim.openstreetmap.org/search?format=json&q=Chennai&countrycodes=in"
```

**Solution 2:** Verify Google Cloud setup for nearby Google Maps data
```python
# Enable:
# - Places API (New)
# - Geocoding API
# - Billing on the same project
```

**Solution 3:** Clear browser cache and refresh

### Problem: Map Not Centering

**Solution:**
1. Ensure location is selected (success message shows)
2. Check browser console for JS errors (F12)
3. Refresh the page and try again

### Problem: Slow Search Response

**Causes:**
- High internet latency
- Nominatim server overload
- Rate limiting (wait 1+ seconds)

**Solution:**
- Use more specific city names
- Increase debounce delay: `debounceDelay: 500`

---

## API Reference

### LocationSearchManager API

#### `search_locations(query: str) -> List[Dict]`
```python
manager = LocationSearchManager()
results = manager.search_locations("Chennai")

# Returns:
[
    {
        'lat': '13.0827',
        'lon': '80.2707',
        'display_name': 'Chennai, Tamil Nadu, India',
        ...
    }
]
```

#### `get_coordinates(location_name: str) -> Tuple[float, float]`
```python
lat, lng = manager.get_coordinates("Mumbai")
# Returns: (19.0760, 72.8777)
```

#### `format_suggestion(location: Dict) -> Dict`
```python
formatted = manager.format_suggestion(location)

# Returns:
{
    'name': 'Chennai',
    'region': 'Tamil Nadu',
    'lat': 13.0827,
    'lon': 80.2707,
    'full_name': 'Chennai, Tamil Nadu, India'
}
```

---

## Future Enhancements

### Planned Features
1. ✅ Autocomplete suggestions
2. ✅ Debouncing (300ms)
3. ✅ Max 5 suggestions
4. ✅ India-only filtering
5. 🔄 **Recent searches history**
6. 🔄 **Favorites/bookmarks**
7. 🔄 **Distance calculator**
8. 🔄 **Multiple location comparison**
9. 🔄 **Custom radius search**
10. 🔄 **Search by postal code**

---

## Support & Feedback

### Report Issues
- Check troubleshooting section above
- Verify the Google Maps API key is valid if nearby restaurants/NGOs are missing
- Test with different city names

### Customization Help
- Edit `config` object in `location_search.html` for JS settings
- Modify `LocationSearchManager` class for Python settings
- Update CSS in `location_search.html` for styling

---

## License & Attribution

### Open Source Components
- **Leaflet.js**: Copyright (c) 2010-2024, Leaflet contributors
- **OpenStreetMap**: © OpenStreetMap contributors
- **Nominatim**: Data © OpenStreetMap contributors, © ODbL license

### Usage Rights
- Free for commercial use with proper attribution
- Attribution already included in code
- See respective licenses for details

---

## Changelog

### Version 1.1.0 (2026-03-25)
- ✅ Google Maps nearby restaurants integration
- ✅ Google Maps NGO text search integration
- ✅ Google Geocoding retained for reverse lookup support
- ✅ City search kept on OpenStreetMap Nominatim

### Version 1.0.0 (2024-03-08)
- ✅ Initial release
- ✅ Autocomplete suggestions for Indian cities
- ✅ Nominatim API integration
- ✅ 300ms debouncing
- ✅ Max 5 suggestions
- ✅ Leaflet map integration
- ✅ Streamlit session state management
- ✅ Error handling & validation
- ✅ Caching (1-hour TTL)
- ✅ Rate limiting (1 req/sec)

---

## Summary

The **Location Search Feature** provides a seamless way to search for Indian cities and run redistribution simulations for specific regions. With autocomplete suggestions, debouncing, and interactive maps, it enhances the user experience of the EcoRoute AI dashboard.

**Key Capabilities:**
- 🔍 Real-time city search with autocomplete
- 📍 Map centering on selected location
- 🎯 Up to 5 suggestions with exact coordinates
- ⚡ Optimized with 300ms debouncing
- 🇮🇳 India-only location filtering
- 🗺️ Beautiful Leaflet map integration

For questions or custom implementations, refer to the code documentation in `location_search.py` and `location_search.html`.
