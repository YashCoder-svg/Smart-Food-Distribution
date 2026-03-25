"""
Location Search Utility Module
Supports OpenStreetMap Nominatim by default and Google Maps Platform when
`GOOGLE_MAPS_API_KEY` is configured.
"""

import os
import csv
import requests
import time
from typing import Optional, Tuple, List, Dict
import streamlit as st


PLACEHOLDER_GOOGLE_KEYS = {
    "",
    "your_google_maps_api_key_here",
    "your_api_key_here",
}


def _load_google_maps_api_key() -> str:
    """Load API key from Streamlit secrets, environment, or a local .env file."""
    try:
        secrets_key = st.secrets.get("GOOGLE_MAPS_API_KEY", "").strip()
        if secrets_key and secrets_key.lower() not in PLACEHOLDER_GOOGLE_KEYS:
            return secrets_key
    except Exception:
        pass

    env_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if env_key and env_key.lower() not in PLACEHOLDER_GOOGLE_KEYS:
        return env_key

    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    env_path = os.path.join(base_dir, ".env")
    if not os.path.exists(env_path):
        return ""

    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key.strip() != "GOOGLE_MAPS_API_KEY":
                    continue
                cleaned = value.strip().strip('"').strip("'")
                if cleaned.lower() in PLACEHOLDER_GOOGLE_KEYS:
                    return ""
                return cleaned
    except OSError:
        return ""

    return ""


