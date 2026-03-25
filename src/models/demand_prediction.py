import pandas as pd
import numpy as np
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

def load_data():
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    demand_df = pd.read_csv(os.path.join(data_dir, 'food_demand.csv'))
    regions_df = pd.read_csv(os.path.join(data_dir, 'regions.csv'))
    
    # Merge datasets
    df = pd.merge(demand_df, regions_df, on='region_id')
    return df

def preprocess_data(df):
    # Sort by region and date to create lag features (historical demand)
    df = df.sort_values(by=['region_id', 'date'])
    df['past_demand'] = df.groupby('region_id')['food_demand_kg'].shift(1)
    
    # Drop rows with NaN past_demand
    df = df.dropna(subset=['past_demand'])
    
    y = df['food_demand_kg']
    
    # Features
    features = [
        'population_density', 'poverty_index', 'past_demand',
        'weather_condition', 'local_event'
    ]
    X = df[features]
    
    return X, y

def build_models(X_train, y_train):
    numeric_features = ['population_density', 'poverty_index', 'past_demand']
    categorical_features = ['weather_condition']
    boolean_features = ['local_event']
    
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features + boolean_features),
            ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_features)
        ])
    
    models = {
        'Random Forest': Pipeline(steps=[('preprocessor', preprocessor),
                                          ('regressor', RandomForestRegressor(n_estimators=100, random_state=42))]),
        'Gradient Boosting': Pipeline(steps=[('preprocessor', preprocessor),
                                              ('regressor', GradientBoostingRegressor(n_estimators=100, random_state=42))])
    }
    
    fitted_models = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        fitted_models[name] = model
        
    return fitted_models

def main():
    print("Loading data for Food Demand Prediction...")
    df = load_data()
    X, y = preprocess_data(df)
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    print("Training Demand Prediction Models...")
    models = build_models(X_train, y_train)
    
    print("Evaluating Demand Prediction Models:")
    best_model_name = None
    best_r2 = -float('inf')
    
    for name, model in models.items():
        y_pred = model.predict(X_test)
        mae = mean_absolute_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        print(f"  {name}: MAE={mae:.2f}, R2={r2:.2f}")
        
        if r2 > best_r2:
            best_r2 = r2
            best_model_name = name
            
    print(f"\nBest Demand Model: {best_model_name}")
    
    models_dir = os.path.join(os.path.dirname(__file__), 'saved_models')
    os.makedirs(models_dir, exist_ok=True)
    
    joblib.dump(models[best_model_name], os.path.join(models_dir, 'best_demand_model.pkl'))
    print(f"Model saved to {models_dir}")

if __name__ == "__main__":
    main()
