import os
import json
import asyncio
import random
import re
from datetime import datetime
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
import requests

from database import init_db, SessionLocal, Order
from streamer import sim_state, generate_mock_dataset

# Initialize DB
init_db()

def get_commentary(rrr: float, status: str) -> str:
    # UPDATED: Optimized default fallback comments to be exactly one concise sentence
    default_comments = [
        f"With the Required Run Rate climbing to {rrr:.2f}, we are looking at a classic nail-biter where every delivery counts!",
        f"A Required Run Rate of {rrr:.2f} means the batters need to clear the ropes immediately or face an SLA breach!",
        f"Unbelievable scenes here as a demanding Required Run Rate of {rrr:.2f} requires nothing short of maximum effort!",
        f"Steady as she goes with a required rate of {rrr:.2f}, meaning smart singles and hitting the gaps will get us home.",
        f"The pressure is building at a required rate of {rrr:.2f} where one big over could shift the momentum completely!"
    ]

    # UPDATED: Enforced strict ONE-sentence constraints in the LLM prompt instructions
    prompt = f"""
You are an exciting IPL cricket commentator.

Warehouse Order Status:
- Required Run Rate: {rrr:.2f}
- Shipment Status: {status}

Generate exactly ONE energetic, natural cricket commentary sentence.
Do not exceed one sentence. Keep it under 20 words.
"""

    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "phi3:mini",
                "prompt": prompt,
                "stream": False
            },
            timeout=1.5
        )

        if response.status_code == 200:
            data = response.json()
            raw_response = data["response"].strip()
            
            # Programmatic safety guard: Ensure only the first complete sentence is kept
            match = re.search(r'[^.!?]+[.!?]', raw_response)
            if match:
                return match.group(0).strip()
            return raw_response + "." if raw_response else random.choice(default_comments)

    except Exception as e:
        print("Ollama Error:", e)

    return random.choice(default_comments)


app = FastAPI(title="CricLogistics")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_no_cache_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# In-memory history of the current run to support consecutive RRR check & Super Over Mode
history_events = []

def transform_order_id(order_num, region, priority):
    if priority == "Express":
        prefix = "#FINALS"
    else:
        mapping = {
            "Mumbai": "#MI",
            "Chennai": "#CSK",
            "Delhi": "#DC",
            "Hyderabad": "#SRH",
            "Bengaluru": "#RCB",
            "Bangalore": "#RCB",
            "Kolkata": "#KKR"
        }
        prefix = mapping.get(region, "#CRIC")
    
    return f"{prefix}-{1000 + order_num}"


async def event_generator():
    db = SessionLocal()
    try:
        while True:
            if sim_state.is_paused:
                await asyncio.sleep(1)
                continue
            
            if sim_state.current_index >= len(sim_state.orders):
                yield f"data: {json.dumps({'status': 'DONE'})}\n\n"
                break
            
            start_time = asyncio.get_event_loop().time()
            raw_order = sim_state.orders[sim_state.current_index]
            
            # Apply Rain Delay/SLA Adjustments
            adjusted_hours = max(0.1, raw_order["hours_remaining"] + sim_state.sla_offset_hours)
            
            # Transform Order ID
            order_id = transform_order_id(sim_state.current_index + 1, raw_order["region"], raw_order["priority"])
            
            # Calculate RRR
            rrr = raw_order["items"] / adjusted_hours
            
            # Get Gemini/Ollama Commentary (running in a thread to keep the event loop responsive)
            commentary = await asyncio.to_thread(get_commentary, rrr, raw_order["status"])
            
            # Create or update database record
            db_order = db.query(Order).filter(Order.order_id == order_id).first()
            if not db_order:
                db_order = Order(
                    order_id=order_id,
                    items=raw_order["items"],
                    region=raw_order["region"],
                    priority=raw_order["priority"],
                    status=raw_order["status"],
                    hours_remaining=adjusted_hours,
                    commentary=commentary,
                    timestamp=datetime.utcnow()
                )
                db.add(db_order)
                db.commit()
                db.refresh(db_order)
            
            event_data = {
                "id": db_order.id,
                "order_id": db_order.order_id,
                "items": db_order.items,
                "region": db_order.region,
                "priority": db_order.priority,
                "status": db_order.status,
                "hours_remaining": db_order.hours_remaining,
                "rrr": round(rrr, 2),
                "commentary": commentary,
                "timestamp": db_order.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # Add to local history
            history_events.append(event_data)
            
            # Advance stream
            sim_state.current_index += 1
            
            # Yield Event
            yield f"data: {json.dumps(event_data)}\n\n"
            
            # Dynamically sleep to ensure a stable gap of 6.5 seconds between order updates
            elapsed = asyncio.get_event_loop().time() - start_time
            sleep_time = max(0.1, 6.5 - elapsed)
            await asyncio.sleep(sleep_time)
            
    except Exception as e:
        print(f"Stream error: {e}")
    finally:
        db.close()

@app.get("/api/stream")
def get_stream(request: Request):
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.post("/api/pause")
def pause_simulation():
    sim_state.is_paused = True
    sim_state.rain_delay_active = True
    sim_state.sla_offset_hours += 2.5
    return {"status": "paused", "sla_offset": sim_state.sla_offset_hours}

@app.post("/api/resume")
def resume_simulation():
    sim_state.is_paused = False
    sim_state.rain_delay_active = False
    return {"status": "resumed"}

@app.post("/api/reset")
def reset_simulation():
    db = SessionLocal()
    try:
        db.query(Order).delete()
        db.commit()
    finally:
        db.close()
    
    sim_state.reset()
    history_events.clear()
    return {"status": "reset"}

@app.get("/api/history")
def get_history():
    return history_events

@app.get("/api/orders/{search_id}")
async def search_order(search_id: str):
    def get_order():
        db = SessionLocal()
        try:
            clean_search = "".join(c for c in search_id if c.isalnum()).upper()
            all_orders = db.query(Order).all()
            for order in all_orders:
                clean_db_id = "".join(c for c in order.order_id if c.isalnum()).upper()
                if clean_db_id == clean_search:
                    rrr = order.items / max(0.1, order.hours_remaining)
                    return {
                        "id": order.id,
                        "order_id": order.order_id,
                        "items": order.items,
                        "region": order.region,
                        "priority": order.priority,
                        "status": order.status,
                        "hours_remaining": order.hours_remaining,
                        "rrr": round(rrr, 2),
                        "commentary": order.commentary or "No commentary stored for this order."
                    }
            return {"error": "Order not found"}
        finally:
            db.close()

    return await asyncio.to_thread(get_order)

# Mount static folder
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)