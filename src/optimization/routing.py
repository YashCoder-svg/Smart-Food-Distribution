import pandas as pd
import numpy as np
import os
import json
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat/2) * np.sin(dlat/2) + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon/2) * np.sin(dlon/2)
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
    return int(R * c * 1000) # Returns meters as integer for OR-Tools

def create_data_model(matches_df, rests_df, ngos_df, dynamic=False):
    """Stores the data for the routing problem."""
    data = {}
    
    if not dynamic:
        # Isolate routes to the most active region to avoid pan-India routing for local fleets.
        merged = pd.merge(matches_df, rests_df[['restaurant_id', 'region_id']], on='restaurant_id')
        if len(merged) == 0:
            return {'locations': [], 'pickups_deliveries': [], 'num_vehicles': 0, 'depot': 0, 'distance_matrix': []}
            
        top_region = merged['region_id'].value_counts().index[0]
        region_matches = merged[merged['region_id'] == top_region]
        
        # To keep the demo fast and understandable, take top 8 matches from top region
        if len(region_matches) > 8:
            matches = region_matches.nlargest(8, 'food_qty_kg')
        else:
            matches = region_matches
    else:
        if len(matches_df) > 8:
            matches = matches_df.nlargest(8, 'food_qty_kg')
        else:
            matches = matches_df
        
    locations = []
    
    if not dynamic:
        # Set depot to the center of the active region
        region_rests = rests_df[rests_df['region_id'] == top_region]
        depot_lat = region_rests['lat'].mean()
        depot_lng = region_rests['lng'].mean()
    else:
        match_rests = rests_df[rests_df['restaurant_id'].isin(matches['restaurant_id'])]
        if len(match_rests) > 0:
            depot_lat = match_rests['lat'].mean()
            depot_lng = match_rests['lng'].mean()
        else:
            return {'locations': [], 'pickups_deliveries': [], 'num_vehicles': 0, 'depot': 0, 'distance_matrix': []}
            
    locations.append({'id': 'Depot', 'lat': depot_lat, 'lng': depot_lng, 'type': 'depot'})
    
    pickups_deliveries = []
    
    current_idx = 1
    for _, row in matches.iterrows():
        rest_id = row['restaurant_id']
        ngo_id = row['ngo_id']
        
        rest = rests_df[rests_df['restaurant_id'] == rest_id].iloc[0]
        ngo = ngos_df[ngos_df['ngo_id'] == ngo_id].iloc[0]
        
        # Pickup (Restaurant)
        p_idx = current_idx
        locations.append({'id': f'Rest_{rest_id}', 'lat': rest['lat'], 'lng': rest['lng'], 'type': 'pickup', 'qty': row['food_qty_kg']})
        current_idx += 1
        
        # Delivery (NGO)
        d_idx = current_idx
        locations.append({'id': f'NGO_{ngo_id}', 'lat': ngo['lat'], 'lng': ngo['lng'], 'type': 'delivery', 'qty': row['food_qty_kg']})
        current_idx += 1
        
        pickups_deliveries.append([p_idx, d_idx])
        
    data['locations'] = locations
    data['pickups_deliveries'] = pickups_deliveries
    data['num_vehicles'] = 2 # 2 Volunteers
    data['depot'] = 0
    
    # Generate Distance Matrix
    num_locations = len(locations)
    distance_matrix = []
    for i in range(num_locations):
        row_dists = []
        for j in range(num_locations):
            if i == j:
                row_dists.append(0)
            else:
                dist = haversine(locations[i]['lat'], locations[i]['lng'], locations[j]['lat'], locations[j]['lng'])
                row_dists.append(dist)
        distance_matrix.append(row_dists)
        
    data['distance_matrix'] = distance_matrix
    return data

