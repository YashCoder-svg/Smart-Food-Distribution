import pandas as pd
import numpy as np
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

def generate_expiry_data():
    """Generates synthetic dataset for food expiry prediction"""
    np.random.seed(42)
    n_samples = 2000
    
    # Distance in km (1 to 50)
    distance_km = np.random.uniform(1, 50, n_samples)
    
    # Traffic multiplier (1.0 to 3.0)
    traffic_condition = np.random.uniform(1.0, 3.0, n_samples)
    
    # Temperature (20C to 45C)
    temperature_c = np.random.uniform(20, 45, n_samples)
    
    # Food type
    food_types = ['Baked Goods', 'Cooked Meal', 'Raw Meat/Dairy', 'Packaged']
    food_category = np.random.choice(food_types, n_samples)
    
    # Calculate estimated delivery time (hours)
    est_delivery_time_hr = (distance_km / 30) * traffic_condition
    
    # Max safe time (hours) based on food type and temperature
    max_safe_time = []
    for f, t in zip(food_category, temperature_c):
        base_time = 12 # Packaged
        if f == 'Raw Meat/Dairy':
            base_time = 2
        elif f == 'Cooked Meal':
            base_time = 4
        elif f == 'Baked Goods':
            base_time = 8
            
        temp_penalty = max(0, (t - 25) * 0.05) 
        safe_time = base_time * (1 - temp_penalty)
        max_safe_time.append(max(0.5, safe_time)) 
        
    max_safe_time = np.array(max_safe_time)
    
    # Target: Will it expire?
    noise = np.random.normal(0, 0.5, n_samples)
    will_expire = ((est_delivery_time_hr + noise) >= max_safe_time).astype(int)
    
    df = pd.DataFrame({
        'distance_km': distance_km,
        'traffic_condition': traffic_condition,
        'temperature_c': temperature_c,
        'food_category': food_category,
        'will_expire': will_expire
    })
    
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    df.to_csv(os.path.join(data_dir, 'food_expiry.csv'), index=False)
    return df

def build_models(X_train, y_train):
    numeric_features = ['distance_km', 'traffic_condition', 'temperature_c']
    categorical_features = ['food_category']
    
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features),
            ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_features)
        ])
    
    models = {
        'Logistic Regression': Pipeline(steps=[('preprocessor', preprocessor),
                                               ('classifier', LogisticRegression(random_state=42))]),
        'Decision Tree': Pipeline(steps=[('preprocessor', preprocessor),
                                         ('classifier', DecisionTreeClassifier(max_depth=5, random_state=42))])
    }
    
    fitted_models = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        fitted_models[name] = model
        
    return fitted_models

def main():
    print("Generating Expiry Prediction Data...")
    df = generate_expiry_data()
    
    X = df[['distance_km', 'traffic_condition', 'temperature_c', 'food_category']]
    y = df['will_expire']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    print("Training Expiry Prediction Models...")
    models = build_models(X_train, y_train)
    
    best_model_name = None
    best_acc = -float('inf')
    
    print("Evaluating Models:")
    for name, model in models.items():
        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]
        
        acc = accuracy_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_prob)
        print(f"  {name}: Accuracy={acc:.2f}, AUC={auc:.2f}")
        
        if acc > best_acc:
            best_acc = acc
            best_model_name = name
            
    print(f"\nBest Expiry Model: {best_model_name}")
    
    models_dir = os.path.join(os.path.dirname(__file__), 'saved_models')
    os.makedirs(models_dir, exist_ok=True)
    
    joblib.dump(models[best_model_name], os.path.join(models_dir, 'best_expiry_model.pkl'))
    print(f"Model saved to {models_dir}")

def predict_expiry_risk(model, distance_km, traffic_condition, temperature_c, food_category):
    """
    Helper function to get expiry risk score and priority alert
    """
    input_data = pd.DataFrame({
        'distance_km': [distance_km],
        'traffic_condition': [traffic_condition],
        'temperature_c': [temperature_c],
        'food_category': [food_category]
    })
    
    risk_score = model.predict_proba(input_data)[0][1]
    alert_triggered = risk_score > 0.7 # threshold for priority pickup
    
    return risk_score, alert_triggered

if __name__ == "__main__":
    main()
