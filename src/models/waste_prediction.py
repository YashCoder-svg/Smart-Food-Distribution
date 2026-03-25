import pandas as pd
import numpy as np
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import mean_squared_error, r2_score, accuracy_score, classification_report

def load_data():
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    waste_df = pd.read_csv(os.path.join(data_dir, 'food_waste.csv'))
    restaurants_df = pd.read_csv(os.path.join(data_dir, 'restaurants.csv'))
    
    # Merge datasets
    df = pd.merge(waste_df, restaurants_df, on='restaurant_id')
    return df

def preprocess_data(df):
    # Sort by date to create lag features (past food waste data)
    df = df.sort_values(by=['restaurant_id', 'date'])
    df['past_waste'] = df.groupby('restaurant_id')['surplus_food_kg'].shift(1)
    
    # Drop first row of each restaurant due to NaN past_waste
    df = df.dropna(subset=['past_waste'])
    
    # Target variables
    # 1. Quantity prediction (Regression)
    y_qty = df['surplus_food_kg']
    # 2. Probability prediction (Classification: waste > 0)
    y_prob = (df['surplus_food_kg'] > 0).astype(int)
    
    # Features
    features = [
        'restaurant_type', 'daily_customers', 'day_of_week', 
        'is_weekend', 'is_event', 'time_of_day', 'past_waste'
    ]
    X = df[features]
    
    return X, y_qty, y_prob

def build_qty_models(X_train, y_train):
    # Preprocessing pipelines
    numeric_features = ['daily_customers', 'day_of_week', 'past_waste']
    categorical_features = ['restaurant_type', 'time_of_day']
    boolean_features = ['is_weekend', 'is_event'] # Keep as is or numeric
    
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features + boolean_features),
            ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_features)
        ])
    
    models = {
        'Linear Regression': Pipeline(steps=[('preprocessor', preprocessor),
                                              ('regressor', LinearRegression())]),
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

def build_prob_model(X_train, y_train):
    numeric_features = ['daily_customers', 'day_of_week', 'past_waste']
    categorical_features = ['restaurant_type', 'time_of_day']
    boolean_features = ['is_weekend', 'is_event']
    
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features + boolean_features),
            ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_features)
        ])
        
    clf = Pipeline(steps=[('preprocessor', preprocessor),
                          ('classifier', RandomForestClassifier(n_estimators=100, random_state=42))])
    
    clf.fit(X_train, y_train)
    return clf

def main():
    print("Loading data for Food Waste Prediction...")
    df = load_data()
    X, y_qty, y_prob = preprocess_data(df)
    
    # Split for Quantity (Regression)
    X_train_qty, X_test_qty, y_train_qty, y_test_qty = train_test_split(X, y_qty, test_size=0.2, random_state=42)
    
    # Split for Probability (Classification)
    X_train_prob, X_test_prob, y_train_prob, y_test_prob = train_test_split(X, y_prob, test_size=0.2, random_state=42)
    
    print("Training Quantity Prediction Models...")
    qty_models = build_qty_models(X_train_qty, y_train_qty)
    
    print("Evaluating Quantity Models:")
    best_model_name = None
    best_r2 = -float('inf')
    
    for name, model in qty_models.items():
        y_pred = model.predict(X_test_qty)
        mse = mean_squared_error(y_test_qty, y_pred)
        r2 = r2_score(y_test_qty, y_pred)
        print(f"  {name}: MSE={mse:.2f}, R2={r2:.2f}")
        
        if r2 > best_r2:
            best_r2 = r2
            best_model_name = name
            
    print(f"\nBest Quantity Model: {best_model_name}")
    
    print("\nTraining Probability Prediction Model...")
    prob_model = build_prob_model(X_train_prob, y_train_prob)
    
    y_pred_prob = prob_model.predict(X_test_prob)
    acc = accuracy_score(y_test_prob, y_pred_prob)
    print(f"Probability Model Accuracy: {acc:.2f}")
    
    # Save models
    models_dir = os.path.join(os.path.dirname(__file__), 'saved_models')
    os.makedirs(models_dir, exist_ok=True)
    
    joblib.dump(qty_models[best_model_name], os.path.join(models_dir, 'best_waste_qty_model.pkl'))
    joblib.dump(prob_model, os.path.join(models_dir, 'waste_prob_model.pkl'))
    print(f"Models saved to {models_dir}")

if __name__ == "__main__":
    main()
