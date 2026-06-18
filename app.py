import os
import sqlite3
import random
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'amman_database.db')

# Exact 13 Models required
FALLBACK_CARS = [
    "Tata Ace (Tortoise)",
    "Mahindra Bolero pickup",
    "Ashok Leyland Dost",
    "Tata Indica",
    "Tata Indigo",
    "Chevrolet Tavera",
    "Mahindra Xylo",
    "Maruti Suzuki Swift",
    "Maruti Suzuki Alto",
    "Maruti Suzuki WagonR",
    "Maruti 800",
    "Hyundai i10",
    "Hyundai i20"
]

# Required components dictionary mapped by category
FALLBACK_CATEGORIES = {
    "Fluids/Oils": [
        {"name": "Engine Oil", "desc": "High performance lubricating engine oil."},
        {"name": 'Gear Oil ("Grown Oil")', "desc": "Transmission oil for smooth gear shifts."},
        {"name": "Radiator Coolant", "desc": "Ethylene glycol-based coolant for temperature regulation."},
        {"name": 'Steering Fluid ("Staring Oil")', "desc": "Hydraulic power steering fluid."},
        {"name": "Brake/Clutch Fluid", "desc": "Dot 4 heavy duty hydraulic fluid."}
    ],
    "Braking": [
        {"name": "Brake Pads", "desc": "Premium friction material front brake pads."},
        {"name": "Brake Shoes", "desc": "Rear brake shoe set for reliable stopping power."},
        {"name": "Brake Rotor", "desc": "Vented front brake disc rotor."},
        {"name": "Brake Drum", "desc": "Durable cast-iron rear brake drum."}
    ],
    "Suspension": [
        {"name": "Steering Rack", "desc": "Complete steering rack assembly for precise steering control."},
        {"name": "Control Arms", "desc": "Front lower control arm with pre-installed bushings."},
        {"name": "Ball Joints", "desc": "Suspension ball joint connecting control arms to steering knuckle."},
        {"name": 'Tie Rod Ends ("Thyroid End")', "desc": "Outer tie rod ends for steering linkage alignment."},
        {"name": "Shock Absorbers", "desc": "Gas-charged shock absorber strut for comfortable ride."}
    ],
    "Electrical": [
        {"name": "Headlight Assembly", "desc": "Clear lens headlight assembly block with housing."},
        {"name": "Replacement Bulbs", "desc": "12V halogen bulbs package for headlight and indicators."},
        {"name": 'Tail Lights ("Danger Bulb")', "desc": "Rear brake and indicator tail lamp unit."},
        {"name": 'Dome Lights ("Dilam Bulb")', "desc": "Roof/cabin interior bulb for overhead illumination."}
    ],
    "Body/Locks": [
        {"name": "Door Lock", "desc": "Side door key-lock cylinder and latch mechanism."},
        {"name": "Dicky Lock", "desc": "Boot/luggage compartment dicky lock mechanism."},
        {"name": "Radiator", "desc": "Engine cooling radiator core with aluminum fins."}
    ]
}

# In-memory robust fallback generator
def get_in_memory_parts(model, category=None):
    """Generates components in-memory for the model and category (or all if category is None)"""
    results = []
    # Seed by hashing vehicle name to get reproducible part numbers
    seed_val = sum(ord(c) for c in model)
    random.seed(seed_val)
    
    categories_to_query = [category] if category else FALLBACK_CATEGORIES.keys()
    
    for cat in categories_to_query:
        if cat in FALLBACK_CATEGORIES:
            for item in FALLBACK_CATEGORIES[cat]:
                # Generate realistic part numbers
                prefix = model.replace(" ", "").replace("(", "").replace(")", "")[:5].upper()
                cat_code = cat.split("/")[0][:3].upper()
                part_no = f"AM-{prefix}-{cat_code}-{random.randint(1000, 9999)}"
                
                results.append({
                    "vehicle": model,
                    "category": cat,
                    "name": item["name"],
                    "description": item["desc"],
                    "part_number": part_no,
                    "availability": "In Stock" if random.random() > 0.15 else "Out of Stock"
                })
    return results

def get_db_connection():
    """Initializes and returns database connection. Throws exception if DB fails."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create database tables and seed them with vehicle and parts data if they don't exist."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS parts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                part_number TEXT NOT NULL,
                description TEXT,
                availability TEXT NOT NULL,
                FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
            )
        ''')
        
        # Check if empty, then seed
        cursor.execute("SELECT COUNT(*) FROM vehicles")
        if cursor.fetchone()[0] == 0:
            # Seed vehicles
            for idx, car in enumerate(FALLBACK_CARS):
                cursor.execute("INSERT INTO vehicles (name) VALUES (?)", (car,))
                vehicle_id = cursor.lastrowid
                
                # Seed parts using get_in_memory_parts for consistent initial seed
                parts = get_in_memory_parts(car)
                for part in parts:
                    cursor.execute('''
                        INSERT INTO parts (vehicle_id, name, category, part_number, description, availability)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        vehicle_id, 
                        part["name"], 
                        part["category"], 
                        part["part_number"], 
                        part["description"], 
                        part["availability"]
                    ))
            conn.commit()
        conn.close()
        print("Database successfully initialized and seeded.")
    except Exception as e:
        print(f"Database initialization failed, utilizing in-memory fallback: {e}")

# Call DB initialization
init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/vehicles')
def get_vehicles():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM vehicles ORDER BY id")
        rows = cursor.fetchall()
        conn.close()
        vehicles = [row['name'] for row in rows]
        if not vehicles:
            vehicles = FALLBACK_CARS
        return jsonify(vehicles)
    except Exception as e:
        # DB failure fallback
        print(f"DB Error in /api/vehicles: {e}. Falling back to memory.")
        return jsonify(FALLBACK_CARS)

@app.route('/api/parts')
def get_parts():
    selected_vehicle = request.args.get('vehicle', '').strip()
    selected_category = request.args.get('category', '').strip()
    
    if not selected_vehicle:
        return jsonify({"error": "Vehicle parameter is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if category is specified
        if selected_category:
            query = '''
                SELECT p.name, p.category, p.part_number, p.description, p.availability, v.name as vehicle
                FROM parts p
                JOIN vehicles v ON p.vehicle_id = v.id
                WHERE v.name = ? AND p.category = ?
            '''
            params = (selected_vehicle, selected_category)
        else:
            query = '''
                SELECT p.name, p.category, p.part_number, p.description, p.availability, v.name as vehicle
                FROM parts p
                JOIN vehicles v ON p.vehicle_id = v.id
                WHERE v.name = ?
            '''
            params = (selected_vehicle,)
            
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        parts_list = []
        for row in rows:
            parts_list.append({
                "name": row["name"],
                "category": row["category"],
                "part_number": row["part_number"],
                "description": row["description"],
                "availability": row["availability"],
                "vehicle": row["vehicle"]
            })
            
        # If database query succeeds but returned no parts, check if it's a valid fallback car
        if not parts_list and selected_vehicle in FALLBACK_CARS:
            parts_list = get_in_memory_parts(selected_vehicle, selected_category or None)
            
        return jsonify(parts_list)
        
    except Exception as e:
        # DB failure fallback
        print(f"DB Error in /api/parts: {e}. Falling back to memory.")
        parts_list = get_in_memory_parts(selected_vehicle, selected_category or None)
        return jsonify(parts_list)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