def _load_local_city_index() -> List[Dict]:
    """Load bundled region cities for instant prefix suggestions."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    regions_path = os.path.join(base_dir, "data", "regions.csv")
    if not os.path.exists(regions_path):
        return []

    cities = []
    try:
        with open(regions_path, "r", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                region_name = row.get("region_name", "").strip()
                lat = row.get("lat", "").strip()
                lng = row.get("lng", "").strip()
                if not region_name or not lat or not lng:
                    continue
                cities.append(
                    {
                        "display_name": f"{region_name}, India",
                        "lat": lat,
                        "lon": lng,
                        "source": "local_regions",
                    }
                )
    except OSError:
        return []

    return cities


class LocationSearchManager:
    """Manages location search with caching and API rate limiting"""
    
    NOMINATIM_API = "https://nominatim.openstreetmap.org/search"
    OVERPASS_APIS = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter",
    ]
    NOMINATIM_HEADERS = {"User-Agent": "EcoRouteAI/1.0"}
    GOOGLE_GEOCODE_API = "https://maps.googleapis.com/maps/api/geocode/json"
    GOOGLE_PLACES_NEARBY_API = "https://places.googleapis.com/v1/places:searchNearby"
    GOOGLE_PLACES_TEXT_API = "https://places.googleapis.com/v1/places:searchText"
    DEBOUNCE_DELAY = 0.3  # seconds
    MAX_SUGGESTIONS = 5
    MIN_QUERY_LENGTH = 1
    CACHE_TTL = 3600  # 1 hour
    RATE_LIMIT_SECONDS = 0.25
    
    def __init__(self):
        """Initialize the location search manager"""
        self.last_request_time = 0
        self.request_cache = {}
        self.google_api_key = _load_google_maps_api_key()
        self.local_city_index = _load_local_city_index()

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_api_key)

    def _google_headers(self, field_mask: str) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.google_api_key,
            "X-Goog-FieldMask": field_mask,
        }

    def _extract_google_error(self, response: requests.Response, payload: Dict) -> str:
        error = payload.get("error", {})
        return error.get("message") or payload.get("status") or str(response.status_code)

    def _normalize_google_place(self, place: Dict, category: str) -> Dict:
        location = place.get("location", {})
        display_name = place.get("displayName", {})
        return {
            "place_id": place.get("id", ""),
            "name": display_name.get("text", "Unknown"),
            "address": place.get("formattedAddress", ""),
            "lat": float(location.get("latitude", 0.0)),
            "lng": float(location.get("longitude", 0.0)),
            "rating": place.get("rating"),
            "user_rating_count": place.get("userRatingCount"),
            "maps_uri": place.get("googleMapsUri", ""),
            "types": place.get("types", []),
            "category": category,
            "source": "google_places",
        }

    def _cache_lookup(self, cache_key: str) -> Optional[List[Dict]]:
        cached = self.request_cache.get(cache_key)
        if not cached:
            return None
        if time.time() - cached["timestamp"] >= self.CACHE_TTL:
            return None
        return cached["results"]

    def _cache_store(self, cache_key: str, results: List[Dict]) -> List[Dict]:
        self.request_cache[cache_key] = {
            "results": results,
            "timestamp": time.time(),
        }
        return results

    def _search_local_cities(self, query: str) -> List[Dict]:
        query_lower = query.lower()
        starts_with = []
        contains = []

        for city in self.local_city_index:
            display_name = city.get("display_name", "")
            city_name = display_name.split(",")[0].strip().lower()
            if city_name.startswith(query_lower):
                starts_with.append(city)
            elif query_lower in city_name:
                contains.append(city)

        return (starts_with + contains)[: self.MAX_SUGGESTIONS]

    def search_nearby_restaurants(
        self,
        lat: float,
        lng: float,
        radius_m: int = 5000,
        max_results: int = 20,
    ) -> List[Dict]:
        if not self.google_enabled:
            return self._search_nearby_restaurants_osm(lat, lng, radius_m=radius_m, max_results=max_results)
        cache_key = f"google_restaurants:{lat:.4f}:{lng:.4f}:{radius_m}:{max_results}"
        cached = self._cache_lookup(cache_key)
        if cached is not None:
            return cached

        body = {
            "includedTypes": ["restaurant"],
            "maxResultCount": max_results,
            "rankPreference": "DISTANCE",
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": lat, "longitude": lng},
                    "radius": float(radius_m),
                }
            },
        }
        field_mask = (
            "places.displayName,places.formattedAddress,places.location,"
            "places.rating,places.userRatingCount,places.googleMapsUri,"
            "places.types,places.id"
        )
        response = requests.post(
            self.GOOGLE_PLACES_NEARBY_API,
            json=body,
            headers=self._google_headers(field_mask),
            timeout=6,
        )
        payload = response.json()
        if response.status_code != 200:
            raise RuntimeError(
                f"Google Places Nearby Search error: {self._extract_google_error(response, payload)}"
            )

        return self._cache_store(cache_key, [
            self._normalize_google_place(place, "restaurant")
            for place in payload.get("places", [])
        ])

    def _search_nearby_restaurants_osm(
        self,
        lat: float,
        lng: float,
        radius_m: int = 5000,
        max_results: int = 20,
    ) -> List[Dict]:
        cache_key = f"osm_restaurants:{lat:.4f}:{lng:.4f}:{radius_m}:{max_results}"
        cached = self._cache_lookup(cache_key)
        if cached is not None:
            return cached
        radii = []
        for candidate in (radius_m, max(radius_m * 2, 10000), max(radius_m * 4, 20000), 30000):
            if candidate not in radii:
                radii.append(candidate)

        seen_place_ids = set()
        aggregated: List[Dict] = []

        for current_radius in radii:
            try:
                payload = self._query_overpass_food_places(lat, lng, current_radius)
            except Exception:
                continue

            for element in payload.get("elements", []):
                normalized = self._normalize_osm_place(element)
                if not normalized:
                    continue
                place_id = normalized["place_id"]
                if place_id in seen_place_ids:
                    continue
                seen_place_ids.add(place_id)
                aggregated.append(normalized)

            if len(aggregated) >= max_results:
                break

        return self._cache_store(cache_key, aggregated[:max_results])

    def _query_overpass_food_places(self, lat: float, lng: float, radius_m: int) -> Dict:
        query = f"""
        [out:json][timeout:25];
        (
          node["amenity"~"restaurant|fast_food|cafe|food_court|ice_cream"](around:{radius_m},{lat},{lng});
          way["amenity"~"restaurant|fast_food|cafe|food_court|ice_cream"](around:{radius_m},{lat},{lng});
          relation["amenity"~"restaurant|fast_food|cafe|food_court|ice_cream"](around:{radius_m},{lat},{lng});
          node["shop"="bakery"](around:{radius_m},{lat},{lng});
          way["shop"="bakery"](around:{radius_m},{lat},{lng});
          relation["shop"="bakery"](around:{radius_m},{lat},{lng});
        );
        out center tags;
        """

        last_error = None
        for endpoint in self.OVERPASS_APIS:
            try:
                response = requests.post(
                    endpoint,
                    data={"data": query},
                    headers={"User-Agent": "EcoRouteAI/1.0"},
                    timeout=25,
                )
                if response.status_code == 200:
                    return response.json()
                last_error = RuntimeError(f"OpenStreetMap Overpass error: {response.status_code}")
            except (requests.RequestException, ValueError) as exc:
                last_error = exc

        if last_error:
            raise RuntimeError(str(last_error))
        raise RuntimeError("OpenStreetMap Overpass error: unknown failure")

    def _normalize_osm_place(self, element: Dict) -> Optional[Dict]:
        tags = element.get("tags", {})
        center = element.get("center", {})
        elem_lat = element.get("lat", center.get("lat"))
        elem_lng = element.get("lon", center.get("lon"))
        if elem_lat is None or elem_lng is None:
            return None

        category = tags.get("amenity") or tags.get("shop") or "restaurant"
        name = tags.get("name") or tags.get("brand") or "Nearby food place"
        address_parts = [
            tags.get("addr:housename"),
            tags.get("addr:housenumber"),
            tags.get("addr:street"),
            tags.get("addr:suburb"),
            tags.get("addr:city"),
            tags.get("addr:state"),
        ]
        address = ", ".join(part for part in address_parts if part) or tags.get("addr:full", "OpenStreetMap listing")

        return {
            "place_id": f"osm-{element.get('type', 'node')}-{element.get('id', '')}",
            "name": name,
            "address": address,
            "lat": float(elem_lat),
            "lng": float(elem_lng),
            "rating": None,
            "user_rating_count": None,
            "maps_uri": f"https://www.openstreetmap.org/?mlat={elem_lat}&mlon={elem_lng}#map=18/{elem_lat}/{elem_lng}",
            "types": [category],
            "category": "restaurant",
            "source": "openstreetmap",
        }

    def search_nearby_ngos(
        self,
        location_label: str,
        lat: float,
        lng: float,
        radius_m: int = 10000,
        max_results: int = 15,
    ) -> List[Dict]:
        if not self.google_enabled:
            return []
        cache_key = f"google_ngos:{location_label}:{lat:.4f}:{lng:.4f}:{radius_m}:{max_results}"
        cached = self._cache_lookup(cache_key)
        if cached is not None:
            return cached

        queries = [
            f"NGO in {location_label}",
            f"non profit organization in {location_label}",
        ]
        field_mask = (
            "places.displayName,places.formattedAddress,places.location,"
            "places.rating,places.userRatingCount,places.googleMapsUri,"
            "places.types,places.id"
        )
        seen_ids = set()
        results: List[Dict] = []

        for text_query in queries:
            body = {
                "textQuery": text_query,
                "pageSize": max_results,
                "locationBias": {
                    "circle": {
                        "center": {"latitude": lat, "longitude": lng},
                        "radius": float(radius_m),
                    }
                },
            }
            response = requests.post(
                self.GOOGLE_PLACES_TEXT_API,
                json=body,
                headers=self._google_headers(field_mask),
                timeout=6,
            )
            payload = response.json()
            if response.status_code != 200:
                raise RuntimeError(
                    f"Google Places Text Search error: {self._extract_google_error(response, payload)}"
                )

            for place in payload.get("places", []):
                place_id = place.get("id")
                if not place_id or place_id in seen_ids:
                    continue
                seen_ids.add(place_id)
                results.append(self._normalize_google_place(place, "ngo"))

            if len(results) >= max_results:
                break

        return self._cache_store(cache_key, results[:max_results])
        
    def search_locations(self, query: str) -> List[Dict]:
        """
        Search for locations in India using OpenStreetMap Nominatim.
        Google Maps is only used for nearby restaurants, NGOs, and reverse geocoding.
        
        Args:
            query (str): City or location name
            
        Returns:
            List[Dict]: List of location suggestions with lat, lon, display_name
        """
        if not query or len(query.strip()) < self.MIN_QUERY_LENGTH:
            return []
        
        query = query.strip()
        
        # Check cache
        if query in self.request_cache:
            cached = self.request_cache[query]
            if time.time() - cached['timestamp'] < self.CACHE_TTL:
                return cached['results']
        
        local_results = self._search_local_cities(query)
        if len(local_results) >= self.MAX_SUGGESTIONS:
            return self._cache_store(query, local_results)

        elapsed = time.time() - self.last_request_time
        if elapsed < self.RATE_LIMIT_SECONDS:
            time.sleep(self.RATE_LIMIT_SECONDS - elapsed)
        
        try:
            params = {
                'format': 'json',
                'q': query,
                'countrycodes': 'in',  # Restrict to India
                'limit': self.MAX_SUGGESTIONS,
                'accept-language': 'en',
                'dedupe': 1,
            }
            
            response = requests.get(
                self.NOMINATIM_API,
                params=params,
                headers=self.NOMINATIM_HEADERS,
                timeout=5
            )
            self.last_request_time = time.time()
            
            if response.status_code == 200:
                api_results = response.json()
                merged_results = []
                seen_keys = set()

                for result in local_results + api_results:
                    display_name = result.get('display_name', '').strip().lower()
                    lat = result.get('lat', '')
                    lon = result.get('lon', '')
                    dedupe_key = (display_name, lat, lon)
                    if not display_name or dedupe_key in seen_keys:
                        continue
                    seen_keys.add(dedupe_key)
                    merged_results.append(result)

                merged_results.sort(
                    key=lambda item: (
                        not item.get('display_name', '').split(',')[0].strip().lower().startswith(query.lower()),
                        item.get('display_name', '').lower(),
                    )
                )

                return self._cache_store(query, merged_results[: self.MAX_SUGGESTIONS])
            else:
                st.error(f"Nominatim API error: {response.status_code}")
                return local_results
                
        except requests.exceptions.Timeout:
            st.error("Location search timed out. Please try again.")
            return local_results
        except requests.exceptions.RequestException as e:
            st.error(f"Network error: {str(e)}")
            return local_results
        except Exception as e:
            st.error(f"Error searching location: {str(e)}")
            return local_results
    
    def get_coordinates(self, location_name: str) -> Optional[Tuple[float, float]]:
        """
        Get latitude and longitude for a location
        
        Args:
            location_name (str): Name of the location
            
        Returns:
            Tuple[float, float]: (latitude, longitude) or None if not found
        """
        results = self.search_locations(location_name)
        if results:
            return (float(results[0]['lat']), float(results[0]['lon']))
        return None
    
    def format_suggestion(self, location: Dict) -> Dict:
        """Format location suggestion for display"""
        display_name = location.get('display_name', '')
        parts = display_name.split(',')
        
        return {
            'name': parts[0].strip() if parts else '',
            'region': ', '.join(parts[1:3]) if len(parts) > 1 else '',
            'lat': float(location['lat']),
            'lon': float(location['lon']),
            'full_name': display_name
        }


def render_location_search_sidebar(location_manager: LocationSearchManager):
    """
    Render enhanced location search in Streamlit sidebar
    
    Returns:
        Tuple[Optional[float], Optional[float], str]: (latitude, longitude, location_name)
    """
    st.markdown("### 🔍 Location Search")
    
    # Search input with autocomplete
    search_query = st.text_input(
        "Search for a city in India",
        key="location_search_input",
        placeholder="Type a city name..."
    )
    
    search_coords = None
    selected_location = None
    
    if search_query and len(search_query.strip()) >= location_manager.MIN_QUERY_LENGTH:
        # Fetch suggestions
        suggestions = location_manager.search_locations(search_query.strip())
        
        if suggestions:
            st.markdown("**Suggestions:**")
            
            # Display up to 5 suggestions
            for i, location in enumerate(suggestions[:location_manager.MAX_SUGGESTIONS], 1):
                suggestion = location_manager.format_suggestion(location)
                
                col1, col2 = st.columns([4, 1])
                
                with col1:
                    if st.button(
                        f"📍 {suggestion['name']} ({suggestion['region']})",
                        key=f"location_{i}"
                    ):
                        selected_location = suggestion
                        search_coords = (suggestion['lat'], suggestion['lon'])
                        st.session_state.selected_location = suggestion
                
                with col2:
                    st.caption(f"{suggestion['lat']:.2f}°N\n{suggestion['lon']:.2f}°E")
        else:
            st.warning("No Indian cities found matching your search. Try a different spelling.")
    
    # Display selected location info
    if 'selected_location' in st.session_state and st.session_state.selected_location:
        location = st.session_state.selected_location
        st.success(
            f"✓ Selected: **{location['name']}**\n\n"
            f"Coordinates: `{location['lat']:.6f}°N, {location['lon']:.6f}°E`"
        )
        search_coords = (location['lat'], location['lon'])
        selected_location = location
    
    return search_coords, selected_location


def render_location_search_html():
    """
    Render the standalone HTML location search component
    Include this in your Streamlit app using: st.components.v1.html()
    """
    import os
    
    html_path = os.path.join(
        os.path.dirname(__file__),
        'location_search.html'
    )
    
    if os.path.exists(html_path):
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        st.components.v1.html(html_content, height=800, scrolling=True)
        return True
    else:
        st.error(f"Location search component not found at {html_path}")
        return False


def validate_coordinates(lat: float, lng: float) -> bool:
    """
    Validate if coordinates are within India's boundaries
    
    India bounds: 8.4°N to 35.8°N, 68.2°E to 97.4°E
    """
    return 8.4 <= lat <= 35.8 and 68.2 <= lng <= 97.4


def get_location_name_from_coords(lat: float, lng: float) -> Optional[str]:
    """
    Reverse geocode coordinates to get location name
    
    Args:
        lat (float): Latitude
        lng (float): Longitude
        
    Returns:
        str: Location name or None
    """
    try:
        google_api_key = _load_google_maps_api_key()
        if google_api_key:
            response = requests.get(
                LocationSearchManager.GOOGLE_GEOCODE_API,
                params={"latlng": f"{lat},{lng}", "key": google_api_key},
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "OK" and data.get("results"):
                    return data["results"][0].get("formatted_address")

        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            'format': 'json',
            'lat': lat,
            'lon': lng,
            'zoom': 10,
            'addressdetails': 1
        }
        
        response = requests.get(
            url,
            params=params,
            headers={"User-Agent": "EcoRouteAI/1.0"},
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            # Extract city or town name
            address = data.get('address', {})
            return address.get('city') or address.get('town') or address.get('village')
        
        return None
        
    except Exception as e:
        print(f"Error reverse geocoding: {e}")
        return None


# Initialize with session state
@st.cache_resource
def get_location_manager(cache_version: str = "v3"):
    """Get or create LocationSearchManager instance"""
    manager = LocationSearchManager()
    if not hasattr(manager, "google_api_key"):
        manager.google_api_key = _load_google_maps_api_key()
    return manager