def print_solution(data, manager, routing, solution):
    """Returns the solution as a structured dict instead of just printing."""
    result = {}
    total_distance = 0
    
    for vehicle_id in range(data['num_vehicles']):
        index = routing.Start(vehicle_id)
        plan_output = f'Route for volunteer {vehicle_id}:\n'
        route_distance = 0
        route_locations = []
        
        while not routing.IsEnd(index):
            node_index = manager.IndexToNode(index)
            loc = data['locations'][node_index]
            route_locations.append(loc)
            plan_output += f" {loc['id']} -> "
            
            previous_index = index
            index = solution.Value(routing.NextVar(index))
            route_distance += routing.GetArcCostForVehicle(
                previous_index, index, vehicle_id)
                
        node_index = manager.IndexToNode(index)
        loc = data['locations'][node_index]
        route_locations.append(loc)
        plan_output += f" {loc['id']}\n"
        plan_output += f"Distance of the route: {route_distance / 1000} km\n"
        
        result[f'vehicle_{vehicle_id}'] = {
            'route': route_locations,
            'distance_km': route_distance / 1000
        }
        
        print(plan_output)
        total_distance += route_distance
        
    print(f'Total Distance of all routes: {total_distance / 1000} km')
    result['total_distance_km'] = total_distance / 1000
    return result

def solve_routing():
    print("Running Route Optimization using OR-Tools...")
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    matches_df = pd.read_csv(os.path.join(data_dir, 'matched_deliveries.csv'))
    rests_df = pd.read_csv(os.path.join(data_dir, 'restaurants.csv'))
    ngos_df = pd.read_csv(os.path.join(data_dir, 'ngos.csv'))
    
    if len(matches_df) == 0:
        print("No matches to route.")
        return
        
    data = create_data_model(matches_df, rests_df, ngos_df)
    
    manager = pywrapcp.RoutingIndexManager(len(data['distance_matrix']),
                                           data['num_vehicles'], data['depot'])
    routing = pywrapcp.RoutingModel(manager)
    
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
    
    # Add Distance constraint to limit max distance per vehicle
    dimension_name = 'Distance'
    routing.AddDimension(
        transit_callback_index,
        0,  # no slack
        300000,  # vehicle maximum travel distance 300km
        True,  # start cumul to zero
        dimension_name)
    distance_dimension = routing.GetDimensionOrDie(dimension_name)
    distance_dimension.SetGlobalSpanCostCoefficient(100)
    
    # Define Pickups and Deliveries
    for request in data['pickups_deliveries']:
        pickup_index = manager.NodeToIndex(request[0])
        delivery_index = manager.NodeToIndex(request[1])
        routing.AddPickupAndDelivery(pickup_index, delivery_index)
        routing.solver().Add(
            routing.VehicleVar(pickup_index) == routing.VehicleVar(
                delivery_index))
        routing.solver().Add(
            distance_dimension.CumulVar(pickup_index) <=
            distance_dimension.CumulVar(delivery_index))

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION)
        
    solution = routing.SolveWithParameters(search_parameters)
    
    if solution:
        res = print_solution(data, manager, routing, solution)
        # Save route to JSON for dashboard
        with open(os.path.join(data_dir, 'optimized_routes.json'), 'w') as f:
            json.dump(res, f)
        print("Routes saved.")
    else:
        print('No solution found !')

def solve_dynamic_routing(matches_df, rests_df, ngos_df):
    if len(matches_df) == 0:
        return {}
        
    data = create_data_model(matches_df, rests_df, ngos_df, dynamic=True)
    if 'distance_matrix' not in data or len(data['distance_matrix']) == 0:
        return {}
        
    manager = pywrapcp.RoutingIndexManager(len(data['distance_matrix']),
                                           data['num_vehicles'], data['depot'])
    routing = pywrapcp.RoutingModel(manager)
    
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
    
    # Add Distance constraint to limit max distance per vehicle
    dimension_name = 'Distance'
    routing.AddDimension(
        transit_callback_index,
        0,  # no slack
        300000,  # vehicle maximum travel distance 300km
        True,  # start cumul to zero
        dimension_name)
    distance_dimension = routing.GetDimensionOrDie(dimension_name)
    distance_dimension.SetGlobalSpanCostCoefficient(100)
    
    # Define Pickups and Deliveries
    for request in data['pickups_deliveries']:
        pickup_index = manager.NodeToIndex(request[0])
        delivery_index = manager.NodeToIndex(request[1])
        routing.AddPickupAndDelivery(pickup_index, delivery_index)
        routing.solver().Add(
            routing.VehicleVar(pickup_index) == routing.VehicleVar(
                delivery_index))
        routing.solver().Add(
            distance_dimension.CumulVar(pickup_index) <=
            distance_dimension.CumulVar(delivery_index))

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION)
        
    solution = routing.SolveWithParameters(search_parameters)
    
    if solution:
        return print_solution(data, manager, routing, solution)
    return {}

if __name__ == "__main__":
    solve_routing()
