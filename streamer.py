import json
import random
import os
from datetime import datetime, timedelta

ORDERS_FILE = "orders.json"

def generate_mock_dataset():
    regions = ["Mumbai", "Chennai", "Delhi", "Hyderabad", "Bengaluru", "Kolkata"]
    orders = []

    # Let's generate 100 distinct warehouse order events
    for i in range(1, 101):
        # We will inject special events at specific indices
        if i in [15, 35, 55, 75, 95]:
            # Express Shipment (spikes RRR)
            orders.append({
                "raw_id": f"ORD-{1000 + i}",
                "items": random.randint(5, 25), # High runs needed
                "region": random.choice(regions),
                "priority": "Express",
                "status": "Unpacked",
                "hours_remaining": round(random.uniform(1.0, 2.5), 1), # Low SLA hours left -> high RRR
                "delay_minutes": 0
            })
        elif i in [25, 65]:
            # Breakdown Event (to test Rain Delay)
            orders.append({
                "raw_id": f"ORD-{1000 + i}",
                "items": random.randint(5, 25),
                "region": random.choice(regions),
                "priority": "High",
                "status": "Breakdown",
                "hours_remaining": round(random.uniform(3.0, 6.0), 1),
                "delay_minutes": 0
            })
        else:
            # Standard random logistics event
            orders.append({
                "raw_id": f"ORD-{1000 + i}",
                "items": random.randint(5, 25),
                "region": random.choice(regions),
                "priority": random.choice(["Standard", "Low", "High"]),
                "status": "Unpacked",
                "hours_remaining": round(random.uniform(4.0, 12.0), 1),
                "delay_minutes": 0
            })

    with open(ORDERS_FILE, "w") as f:
        json.dump(orders, f, indent=4)
    return orders

def load_orders():
    if not os.path.exists(ORDERS_FILE):
        return generate_mock_dataset()
    with open(ORDERS_FILE, "r") as f:
        return json.load(f)

# Global simulation state
class SimulationState:
    def __init__(self):
        self.is_paused = False
        self.rain_delay_active = False
        self.current_index = 0
        self.orders = load_orders()
        self.sla_offset_hours = 0.0 # Rain delay adjustments

    def reset(self):
        self.is_paused = False
        self.rain_delay_active = False
        self.current_index = 0
        self.sla_offset_hours = 0.0
        self.orders = generate_mock_dataset()

sim_state = SimulationState()
